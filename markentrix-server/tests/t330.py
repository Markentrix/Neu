"""E11: Veröffentlichungszustand einer Website wird erst mit der Rückmeldung des Server-Dienstes „erfolgreich“; Fehler bleiben sichtbar."""
import httpx, time, subprocess, io, json, os, sys, zipfile
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time())+3300)
kid=a.post("/api/admin/kunden",json={"firma":f"E330 {sfx}","ansprechpartner":"Tina Test","email":f"e330{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
S="/var/tmp/pt/s"; Q="/var/tmp/pt/b/queue"
os.makedirs("/var/tmp/pt/b/caddy/sites",exist_ok=True); open("/var/tmp/pt/b/mode","w").write("extern")
def zipb(d):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        for n,c in d.items(): z.writestr(n,c)
    return b.getvalue()
def up(daten,name): return a.post("/api/admin/websites/upload",files={"datei":("site.zip",daten,"application/zip")},data={"art":"live","name":name,"kunden_id":kid,"dienste_skript":"0"})
def worker(): return subprocess.run(["python3","/home/claude/markentrix-server/bin/worker.py"],env={**os.environ,"MK_BASE":"/var/tmp/pt/b","MK_SITES":S},capture_output=True,text=True).stdout
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0",QUEUE_DIR=Q)
from app import db, jobs
from app.db import tx
db.open_pool()
def lauf():
    with tx("system") as cur: c=jobs.einstellungen_lesen(cur)
    jobs.veroeffentlichung_wacht(c)
dom=f"e330{sfx}.de"
r=up(zipb({"index.html":"<html><body>V1</body></html>"}),dom); chk("Upload angenommen",r.status_code==200,r.text)
def st(): return sql(f"select coalesce(veroeffentlichung_status,'-')||'|'||(veroeffentlichung_am is not null)||'|'||status from websites where domain='{dom}'")
chk("Nach dem Upload: beauftragt, noch nicht bestätigt",st()=="beauftragt|false|live",st())
lauf(); chk("Ohne Rückmeldung des Server-Dienstes bleibt es beauftragt",st()=="beauftragt|false|live",st())
worker(); lauf()
chk("Nach erfolgreicher Rückmeldung: erfolgreich mit Zeitpunkt",st()=="erfolgreich|true|live",st())
lauf(); chk("Wiederholter Lauf ändert nichts",st()=="erfolgreich|true|live")
# Fehlschlag: zweiter Upload, Rückmeldung fehlgeschlagen
r=up(zipb({"index.html":"<html><body>V2</body></html>"}),dom); uid=sql(f"select veroeffentlichung_upload from websites where domain='{dom}'")
chk("Neuer Upload setzt wieder auf beauftragt",st()=="beauftragt|true|live" and bool(uid),(st(),uid))
for f in os.listdir(Q):
    if f.startswith("auftrag-") and uid in open(f"{Q}/{f}").read(): os.unlink(f"{Q}/{f}")
open(f"{Q}/ergebnis-{uid}.json","w").write(json.dumps({"id":uid,"aktion":"veroeffentlichen","art":"live","name":dom,"ok":False,"text":"Fehlgeschlagen: Testfall"}))
lauf()
chk("Fehlgeschlagene Rückmeldung ist sichtbar gespeichert",sql(f"select veroeffentlichung_status||'|'||veroeffentlichung_text from websites where domain='{dom}'")=="fehlgeschlagen|Fehlgeschlagen: Testfall",sql(f"select veroeffentlichung_status from websites where domain='{dom}'"))
w=[x for x in a.get(f"/api/admin/kunden/{kid}").json().get("websites",[]) if x["domain"]==dom]
chk("Kundenakte liefert den Veröffentlichungszustand",bool(w) and w[0].get("veroeffentlichung_status")=="fehlgeschlagen",w)
# Aufräumen (andere Tests zählen Dateien im Zwischenordner und in der Warteschlange)
import shutil, glob
for p in glob.glob(f"{Q}/ergebnis-{uid}.json")+glob.glob(f"{Q}/ergebnis-*.json"):
    try: os.unlink(p)
    except OSError: pass
shutil.rmtree(f"{S}/live/.upload-{uid}",ignore_errors=True)
for f in glob.glob(f"{Q}/auftrag-*.json"):
    try:
        if dom in open(f).read(): os.unlink(f)
    except OSError: pass
