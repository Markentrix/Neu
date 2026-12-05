"""Mail-Freigabe: Scheitert das Vormerken, geht die Mail NICHT von allein raus (kein Versand ohne Freigabe)."""
import httpx, time, subprocess, os, sys
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, mailer, mailfreigabe
db.open_pool()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
def mailtext():
    try: return open("/var/tmp/pt/mails.txt").read()
    except FileNotFoundError: return ""
sfx=str(int(time.time())); adr=f"kunde{sfx}@beispiel.de"
tok=mailfreigabe.QUELLE.set("lead_folgemails")
try:
    ok,txt=mailer.senden(adr,f"Normal {sfx}","Hallo")
    chk("Job-Mail wird normal vorgemerkt",ok and txt==mailfreigabe.VORGEMERKT,(ok,txt))
    orig=mailfreigabe.automatik_an
    def kaputt(cur): raise RuntimeError("Datenbank weg")
    mailfreigabe.automatik_an=kaputt
    ok,txt=mailer.senden(adr,f"Kaputt {sfx}","Hallo")
    mailfreigabe.automatik_an=orig
    time.sleep(1.5)
    chk("Vormerken scheitert: nicht gesendet, Fehler gemeldet",ok is False and "Freigabe" in txt,(ok,txt))
    chk("Vormerken scheitert: Mail ist nicht rausgegangen",f"Kaputt {sfx}" not in mailtext())
finally:
    mailfreigabe.QUELLE.reset(tok)
