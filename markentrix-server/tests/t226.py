"""Reaktionszeiten: Frist in Arbeitsstunden, Ampel, Quote, Alarm nur einmal, Zeile im Monatsbericht nur wenn eingeschaltet."""
import httpx, time, re, email, subprocess, io
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
def mail_an(adr, enthaelt=""):
    time.sleep(1.2)
    return [m for m in mails() if adr in str(m["To"]) and enthaelt in str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))) + text(m)]
def token(adr):
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m))
            if g: return g.group(1)
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+10600)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"
import io, json, os, sys, datetime
from pypdf import PdfReader
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, jobs, berichte
db.open_pool()
from datetime import datetime, timezone, timedelta, date
from zoneinfo import ZoneInfo
from app import sla, berichte
TZ=ZoneInfo("Europe/Berlin")
# Frist rechnen: Freitag 16:00 + 4 Arbeitsstunden = Montag 11:00 (8 bis 17 Uhr)
f=sla.frist(datetime(2026,12,4,16,0,tzinfo=TZ),4); chk("Fr 16:00 + 4 Std. = Mo 11:00",f==datetime(2026,12,7,11,0,tzinfo=TZ),f)
f=sla.frist(datetime(2026,12,5,10,0,tzinfo=TZ),1); chk("Samstag zählt nicht: Mo 09:00",f==datetime(2026,12,7,9,0,tzinfo=TZ),f)
f=sla.frist(datetime(2026,12,8,6,0,tzinfo=TZ),2); chk("Vor Arbeitsbeginn: ab 08:00",f==datetime(2026,12,8,10,0,tzinfo=TZ),f)
f=sla.frist(datetime(2026,12,8,9,0,tzinfo=TZ),8); chk("8 Std. ab 09:00 = 17:00 am selben Tag",f==datetime(2026,12,8,17,0,tzinfo=TZ),f)
f=sla.frist(datetime(2026,12,8,9,0,tzinfo=TZ),10); chk("10 Std. ab 09:00 = nächster Tag 10:00",f==datetime(2026,12,9,10,0,tzinfo=TZ),f)
kA,cA,mA=neuer_kunde("Sa"); sql(f"update kunden set status='aktiv' where id='{kA}'")
d=a.get("/api/admin/sla").json(); chk("Standard: Alarm und Bericht aus, 8 Stunden",d["einstellungen"]["alarm"] is False and d["einstellungen"]["im_bericht"] is False and d["einstellungen"]["stunden_standard"]==8,d["einstellungen"])
t1=cA.post("/api/kunde/tickets",json={"betreff":"Frage eins","text":"Hallo"}).json()["id"]
d=a.get("/api/admin/sla").json(); z=[x for x in d["offen"] if x["id"]==t1]
chk("Neue Anfrage: in der Offen-Liste, grün",z and z[0]["ampel"]=="gruen",z)
sql(f"update tickets set erstellt_am=now()-interval '10 days' where id='{t1}'")
z=[x for x in a.get("/api/admin/sla").json()["offen"] if x["id"]==t1]; chk("10 Tage alt: rot, überfällig",z and z[0]["ampel"]=="rot" and z[0]["rest_min"]<0,z)
# Antworten: zu spät -> Quote
chk("Antwort des Teams",a.post(f"/api/admin/tickets/{t1}/nachricht",json={"text":"Antwort"}).status_code==200)
chk("Nicht mehr offen",not any(x["id"]==t1 for x in a.get("/api/admin/sla").json()["offen"]))
t2=cA.post("/api/kunde/tickets",json={"betreff":"Frage zwei","text":"Hallo"}).json()["id"]; a.post(f"/api/admin/tickets/{t2}/nachricht",json={"text":"Schnell"})
au=a.get("/api/admin/sla").json()["auswertung_90_tage"]; chk("Auswertung: mindestens 1 in der Frist, 1 zu spät",au["anzahl"]>=2 and au["in_frist"]>=1 and au["in_frist"]<au["anzahl"] and au["quote"] is not None,au)
# Alarm
t3=cA.post("/api/kunde/tickets",json={"betreff":"Frage drei","text":"Hallo"}).json()["id"]; sql(f"update tickets set erstellt_am=now()-interval '10 days' where id='{t3}'")
chk("Alarm aus: keine Meldung",sla.lauf()==0 and sql(f"select sla_gemeldet_am is null from tickets where id='{t3}'")=="t")
r=a.put("/api/admin/sla/einstellungen",json={"alarm":True,"im_bericht":True,"stunden_standard":8,"pakete":{},"von":8,"bis":17,"alarm_vorlauf_min":120}); chk("Einstellung gespeichert",r.status_code==200,r.text)
n=sla.lauf(); chk("Alarm: überfällige Anfrage gemeldet",n>=1 and sql(f"select sla_gemeldet_am is not null from tickets where id='{t3}'")=="t",n)
chk("Alarm nur einmal je Anfrage",sla.lauf()==0)
# Monatsbericht
von=date.today().replace(day=1); bis=(von+timedelta(days=32)).replace(day=1)
with db.tx("system") as cur: dd=berichte.sammeln(cur,kA,von,bis)
chk("Bericht enthält Zahlen, wenn eingeschaltet",dd.get("reaktion") and dd["reaktion"]["anzahl"]>=2,dd.get("reaktion"))
a.put("/api/admin/sla/einstellungen",json={"alarm":False,"im_bericht":False,"stunden_standard":8,"pakete":{},"von":8,"bis":17,"alarm_vorlauf_min":120})
with db.tx("system") as cur: dd=berichte.sammeln(cur,kA,von,bis)
chk("Aus: keine Zahlen im Bericht",dd.get("reaktion") is None)
# Eingaben
chk("Ende vor Beginn abgelehnt",a.put("/api/admin/sla/einstellungen",json={"von":17,"bis":8}).status_code==400)
chk("Unsinnige Stunden abgelehnt",a.put("/api/admin/sla/einstellungen",json={"stunden_standard":500}).status_code==422)
chk("Paket-Zeit 0 abgelehnt",a.put("/api/admin/sla/einstellungen",json={"pakete":{"KI_ONE":0}}).status_code==400)
chk("Kunde hat keinen Zugriff",cA.get("/api/admin/sla").status_code==403 and cA.put("/api/admin/sla/einstellungen",json={}).status_code==403)
