"""Mail-Qualität: Abmelde-Kopfzeilen (List-Unsubscribe, One-Click) und Inhaltsprüfung."""
import httpx, time, re, email, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+9600)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
def pr(**kw): return a.post("/api/admin/mail-qualitaet",json=kw).json()
r=pr(betreff="Kurze Frage zu Ihrer Website",text="Guten Tag,\n\nich habe mir Ihre Website angesehen. Hier der Link: https://markentrix.de/buchen\n\nHier abmelden: https://portal.markentrix.de/api/public/abmelden?t=abcdefghijklmnop1234")
chk("Sauberer Text: grün",r["ampel"]=="gruen" and not r["hinweise"],r)
r=pr(betreff="GRATIS WEBSITE!!! NUR HEUTE",text="Klicken Sie hier: https://bit.ly/abc und https://fremd.de/x")
t=" ".join(x["text"] for x in r["hinweise"]); chk("Spam-Text: rot mit Verkürzer, Werbewörtern, Abmeldelink",r["ampel"]=="rot" and "Verkürzer" in t and "Werbewörter" in t and "Kein Abmeldelink" in t and "Großbuchstaben" in t,r)
r=pr(betreff="Unterlagen",text="Anbei die Unterlagen.",werbung=False,erstmail=True,anhang=True); chk("Anhang in Erstmail: rot",r["ampel"]=="rot" and any("Anhang" in x["text"] for x in r["hinweise"]),r)
r=pr(betreff="Info",text="Hallo https://a.de https://b.de https://c.de https://d.de",werbung=False); chk("Viele und fremde Links gemeldet",any("Links" in x["text"] for x in r["hinweise"]),r)
chk("Nicht angemeldet: kein Zugriff",httpx.post(B+"/api/admin/mail-qualitaet",headers=H,json={"text":"x"}).status_code in (401,403))
# Header an echten Mails
lid=a.post("/api/admin/leads",json={"firma":f"Header {sfx}","telefon":"0511 7100001","ort":"Celle","plz":"29221","email":f"hd{sfx}@lead.de"}).json()["id"]
tok=sql(f"select coalesce(abmelde_token,'') from leads where id='{lid}'")
import sys,os
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, mailer
db.open_pool(); open("/var/tmp/pt/mails.txt","w").close()
t="a"*30
ok,g=mailer.lead_folge(f"hd{sfx}@lead.de","Frau X","Header GmbH","Kurze Frage","Guten Tag {name},\n\nkurze Frage.",t); time.sleep(1.5)
m=[x for x in mails() if f"hd{sfx}@lead.de" in str(x["To"])]
chk("Folgemail an Lead hat List-Unsubscribe",ok and m and "api/public/abmelden?t="+t in str(m[-1]["List-Unsubscribe"]) and m[-1]["List-Unsubscribe-Post"]=="List-Unsubscribe=One-Click",(ok,g,m and dict(m[-1].items())))
ok,g=mailer.senden(f"hd{sfx}@lead.de","Normale Systemmail","Hallo,\n\nnur eine Information."); time.sleep(1.5)
m=[x for x in mails() if "Normale Systemmail" in str(x["Subject"])]
chk("Systemmail ohne Abmeldelink: keine Kopfzeile",m and m[-1]["List-Unsubscribe"] is None)
ok,g=mailer.funnel_mail(f"hd{sfx}@lead.de","Ihr Website-Check","Hier Ihr Ergebnis.",t); time.sleep(1.5)
m=[x for x in mails() if "Website-Check" in str(x["Subject"])]
chk("Funnel-Mail hat List-Unsubscribe",ok and m and m[-1]["List-Unsubscribe"] is not None,(ok,g,[x["Subject"] for x in mails()]))
# One-Click: POST mit Token in der Adresse, ohne Formular
sql(f"update leads set abmelde_token='{t}x1234567890' where id='{lid}'")
r=httpx.post(B+f"/api/public/abmelden?t={t}x1234567890",data={"List-Unsubscribe":"One-Click"})
chk("One-Click-Abmeldung meldet ab",r.status_code==200 and sql(f"select abgemeldet from leads where id='{lid}'")=="t",(r.status_code,r.text[:200]))
