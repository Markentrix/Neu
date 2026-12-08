"""Anmelde-Alarm: erste Anmeldung still, bekanntes Gerät still, neues Gerät und 5 Fehlversuche melden per Mail."""
import httpx, time, email, email.header
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def mails(an):
    try: rohe=[email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
    return [str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))) for m in rohe if an in str(m["To"])]
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3600)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
adr=f"alarm{sfx}@v.de"
p=a.post("/api/admin/vertrieb/partner",json={"name":f"Alarm {sfx}","email":adr,"status":"aktiv"}).json(); pid=p["id"]
tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"AlarmPasswort123456"}); time.sleep(1.5)
WIN={"User-Agent":"Mozilla/5.0 (Windows NT 10.0) Chrome/120.0"}; IPH={"User-Agent":"Mozilla/5.0 (iPhone; CPU iPhone OS 17) Safari/604.1"}
def login(h,pw="AlarmPasswort123456"): return httpx.post(B+"/api/login",headers={**H,**h},json={"email":adr,"password":pw}).status_code
n0=len([x for x in mails(adr) if "Neue Anmeldung" in x])
chk("Erste Anmeldung",login(WIN)==200); time.sleep(1.5)
chk("Erste Anmeldung meldet nichts",len([x for x in mails(adr) if "Neue Anmeldung" in x])==n0)
login(WIN); time.sleep(1.5); chk("Bekanntes Gerät meldet nichts",len([x for x in mails(adr) if "Neue Anmeldung" in x])==n0)
chk("Neues Gerät",login(IPH)==200); time.sleep(2.5)
chk("Neues Gerät: Mail",len([x for x in mails(adr) if "Neue Anmeldung" in x])==n0+1,mails(adr))
login(IPH); time.sleep(1.5); chk("Dasselbe Gerät danach: keine zweite Mail",len([x for x in mails(adr) if "Neue Anmeldung" in x])==n0+1)
for _ in range(5): login(WIN,"falsch12345678")
time.sleep(2.5); chk("5 Fehlversuche: genau eine Mail",len([x for x in mails(adr) if "fehlgeschlagene Anmeldeversuche" in x])==1,mails(adr))
for _ in range(2): login(WIN,"falsch12345678")
time.sleep(2); chk("Weitere Versuche: keine weitere Mail",len([x for x in mails(adr) if "fehlgeschlagene Anmeldeversuche" in x])==1)
