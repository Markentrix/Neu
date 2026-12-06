"""Willkommen für neue Vertriebler: Glocke und Mail nach dem ersten Annehmen der Einladung, Admin wird informiert, bei erneuter Einladung (Passwort zurücksetzen) nicht noch einmal."""
import httpx, time, subprocess, email, email.header
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def betreff(m): return str(email.header.make_header(email.header.decode_header(m["Subject"] or "")))
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3000)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
adr=f"neu{sfx}@v.de"
p=a.post("/api/admin/vertrieb/partner",json={"name":f"Neuer Vertriebler {sfx}","email":adr,"status":"aktiv"}).json(); pid=p["id"]
def einladen(): return a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
bn=lambda teil: int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.email='{adr}' and n.titel like '{teil}%'") or 0)
adm=lambda: int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.rolle='admin' and n.titel='Vertriebler ist startklar' and n.text like '%{sfx}%'") or 0)
chk("Vor dem Annehmen keine Willkommensnachricht",bn("Willkommen")==0)
r=httpx.post(B+"/api/einladung",headers=H,json={"token":einladen(),"password":"NeuPasswort123456"}); time.sleep(2)
chk("Einladung angenommen",r.status_code==200,r.text)
chk("Glocke: Willkommen bei Markentrix",bn("Willkommen bei Markentrix")==1)
chk("Mail mit den ersten Schritten",any(adr in str(m["To"]) and "ersten Schritte" in betreff(m) for m in mails()))
chk("Admin erfährt, dass der Vertriebler startklar ist",adm()==1)
txt=[m for m in mails() if adr in str(m["To"])][-1]
t="".join(x.get_payload(decode=True).decode("utf8","replace") for x in txt.walk() if x.get_content_type()=="text/plain")
chk("Mail ist mit „Markentrix-Team“ signiert und nennt Konto und Vertrag","Markentrix-Team" in t and "Konto" in t and "Mein Vertrag" in t and "Claude" not in t,t[-300:])
r=httpx.post(B+"/api/einladung",headers=H,json={"token":einladen(),"password":"NeuPasswort654321x"}); time.sleep(1.5)
chk("Neue Einladung/Passwort zurücksetzen: keine zweite Willkommensnachricht",r.status_code==200 and bn("Willkommen bei Markentrix")==1 and adm()==1)
