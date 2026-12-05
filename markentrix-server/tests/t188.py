"""Alle Hintergrundjobs einmal durchlaufen lassen (auch zu einer Werktags-Uhrzeit, zu der die zeitgesteuerten Jobs wirklich arbeiten): keiner darf abstürzen."""
import httpx, time, subprocess, os, sys
from datetime import datetime, timezone
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, jobs
db.open_pool()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time()))
k=a.post("/api/admin/kunden",json={"firma":f"Jobkunde {sfx}","ansprechpartner":"Jana Job","email":f"jj{sfx}@k.de","telefon":"0511 123456","strasse":"Weg 1","plz":"29221","ort":"Celle","branche":"Kfz","paket_code":"KI_ONE","einladen":False})
chk("Kunde angelegt",k.status_code==200,k.text)
l=a.post("/api/admin/leads",json={"firma":f"Joblead {sfx}","ansprechpartner":"Jo Lead","email":f"jl{sfx}@l.de","telefon":"0511 7654321","quelle":"manuell"})
chk("Lead angelegt",l.status_code in (200,201),l.text)

def lauf(titel):
    jobs._fehlserie.clear()
    jobs.tick()
    chk(f"{titel}: kein Job ist abgestürzt",not jobs._fehlserie,dict(jobs._fehlserie))

lauf("Jobs zur jetzigen Zeit")

class Fix(datetime):   # Dienstag, 8.12.2026, 10:00 UTC: nach allen Uhrzeit-Sperren, kein Wochenende
    @classmethod
    def now(cls, tz=None): return cls(2026,12,8,10,0,tzinfo=tz or timezone.utc)
jobs.datetime=Fix
sql("delete from job_marker")
lauf("Jobs an einem Werktag um 10 Uhr")
