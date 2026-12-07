"""Erinnerungs-Automatik: Einstellungen, Stufen, Tagessperre, Zurücksetzen bei Reaktion, Meldung an den Admin."""
import httpx, time, subprocess, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import erinnerungsautomat as ea, db
db.open_pool()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+4200)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
MO=datetime(2026,12,7,10,0,tzinfo=ZoneInfo("Europe/Berlin")); SA=datetime(2026,12,5,10,0,tzinfo=ZoneInfo("Europe/Berlin")); NACHT=datetime(2026,12,7,20,0,tzinfo=ZoneInfo("Europe/Berlin"))
d=a.get("/api/admin/einstellungen/erinnerungen").json()
chk("Standard: aus, zwei Stufen",d["aktiv"] is False and len(d["stufen"])==2,d)
st=[{"tag":2,"text":"Hallo {vorname}, offen: {offen}"},{"tag":5,"text":"Nochmal {vorname}: {offen}"}]
chk("Tage müssen aufsteigen",a.put("/api/admin/einstellungen/erinnerungen",json={"aktiv":True,"eskalation_tage":9,"stufen":[st[1],st[0]]}).status_code==400)
chk("Admin-Meldung nach letzter Stufe",a.put("/api/admin/einstellungen/erinnerungen",json={"aktiv":True,"eskalation_tage":5,"stufen":st}).status_code==400)
chk("http:// abgelehnt",a.put("/api/admin/einstellungen/erinnerungen",json={"aktiv":True,"eskalation_tage":9,"stufen":[{"tag":2,"text":"http://x.de"}]}).status_code==400)
# Vertriebler mit Zugang
adr=f"erin{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":"Erin Test","email":adr,"status":"aktiv"}).json()["id"]
l=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":l,"password":"TeamPasswort2026xx"})
glocke=lambda: int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{pid}' and n.titel like 'Kleine Erinnerung%'") or 0)
stufe=lambda: int(sql(f"select erinnert_stufe from vertriebspartner where id='{pid}'"))
alt=lambda t: sql(f"update vertriebspartner set erstellt_am=now()-interval '{t}' where id='{pid}'; update benutzer set letzter_login=now()-interval '{t}' where vertriebspartner_id='{pid}'")
# Nur dieser Vertriebler soll in Frage kommen: andere Testpartner ruhig stellen ist unnötig, wir prüfen nur unseren
a.put("/api/admin/einstellungen/erinnerungen",json={"aktiv":False,"eskalation_tage":9,"stufen":st})
alt("3 days"); ea.lauf(jetzt=MO)
chk("Aus: nichts gesendet",glocke()==0 and stufe()==0)
a.put("/api/admin/einstellungen/erinnerungen",json={"aktiv":True,"eskalation_tage":9,"stufen":st})
alt("1 day"); ea.lauf(jetzt=MO); chk("Erst 1 Tag Ruhe: noch nichts",glocke()==0)
alt("3 days"); ea.lauf(jetzt=SA); chk("Samstag: nichts",glocke()==0)
ea.lauf(jetzt=NACHT); chk("Abends: nichts",glocke()==0)
ea.lauf(jetzt=MO); chk("Tag 3: Stufe 1 gesendet",glocke()==1 and stufe()==1)
txt=sql(f"select n.text from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{pid}' and n.titel like 'Kleine Erinnerung%' limit 1")
chk("Text ersetzt Platzhalter (Vorname, offen)",txt.startswith("Hallo Erin") and "{" not in txt,txt)
ea.lauf(jetzt=MO); chk("Zweiter Lauf am selben Tag: keine Doppelmeldung",glocke()==1)
alt("6 days"); sql(f"update vertriebspartner set erinnert_am=now()-interval '21 hours' where id='{pid}'"); ea.lauf(jetzt=MO)
chk("Tag 6: Stufe 2",glocke()==2 and stufe()==2)
alt("10 days"); sql(f"update vertriebspartner set erinnert_am=now()-interval '21 hours' where id='{pid}'"); ea.lauf(jetzt=MO)
adm=int(sql("select count(*) from benachrichtigungen where titel='Vertriebler reagiert nicht' and text like 'Erin Test%'") or 0)
chk("Tag 10: Admin informiert, Vertriebler nicht erneut",adm>=1 and glocke()==2 and stufe()==3,(adm,glocke(),stufe()))
sql(f"update benutzer set letzter_login=now() where vertriebspartner_id='{pid}'; update vertriebspartner set erinnert_am=now()-interval '30 hours' where id='{pid}'"); ea.lauf(jetzt=MO)
chk("Reagiert: Zählung beginnt von vorn",stufe()==0 and glocke()==2)
sql(f"update vertriebspartner set status='pausiert' where id='{pid}'") if False else None
r=a.get("/api/admin/einstellungen/erinnerungen"); chk("Einstellungen gespeichert",r.json()["aktiv"] is True)
a.put("/api/admin/einstellungen/erinnerungen",json={"aktiv":False,"eskalation_tage":9,"stufen":st})
