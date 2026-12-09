import httpx, time, re, email, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain":
            if str(p.get("Content-Transfer-Encoding","")).lower()=="8bit": return p.get_payload()     # kurze Zeilen gehen unkodiert (8bit) raus
            return p.get_payload(decode=True).decode("utf8","replace")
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
sfx=str(int(time.time())+247)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"
import subprocess as sp, json as js
from app import db
db.open_pool()
kid,c,adr=neuer_kunde("Stimme")
kid2,c2,adr2=neuer_kunde("Fremd")
def umfrage(k,p,komm):
    return sql(f"INSERT INTO kunden_umfragen (kunden_id, art, beantwortet_am, punkte, kommentar) VALUES ('{k}','quartal',now(),{p},'{komm}') RETURNING id").split("\n")[0]
u_gut=umfrage(kid,10,"Schnelle Hilfe und freundliches Team"); u_schlecht=umfrage(kid2,5,"Es ging so ganz okay")
chk("Ausgeschaltet: kein Angebot",c.get("/api/kunde/kundenstimmen").json()["angebot"] is None)
chk("Ausgeschaltet: Zustimmen geht nicht",c.post(f"/api/kunde/umfrage/{u_gut}/kundenstimme",json={"text":"Schnelle Hilfe und freundliches Team","anzeige":"firma","einwilligung":True}).status_code==404)
chk("Ausgeschaltet: öffentliche Liste leer",httpx.get(B+"/api/public/kundenstimmen").json()=={"stimmen":[]})
a.put("/api/admin/kundenstimmen/einstellung",json={"aktiv":True})
d=c.get("/api/kunde/kundenstimmen").json()
chk("Eingeschaltet: Angebot für gute Umfrage mit Kommentar",d["angebot"] and d["angebot"]["id"]==u_gut and "Einverstanden" not in d["einwilligung_text"] and "widerrufen" in d["einwilligung_text"],d)
chk("Schlechte Umfrage bekommt kein Angebot",c2.get("/api/kunde/kundenstimmen").json()["angebot"] is None)
chk("Ohne Haken 422",c.post(f"/api/kunde/umfrage/{u_gut}/kundenstimme",json={"text":"Schnelle Hilfe und freundliches Team","anzeige":"firma","einwilligung":False}).status_code==422)
chk("Fremde Umfrage: 404",c2.post(f"/api/kunde/umfrage/{u_gut}/kundenstimme",json={"text":"Schnelle Hilfe und freundliches Team","anzeige":"firma","einwilligung":True}).status_code==404)
chk("Schlechte Umfrage: 404",c2.post(f"/api/kunde/umfrage/{u_schlecht}/kundenstimme",json={"text":"Es ging so ganz okay hier","anzeige":"firma","einwilligung":True}).status_code==404)
chk("Ungültige Anzeige 422",c.post(f"/api/kunde/umfrage/{u_gut}/kundenstimme",json={"text":"Schnelle Hilfe und freundliches Team","anzeige":"foto","einwilligung":True}).status_code==422)
r=c.post(f"/api/kunde/umfrage/{u_gut}/kundenstimme",json={"text":"Schnelle   Hilfe und freundliches Team","anzeige":"name_firma","einwilligung":True}); chk("Zustimmen klappt",r.status_code==200,r.text)
chk("Zweites Mal 409",c.post(f"/api/kunde/umfrage/{u_gut}/kundenstimme",json={"text":"Schnelle Hilfe und freundliches Team","anzeige":"firma","einwilligung":True}).status_code==409)
chk("Vor Freigabe nicht öffentlich",not [s for s in httpx.get(B+"/api/public/kundenstimmen").json()["stimmen"] if "Schnelle Hilfe" in s["text"]])
chk("Nachweis mit Text und Zeit gespeichert",sql(f"SELECT count(*) FROM kundenstimmen WHERE kunden_id='{kid}' AND einwilligung_text LIKE '%widerrufen%' AND einwilligung_am IS NOT NULL")=="1")
l=a.get("/api/admin/kundenstimmen").json()
s=[x for x in l["stimmen"] if x["kunden_id"]==kid][0]
chk("Admin sieht Stimme, Leerzeichen bereinigt",s["status"]=="zugestimmt" and s["text"]=="Schnelle Hilfe und freundliches Team",s)
chk("Freigeben klappt",a.put(f"/api/admin/kundenstimmen/{s['id']}",json={"status":"veroeffentlicht"}).status_code==200)
o=[x for x in httpx.get(B+"/api/public/kundenstimmen").json()["stimmen"] if "Schnelle Hilfe" in x["text"]]
chk("Öffentlich mit Name und Firma wie gewählt",len(o)==1 and o[0]["wer"]==f"Tina Test, Stimme {sfx}",o)
sid=c.get("/api/kunde/kundenstimmen").json()["stimmen"][0]["id"]
chk("Fremder Kunde kann nicht widerrufen",c2.delete(f"/api/kunde/kundenstimmen/{sid}").status_code==404)
chk("Widerruf klappt",c.delete(f"/api/kunde/kundenstimmen/{sid}").status_code==200)
chk("Nach Widerruf nicht mehr öffentlich",not [x for x in httpx.get(B+"/api/public/kundenstimmen").json()["stimmen"] if "Schnelle Hilfe" in x["text"]])
chk("Text gelöscht, Nachweis bleibt",sql(f"SELECT count(*) FROM kundenstimmen WHERE id='{sid}' AND text IS NULL AND status='widerrufen' AND einwilligung_text IS NOT NULL")=="1")
chk("Widerrufene lässt sich nicht wieder freigeben",a.put(f"/api/admin/kundenstimmen/{sid}",json={"status":"veroeffentlicht"}).status_code==404)
a.put("/api/admin/kundenstimmen/einstellung",json={"aktiv":False})
chk("Wieder aus: öffentliche Liste leer",httpx.get(B+"/api/public/kundenstimmen").json()=={"stimmen":[]})
chk("Ohne Anmeldung kein Admin-Zugriff",httpx.get(B+"/api/admin/kundenstimmen",headers=H).status_code in (401,403))
# Zahlen aus gesprochenem Text (Funktion aus sprache.js, ohne Browser)
import re as _re
src=open("/home/claude/neu/markentrix-server/portal/static/js/sprache.js").read()
fn=_re.search(r"export function zahlenAus.*?\n}\n",src,_re.S).group(0).replace("export ","")
out=sp.run(["node","-e",fn+"""console.log(JSON.stringify([zahlenAus('etwa 5 pro Woche, ein Auftrag 3.000 Euro, 2,5 Prozent, 5'),zahlenAus('fünf und zwölf'),zahlenAus('1.250,50')]))"""],capture_output=True,text=True).stdout.strip()
chk("zahlenAus: Ziffern ja, Wörter nicht geraten, deutsches Format",out=="[[5,3000,2.5],[],[1250.5]]",out)
