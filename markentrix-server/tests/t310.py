"""N03 (Rest): Monatsbericht, AVV-/Vertrags-Erinnerung und Lead-Folgemails gelten erst nach echtem Versand als versendet."""
import time, os, sys, subprocess, httpx
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from datetime import date
from app import db, mailfreigabe, jobs, jobs_vertrieb
db.open_pool(); sfx=str(int(time.time()))
def job(q,f):
    t=mailfreigabe.QUELLE.set(q)
    try: return f()
    finally: mailfreigabe.QUELLE.reset(t)
kid=a.post("/api/admin/kunden",json={"firma":f"N03b {sfx}","paket_code":"KI_ONE","email":f"n03b{sfx}@kunde-extern.de","ansprechpartner":"Tina Test"}).json()["id"]
sql(f"update kunden set status='aktiv' where id='{kid}'")
# Monatsbericht
r=job("monatsberichte",lambda: jobs.bericht_senden(kid,date.today().replace(day=1)))
chk("Bericht: vorgemerkt, nicht 'gesendet'",r["vorgemerkt"] is True and r["gesendet"] is False,r)
chk("Bericht: versendet_am bleibt leer",sql(f"select versendet_am is null from berichte where id='{r['id']}'")=="t")
mid=sql(f"select id from mail_ausgang where status='wartet' and folge->>'id'='{r['id']}' and folge->>'typ'='bericht'")
chk("Bericht: wartende Mail trägt die Folge",bool(mid))
chk("Bericht: Freigabe sendet",a.post(f"/api/admin/mail-ausgang/{mid}/senden").status_code==200)
chk("Bericht: nach Freigabe versendet_am gesetzt",sql(f"select versendet_am is not null from berichte where id='{r['id']}'")=="t")
# AVV-Erinnerung
avv=sql(f"insert into avv (kunden_id,version,gesendet_am) values ('{kid}','v1',now()) returning id").splitlines()[0]
with db.tx("system") as cur:
    mailfreigabe.folge_anwenden(cur,{"folge":{"typ":"avv_erinnerung","id":avv}},None)
chk("AVV: Folge zählt Erinnerung erst bei Anwendung",sql(f"select erinnerungen from avv where id='{avv}'")=="1")
# Vertrag
vd=sql(f"insert into vertragsdokumente (art,kunden_id,gesendet_am,gesendet_an) values ('referenz','{kid}',now(),'x@kunde-extern.de') returning id").splitlines()[0]
with db.tx("system") as cur:
    mailfreigabe.folge_anwenden(cur,{"folge":{"typ":"vertrag_erinnerung","id":vd}},None)
chk("Vertrag: Folge zählt Erinnerung",sql(f"select erinnerungen from vertragsdokumente where id='{vd}'")=="1")
# Lead-Folge
lid=a.post("/api/admin/leads",json={"firma":f"N03b Lead {sfx}","telefon":f"0511{sfx}","email":f"l{sfx}@kunde-extern.de","ansprache_grundlage":"anfrage"}).json()["id"]
with db.tx("system") as cur:
    mailfreigabe.folge_anwenden(cur,{"folge":{"typ":"lead_aktivitaet","lead_id":lid,"text":"Automatische Folgemail 1"}},None)
chk("Lead: Aktivität erst nach Freigabe als gesendet",sql(f"select count(*) from lead_aktivitaeten where lead_id='{lid}' and art='mail_gesendet' and inhalt like '%nach Freigabe gesendet%'")=="1")
