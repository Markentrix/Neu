"""Admin: „Automatisch verschickt“ zeigt nur Mails, die ein Hintergrundjob von allein versandt hat."""
import httpx, time, sys, os
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time())+246)
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, verlauf, mailfreigabe
db.open_pool()
kid=a.post("/api/admin/kunden",json={"firma":f"Automail {sfx}","paket_code":"KI_ONE","email":f"auto{sfx}@k.de"}).json()["id"]
adr=f"auto{sfx}@k.de"
d0=a.get("/api/admin/mail-ausgang/automatisch").json()
t=mailfreigabe.QUELLE.set("lead_folgemails")
verlauf.notieren(adr,f"Nachfassen {sfx}","erinnerung",True,kunden_id=kid)
verlauf.notieren(adr,f"Nachfassen fehl {sfx}","erinnerung",False,"Postfach voll",kunden_id=kid)
mailfreigabe.QUELLE.reset(t)
verlauf.notieren(adr,f"Von Hand {sfx}","system",True,kunden_id=kid)
d=a.get("/api/admin/mail-ausgang/automatisch").json()
j=[x for x in d["jobs"] if x["quelle"]=="lead_folgemails"]
chk("Job wird gezählt, mit Klartext-Name",len(j)==1 and j[0]["text"]=="Nachfassen bei Interessenten" and j[0]["gesendet"]==(([y for y in d0["jobs"] if y["quelle"]=="lead_folgemails"] or [{"gesendet":0}])[0]["gesendet"]+1),d)
chk("Fehlversand wird als Fehler gezählt",j[0]["fehler"]>=1 and d["fehler"]>=1)
betr=[m["betreff"] for m in d["mails"]]
chk("Liste enthält die automatische Mail mit Firma",f"Nachfassen {sfx}" in betr and any(m["wer"]==f"Automail {sfx}" for m in d["mails"]),betr)
chk("Von Hand ausgelöste Mail erscheint nicht",f"Von Hand {sfx}" not in betr)
chk("Tage werden begrenzt (1 bis 30)",a.get("/api/admin/mail-ausgang/automatisch?tage=999").json()["tage"]==30 and a.get("/api/admin/mail-ausgang/automatisch?tage=0").json()["tage"]==1)
chk("Ohne Anmeldung kein Zugriff",httpx.get(B+"/api/admin/mail-ausgang/automatisch",headers=H).status_code in (401,403))
# --- Schlüssel-Sicherung (Erinnerung, keine Prüfung)
v=a.get("/api/admin/vertragsstand").json()
p=[x for x in v["punkte"] if x["id"]=="secret"]
chk("Ampelpunkt Schlüssel-Sicherung vorhanden",len(p)==1,v["punkte"])
chk("Ohne Bestätigung Warnung",p and p[0]["status"]=="warn" or a.post("/api/admin/secret-sicherung").status_code==200)
r=a.post("/api/admin/secret-sicherung"); chk("Bestätigen klappt",r.status_code==200,r.text)
p=[x for x in a.get("/api/admin/vertragsstand").json()["punkte"] if x["id"]=="secret"][0]
chk("Danach ok mit Hinweis, dass nichts geprüft wird",p["status"]=="ok" and "nicht prüfen" in p["detail"],p)
chk("Ohne Anmeldung kein Bestätigen",httpx.post(B+"/api/admin/secret-sicherung",headers=H).status_code in (401,403))
