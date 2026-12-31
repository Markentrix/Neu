"""Audit F04/F05: Mail-Freigabe nimmt mehrere Anhänge (Rechnung mit PDF + AGB) an und sendet sie nach Freigabe vollständig."""
import httpx, time, email, os, sys, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":PW})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, mailer, mailfreigabe
db.open_pool()
sfx=str(int(time.time()))
adr=f"anhang{sfx}@kunde-extern.de"
tok=mailfreigabe.QUELLE.set("mahnlauf")
try:
    ok,grund=mailer.senden(adr,"Rechnung mit zwei Anhängen","Hallo",[("r.pdf",b"%PDF-1 Rechnung","application/pdf"),("agb.pdf",b"%PDF-1 AGB","application/pdf")])
finally:
    mailfreigabe.QUELLE.reset(tok)
chk("Vormerken mit Anhangliste klappt", ok and grund==mailfreigabe.VORGEMERKT, grund)
d=a.get("/api/admin/mail-ausgang").json()["wartend"]; w=[x for x in d if x["an"]==adr]
chk("Mail wartet auf Freigabe", len(w)==1, d)
if w:
    r=a.post(f"/api/admin/mail-ausgang/{w[0]['id']}/senden"); chk("Freigabe sendet", r.status_code==200, r.text)
    time.sleep(1.5)
    m=[x for x in mails() if adr in str(x["To"])]
    namen=[p.get_filename() for x in m for p in x.walk() if p.get_filename()]
    chk("beide Anhänge kommen an", sorted(namen)==["agb.pdf","r.pdf"], namen)
# Audit F06: Zwischenstatus 'sendet' – unterbrochener Versand gilt nie als gesendet
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
adr2=f"f06{sfx}@kunde-extern.de"
tok=mailfreigabe.QUELLE.set("mahnlauf")
try: mailer.senden(adr2,"F06 Probe","Hallo")
finally: mailfreigabe.QUELLE.reset(tok)
mid=sql(f"select id from mail_ausgang where an='{adr2}'")
chk("F06: Mail vorgemerkt",bool(mid))
sql(f"update mail_ausgang set status='sendet', entschieden_am=now() where id={mid}")
chk("F06: frisch im Versand: Freigabe 409 (kein Doppelversand)",a.post(f"/api/admin/mail-ausgang/{mid}/senden").status_code==409)
d=a.get("/api/admin/mail-ausgang").json()["wartend"]; z=[x for x in d if x["an"]==adr2]
chk("F06: frischer Versand erscheint als 'läuft', nicht als gesendet",len(z)==1 and z[0]["status"]=="sendet" and z[0].get("laeuft") and not z[0].get("unklar"),z)
sql(f"update mail_ausgang set entschieden_am=now()-interval '20 minutes' where id={mid}")
d=a.get("/api/admin/mail-ausgang").json()["wartend"]; z=[x for x in d if x["an"]==adr2]
chk("F06: nach 10 Minuten eindeutig 'unklar'",len(z)==1 and z[0].get("unklar") and not z[0].get("laeuft"),z)
chk("F06/N12: Erneutes Senden ohne Bestätigung abgewiesen",a.post(f"/api/admin/mail-ausgang/{mid}/senden").status_code==409)
r=a.post(f"/api/admin/mail-ausgang/{mid}/senden",json={"bestaetigt":True}); chk("F06: nach Zeitüberschreitung bewusst erneut senden",r.status_code==200,r.text)
chk("F06: Endstatus gesendet",sql(f"select status from mail_ausgang where id={mid}")=="gesendet")
