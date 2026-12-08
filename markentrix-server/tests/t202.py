"""Mail-Check vor dem Start: Beispielmails an den Admin, Anrede „du“ und Signatur bei Vertriebsmails, Kundenmails bleiben beim „Sie“."""
import httpx, time, subprocess, email, email.header
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def betreff(m): return str(email.header.make_header(email.header.decode_header(m["Subject"] or "")))
def text(m): return "".join(x.get_payload(decode=True).decode("utf8","replace") for x in m.walk() if x.get_content_type()=="text/plain")
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
chk("Ohne Login: 401",httpx.Client(base_url=B,headers=H).post("/api/admin/mailtest/vertrieb").status_code==401)
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
vor=len(mails())
r=a.post("/api/admin/mailtest/vertrieb"); j=r.json(); time.sleep(2)
chk("Mailtest läuft",r.status_code==200 and j["ok"] is True and len(j["mails"])==5 and all(x["ok"] for x in j["mails"]),r.text)
chk("Fünf Mails an den Admin angekommen",len([m for m in mails()[vor:] if "chef@test.de" in str(m["To"])])==5,len(mails())-vor)
neu=mails()[vor:]
ein=[m for m in neu if "Dein Zugang" in betreff(m)]
chk("Einladung an Vertriebler im Du-Ton",len(ein)==1 and "Bitte lege" in text(ein[0]) and ("Dein Markentrix-Team" in text(ein[0]) or "Christian Wien" in text(ein[0])) and "Ihr Zugang" not in text(ein[0]),text(ein[0])[-300:] if ein else neu)
erin=[m for m in neu if "Erinnerung: Unser Gespräch" in betreff(m)]
chk("Mail an Interessenten bleibt beim „Sie“",len(erin)==1 and "sagen Sie" in text(erin[0]) and ("Ihr Markentrix-Team" in text(erin[0]) or "Christian Wien" in text(erin[0])),text(erin[0])[-200:] if erin else "")
chk("Alle Vertriebsmails ohne KI-Namen",all("Claude" not in text(m) and "Anthropic" not in text(m) for m in neu))
chk("Antwort enthält Absender und DNS-Feld",j["absender"]=="info@markentrix.de" and "dns" in j,j)
chk("Prüfung ist begrenzt (Rate-Limit)",any(a.post("/api/admin/mailtest/vertrieb").status_code==429 for _ in range(6)))
