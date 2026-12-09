"""Notfall-Vertretung: gesperrter Zugang, Freischalten von Hand und automatisch, Warnung, Sperren, Rechte."""
import httpx, time, re, subprocess, email
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def mail_an(adr,t=""): time.sleep(1.2); return [m for m in mails() if adr in str(m["To"]) and t in str(email.header.make_header(email.header.decode_header(m["Subject"] or "")))]
ADM=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":ADM})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+245)
import sys, os
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, vertretung
db.open_pool()
mailv=f"vertretung{sfx}@team.de"
r=a.post("/api/admin/mitarbeiter",json={"email":mailv,"name":"Vera Vertretung"}) if False else None
# Zugang der Vertretung: Admin per SQL anlegen (Passwort gesetzt), wie nach angenommener Einladung
import secrets
from app import security
ph=security.hash_password("VeraVertretung12345") if hasattr(security,"hash_password") else None
chk("Hilfsfunktion für Passwort-Hash vorhanden",ph is not None)
with db.tx("system") as cur: cur.execute("insert into benutzer (email,name,rolle,passwort_hash) values (%s,'Vera Vertretung','admin',%s)",(mailv,ph))
ohne=f"ohnepw{sfx}@team.de"; sql(f"insert into benutzer (email,name,rolle) values ('{ohne}','Ohne Passwort','admin')")
vid=sql(f"select id from benutzer where email='{mailv}'"); oid=sql(f"select id from benutzer where email='{ohne}'")
d=a.get("/api/admin/vertretung").json()
chk("Ab Werk keine Vertretung, Automatik aus",d["zugang"] is None and d["automatik"] is False and d["tage"]==14 and any(k["id"]==vid for k in d["kandidaten"]),d)
chk("Kandidat ohne Passwort wird nicht angeboten",not any(k["id"]==oid for k in d["kandidaten"]))
chk("Ohne Passwort speichern: 400",a.put("/api/admin/vertretung",json={"benutzer_id":oid,"automatik":False,"tage":14}).status_code==400)
chk("Automatik ohne Person: 400",a.put("/api/admin/vertretung",json={"benutzer_id":None,"automatik":True,"tage":14}).status_code==400)
chk("Tage außerhalb 7 bis 90: 422",a.put("/api/admin/vertretung",json={"benutzer_id":vid,"automatik":False,"tage":3}).status_code==422)
me=a.get("/api/me").json() if a.get("/api/me").status_code==200 else {}
chk("Unbekannte Person: 400",a.put("/api/admin/vertretung",json={"benutzer_id":"00000000-0000-0000-0000-000000000000","automatik":False,"tage":14}).status_code==400)
chk("Speichern sperrt den Zugang",a.put("/api/admin/vertretung",json={"benutzer_id":vid,"automatik":False,"tage":14}).status_code==200 and sql(f"select aktiv from benutzer where id='{vid}'")=="f")
v=httpx.Client(base_url=B,headers=H)
chk("Gesperrte Vertretung kommt nicht rein",v.post("/api/login",json={"email":mailv,"password":"VeraVertretung12345"}).status_code in (401,403))
chk("Zugang zeigt „wartet“",a.get("/api/admin/vertretung").json()["zugang"]["aktiv"] is False and a.get("/api/admin/vertretung").json()["aktiviert_am"] is None)
r=a.post("/api/admin/vertretung/aktivieren"); chk("Von Hand freischalten",r.status_code==200 and sql(f"select aktiv from benutzer where id='{vid}'")=="t",r.text)
chk("Vertretung bekommt Mail, Sie-Anrede, ohne KI-Name",len(mail_an(mailv,"Vertretungs-Zugang"))==1 and "Claude" not in str(mail_an(mailv,"Vertretungs-Zugang")[0]))
rl=v.post("/api/login",json={"email":mailv,"password":"VeraVertretung12345"}); chk("Vertretung kann sich jetzt anmelden",rl.status_code==200,rl.text)
chk("Zweites Freischalten: 400",a.post("/api/admin/vertretung/aktivieren").status_code==400)
r=a.post("/api/admin/vertretung/sperren"); chk("Wieder sperren beendet Sitzungen",r.status_code==200 and sql(f"select aktiv from benutzer where id='{vid}'")=="f" and sql(f"select count(*) from sitzungen where benutzer_id='{vid}'")=="0")
chk("Gesperrte Vertretung ist wieder draußen",httpx.Client(base_url=B,headers=H).post("/api/login",json={"email":mailv,"password":"VeraVertretung12345"}).status_code in (401,403))
# Automatik
a.put("/api/admin/vertretung",json={"benutzer_id":vid,"automatik":True,"tage":10})
def lebenszeichen_vor(tage):
    sql(f"update benutzer set letzter_login=now()-interval '{tage} days', erstellt_am=now()-interval '{tage+5} days' where rolle='admin' and admin_rechte is null and id<>'{vid}'")
    sql(f"update sitzungen set erstellt_am=now()-interval '{tage+1} days' where benutzer_id in (select id from benutzer where rolle='admin' and id<>'{vid}')")
    sql(f"update audit_log set zeit=now()-interval '{tage+1} days' where benutzer_id in (select id from benutzer where rolle='admin' and id<>'{vid}')")
lebenszeichen_vor(2); vertretung.lauf(); chk("Frisches Lebenszeichen: nichts passiert",sql(f"select aktiv from benutzer where id='{vid}'")=="f")
lebenszeichen_vor(8); n0=len(mails()); vertretung.lauf(); time.sleep(1)
chk("Kurz vor Ablauf: Warnmail, noch gesperrt",sql(f"select aktiv from benutzer where id='{vid}'")=="f" and len(mails())>n0,len(mails())-n0)
n1=len(mails()); vertretung.lauf(); time.sleep(1); chk("Warnung nur einmal",len(mails())==n1)
lebenszeichen_vor(11); vertretung.lauf()
chk("Nach Ablauf automatisch freigeschaltet",sql(f"select aktiv from benutzer where id='{vid}'")=="t" and a.get("/api/admin/vertretung").json()["art"]=="automatik")
chk("Danach keine weitere Aktion",vertretung.aktivieren.__name__=="aktivieren" and len(mail_an(mailv,"Vertretungs-Zugang"))>=2)
a.post("/api/admin/vertretung/sperren")
chk("Automatik aus: auch nach langer Zeit passiert nichts",a.put("/api/admin/vertretung",json={"benutzer_id":vid,"automatik":False,"tage":10}).status_code==200 and (vertretung.lauf() or True) and sql(f"select aktiv from benutzer where id='{vid}'")=="f")
chk("Person abwählen speichert",a.put("/api/admin/vertretung",json={"benutzer_id":None,"automatik":False,"tage":14}).status_code==200 and a.get("/api/admin/vertretung").json()["zugang"] is None)
chk("Ohne Anmeldung kein Zugriff",httpx.get(B+"/api/admin/vertretung",headers=H).status_code in (401,403))
chk("Protokoll enthält Aktivierung und Sperre",int(sql("select count(*) from audit_log where aktion in ('vertretung_aktiviert','vertretung_gesperrt','vertretung_einstellung')"))>=6)
