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
sfx=str(int(time.time())+390)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"
# ---- Passwortprüfung beim Einrichten des Zugangs
k=a.post("/api/admin/kunden",json={"firma":f"Pwfirma {sfx}","ansprechpartner":"Tina Test","email":f"pw{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
tok=token(f"pw{sfx}@k.de")
for pw,erwartet in [("Passwort123",400),("passwort",400),("Passwort2026!",400),("1234567890",400),("aaaaaaaaaa",400),("qwertzuiop",400),("Markentrix2026",400),("kurz",400)]:
    r=httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":pw}); chk(f"„{pw}“ abgelehnt",r.status_code==erwartet,r.text)
chk("Meldung nennt den Grund",httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"Passwort123"}).json().get("detail","").startswith("Dieses Passwort ist zu leicht"))
r=httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"Kaffee-Tisch-Wolke-7"}); chk("Guter Satz wird angenommen (Token wurde nicht verbraucht)",r.status_code==200,r.text)
c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"pw{sfx}@k.de","password":"Kaffee-Tisch-Wolke-7"}); chk("Anmeldung mit dem neuen Passwort",r.status_code==200,r.text)
r=c.post("/api/kunde/passwort",json={"alt":"Kaffee-Tisch-Wolke-7","neu":"Hallo12345"}); chk("Passwortwechsel im Portal lehnt Schwaches ab",r.status_code==400,(r.status_code,r.text))
r=c.post("/api/kunde/passwort",json={"alt":"Kaffee-Tisch-Wolke-7","neu":"Regen-Bogen-Fahrrad-42"}); chk("Passwortwechsel mit gutem Passwort geht",r.status_code==200,(r.status_code,r.text))
