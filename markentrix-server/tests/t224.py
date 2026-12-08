"""Umfrage nach Projektabschluss: Schlussrechnung, Wartezeit, Einwilligung für die Mail, Bewertungslink, Standard aus."""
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
sfx=str(int(time.time())+10200)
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
from app import projektumfrage
ADM=sql("select email from benutzer where rolle='admin' and aktiv order by erstellt_am limit 1")
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","steuernummer":"12/345/67890","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","kleinunternehmer":False,"mwst_satz":19})
kA,cA,mA=neuer_kunde("Pa"); kB,cB,mB=neuer_kunde("Pb")
sql(f"update kunden set status='aktiv' where id in ('{kA}','{kB}')")
def schluss(kid,tage_alt):
    ang=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"angebot","betreff":"Projekt","positionen":[{"text":"Website","menge":1,"einheit":"","preis_cent":100000}]}).json()["id"]
    a.post(f"/api/admin/belege/{ang}/ausstellen",json={}); a.post(f"/api/admin/belege/{ang}/angebot-status",json={"status":"angenommen"})
    an=a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"anzahlung","prozent":50}).json()["id"]; r0=a.post(f"/api/admin/belege/{an}/ausstellen",json={}); assert r0.status_code==200,r0.text
    rs=a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"schluss"}); assert rs.status_code==200,rs.text; sl=rs.json()["id"]; r=a.post(f"/api/admin/belege/{sl}/ausstellen",json={})
    assert r.status_code==200,r.text
    sql(f"update belege set datum=current_date-{tage_alt} where id='{sl}'"); return sl
sA=schluss(kA,2); sB=schluss(kB,6)
sql("update kunden_umfragen set verfallen=true where beantwortet_am is null")
# Standard aus
d=a.get("/api/admin/umfragen").json(); chk("Standard: Projekt-Umfrage aus, 5 Tage, Link nur für Begeisterte",d["projekt"]["projekt_aktiv"] is False and d["projekt"]["projekt_tage"]==5 and d["projekt"]["link_allen"] is False,d.get("projekt"))
chk("Aus: nichts angelegt",projektumfrage.lauf()==0 and sql(f"select count(*) from kunden_umfragen where art='projekt' and kunden_id in ('{kA}','{kB}')")=="0")
r=a.put("/api/admin/umfragen/einstellungen",json={"bewertungslink":"https://g.page/r/pu","projekt_aktiv":True,"projekt_tage":5,"link_allen":False}); chk("Einstellung speichern",r.status_code==200,r.text)
# B hat Einwilligung, A nicht
chk("Einwilligung B",cB.put("/api/kunde/einwilligungen",json={"umfrage_mail":True}).status_code==200)
n=projektumfrage.lauf()
chk("Nur Projekt mit Schlussrechnung älter als 5 Tage: genau B",sql(f"select count(*) from kunden_umfragen where art='projekt' and kunden_id='{kB}' and beleg_id='{sB}'")=="1" and sql(f"select count(*) from kunden_umfragen where art='projekt' and kunden_id='{kA}'")=="0",n)
o=cB.get("/api/kunde/umfrage").json()["offen"]; chk("B sieht die Umfrage im Portal, Art projekt",o and o["art"]=="projekt",o)
m=mail_an(mB,"Projekt"); chk("B mit Einwilligung: Mail",len(m)==1,len(m))
chk("Nicht doppelt",projektumfrage.lauf()==0 and sql(f"select count(*) from kunden_umfragen where kunden_id='{kB}' and art='projekt'")=="1")
# A: Schlussrechnung wird älter -> Umfrage, aber ohne Mail
sql(f"update belege set datum=current_date-6 where id='{sA}'"); projektumfrage.lauf()
oa=cA.get("/api/kunde/umfrage").json()["offen"]; chk("A: Umfrage im Portal",oa and oa["art"]=="projekt",oa)
chk("A ohne Einwilligung: keine Mail",len(mail_an(mA,"Projekt"))==0)
# Antworten: Link nur bei 9/10, solange link_allen aus
r=cA.post(f"/api/kunde/umfrage/{oa['id']}",json={"punkte":4,"kommentar":"Zu spät"}); chk("4 Punkte: kein Link",r.status_code==200 and r.json()["bewertungslink"]=="",r.text)
chk("Unzufriedener: Mail an Admin",len(mail_an(ADM,"Unzufriedener"))>=1)
a.put("/api/admin/umfragen/einstellungen",json={"bewertungslink":"https://g.page/r/pu","projekt_aktiv":True,"projekt_tage":5,"link_allen":True})
r=cB.post(f"/api/kunde/umfrage/{o['id']}",json={"punkte":5}); chk("Link für alle: auch bei 5 Punkten",r.status_code==200 and r.json()["bewertungslink"]=="https://g.page/r/pu",r.text)
au=a.get("/api/admin/umfragen").json(); chk("Auswertung kennt die Art",any(x["art"]=="projekt" for x in au["antworten"]))
chk("Ungültige Tage abgelehnt",a.put("/api/admin/umfragen/einstellungen",json={"bewertungslink":"","projekt_aktiv":True,"projekt_tage":0}).status_code==422)
chk("Einstellung nur für Admins",cA.put("/api/admin/umfragen/einstellungen",json={"bewertungslink":""}).status_code==403)
a.put("/api/admin/umfragen/einstellungen",json={"bewertungslink":"","projekt_aktiv":False,"projekt_tage":5,"link_allen":False})
