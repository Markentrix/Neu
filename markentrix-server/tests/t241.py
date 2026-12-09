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
sfx=str(int(time.time())+391)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"
from app import db, jobs
db.open_pool()
p=httpx.Client(base_url=B,headers=H)
a.put("/api/admin/bewerbungen/aktiv",json={"aktiv":True})
def bew(n): return p.post("/api/public/bewerbung",json={"name":f"Bewerber {n}","email":f"b{n}{sfx}@v.de","einwilligung":True}).status_code
chk("Vier Bewerbungen kommen an",all(bew(n)==200 for n in "abcd"))
def alt(n,tage,status=None):
    sql(f"update vertrieb_bewerbungen set erstellt_am=now()-interval '{tage} days'"+(f", status='{status}'" if status else "")+f" where email='b{n}{sfx}@v.de'")
alt("a",200); alt("b",200,"abgelehnt"); alt("c",200,"eingeladen"); alt("d",10)
cnt=lambda n: sql(f"select count(*) from vertrieb_bewerbungen where email='b{n}{sfx}@v.de'")
vorher=int(sql("select coalesce(sum(geloescht_anzahl),0) from loeschprotokoll where tabelle='vertrieb_bewerbungen'"))
erg=jobs.fristen_ausfuehren()
chk("Neue Bewerbung nach 200 Tagen gelöscht",cnt("a")=="0")
chk("Abgelehnte Bewerbung nach 200 Tagen gelöscht",cnt("b")=="0")
chk("Eingeladene Bewerbung bleibt (Person ist im Team)",cnt("c")=="1")
chk("Frische Bewerbung bleibt",cnt("d")=="1")
chk("Löschung steht im Löschprotokoll",int(sql("select coalesce(sum(geloescht_anzahl),0) from loeschprotokoll where tabelle='vertrieb_bewerbungen'"))>=vorher+2,erg)
chk("Zweiter Lauf löscht nichts mehr",jobs.fristen_ausfuehren().get("vertrieb_bewerbungen",0)==0)
h=p.get("/bewerbung").text
chk("Seite enthält den Datenschutzhinweis",all(x in h for x in ("Datenschutzhinweis zu Ihrer Bewerbung","Art. 6 Abs. 1 lit. b DSGVO","Beschwerderecht","id=\"tage2\"")))
chk("Status nennt die Frist",p.get("/api/public/bewerbung").json()["aufbewahrung_tage"]==180)
