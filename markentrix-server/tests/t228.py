"""Kunden-Gesundheit mit Umfrage, Reaktionszeit, Abnahme; Wächter-Hinweis auf fehlende Pflichtverweise; Empfehlungsliste mit Zahlungsstand."""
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
sfx=str(int(time.time())+10800)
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
from app import webbetrieb
kA,cA,mA=neuer_kunde("Ga"); kB,cB,mB=neuer_kunde("Gb"); sql(f"update kunden set status='aktiv' where id in ('{kA}','{kB}')")
def g(kid):
    return next(x for x in a.get("/api/admin/kunden-gesundheit").json()["kunden"] if x["id"]==kid)
v=g(kA)["punkte"]
sql(f"insert into kunden_umfragen (kunden_id, art, beantwortet_am, punkte) values ('{kA}','quartal',now(),4)")
x=g(kA); chk("Niedrige Umfrage zählt (+20) mit Grund",x["punkte"]==v+20 and any("Umfrage nur 4" in s for s in x["gruende"]),x)
sql(f"update kunden_umfragen set punkte=9 where kunden_id='{kA}'"); chk("Gute Umfrage zählt nicht",g(kA)["punkte"]==v)
t=cA.post("/api/kunde/tickets",json={"betreff":"Frage","text":"Hallo"}).json()["id"]; sql(f"update tickets set erstellt_am=now()-interval '10 days' where id='{t}'")
x=g(kA); chk("Überfällige Antwort zählt (+15) mit Grund",x["punkte"]==v+15 and any("Reaktionsfrist" in s for s in x["gruende"]),x)
chk("Anderer Kunde unberührt",g(kB)["punkte"]==g(kB)["punkte"] and not any("Reaktionsfrist" in s for s in g(kB)["gruende"]))
ab=a.post(f"/api/admin/kunden/{kB}/abnahmen",json={"titel":"Site","projektart":"website"}).json()["id"]; d=a.get(f"/api/admin/abnahmen/{ab}").json()
a.put(f"/api/admin/abnahmen/{ab}",json={"punkte":[{**p,"status":"erledigt"} for p in d["punkte"]]}); a.post(f"/api/admin/abnahmen/{ab}/zur-abnahme")
vb=g(kB)["punkte"]; chk("Frische Abnahme zählt nicht",not any("Abnahme wartet" in s for s in g(kB)["gruende"]))
sql(f"update abnahmen set zur_abnahme_am=now()-interval '20 days' where id='{ab}'"); x=g(kB)
chk("Abnahme seit 20 Tagen zählt (+10)",x["punkte"]==vb+10 and any("Abnahme wartet" in s for s in x["gruende"]),x)
# Wächter
f=webbetrieb.pflichtlinks_fehlen
chk("Beide Verweise vorhanden",f('<a href="/impressum">Impressum</a> <a href="/datenschutz.html">x</a>')==[])
chk("Verweis nur im Link-Text erkannt",f('<a href="/rechtliches#a">Impressum</a> <a href="/p">Datenschutzerklärung</a>')==[])
chk("Beide fehlen",f("<html><body>Hallo</body></html>")==["impressum","datenschutz"])
chk("Nur Wort im Fließtext zählt nicht",f("<p>Unser Impressum folgt</p><a href='/datenschutz'>D</a>")==["impressum"])
# Empfehlung
sql(f"insert into leads (firma,email,quelle,status,kunden_id,empfohlen_von) values ('Emp {sfx}','emp{sfx}@l.de','empfehlung','gewonnen','{kB}','{kA}')")
lid=sql(f"select id from leads where email='emp{sfx}@l.de'"); sql(f"insert into empfehlungs_praemien (lead_id,kunden_id) values ('{lid}','{kA}')")
e=next(x for x in a.get("/api/admin/empfehlung/liste").json()["eintraege"] if x["lead_id"]==lid); chk("Noch nichts bezahlt",e["erste_zahlung"] is False,e)
sql(f"insert into belege (kunden_id,art,nummer,status,rechnungsart,bezahlt_am) values ('{kB}','rechnung','T{sfx}','bezahlt','anzahlung',current_date)")
e=next(x for x in a.get("/api/admin/empfehlung/liste").json()["eintraege"] if x["lead_id"]==lid); chk("Zahlung erkannt",e["erste_zahlung"] is True,e)
chk("Prämie bleibt offen (keine Automatik)",e["praemie_status"]=="offen" and e["betrag_cent"] is None)
