"""Abläufe mit Fristen: Neukunde, Kündigung, Monatsabschluss."""
import httpx, time, os, sys, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, routes_ablaeufe
db.open_pool()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time()))
l=a.get("/api/admin/ablaeufe").json(); chk("Vorlagen: Neukunde, Kündigung, Monatsabschluss",{x["code"] for x in l}=={"gewonnen","kuendigung","monatsabschluss"} and all(x["schritte"] for x in l),[x["code"] for x in l])
k=a.post("/api/admin/kunden",json={"firma":f"Ablaufkunde {sfx}","ansprechpartner":"Anna Ablauf","email":f"aa{sfx}@k.de","telefon":"0511 123456","strasse":"Weg 1","plz":"29221","ort":"Celle","branche":"Kfz","paket_code":"KI_ONE"}).json(); kid=k["id"]
d=a.get(f"/api/admin/kunden/{kid}/ablaeufe").json(); chk("Anfangs nichts laufend, zwei Abläufe verfügbar",d["laufend"]==[] and {x["code"] for x in d["verfuegbar"]}=={"gewonnen","kuendigung"},d)
r=a.post(f"/api/admin/kunden/{kid}/ablauf",json={"code":"gewonnen"}); chk("Neukunden-Ablauf gestartet",r.status_code==200 and r.json()["aufgaben"]==6,r.text)
chk("Zweiter Start: 409",a.post(f"/api/admin/kunden/{kid}/ablauf",json={"code":"gewonnen"}).status_code==409)
chk("Monatsabschluss nicht für Kunden: 400",a.post(f"/api/admin/kunden/{kid}/ablauf",json={"code":"monatsabschluss"}).status_code==400)
chk("Unbekannter Kunde: 404",a.post("/api/admin/kunden/00000000-0000-0000-0000-000000000000/ablauf",json={"code":"gewonnen"}).status_code==404)
d=a.get(f"/api/admin/kunden/{kid}/ablaeufe").json(); g=d["laufend"][0]
chk("Fortschritt 0 von 6, Fristen aufsteigend, nur Kündigung noch verfügbar",g["erledigt"]==0 and g["gesamt"]==6 and [s["faellig_am"] for s in g["schritte"]]==sorted(s["faellig_am"] for s in g["schritte"]) and [x["code"] for x in d["verfuegbar"]]==["kuendigung"],d)
chk("Aufgaben stehen in der Aufgabenliste",int(sql(f"select count(*) from aufgaben where kunden_id='{kid}' and status='offen' and auto_schluessel like 'ablauf:gewonnen:%'"))==6)
aid=g["schritte"][0]["id"]; chk("Aufgabe erledigen",a.patch(f"/api/admin/aufgaben/{aid}",json={"status":"erledigt"}).status_code==200)
g=a.get(f"/api/admin/kunden/{kid}/ablaeufe").json()["laufend"][0]; chk("Fortschritt 1 von 6",g["erledigt"]==1)
# überfällig -> Gesundheit
sql(f"update aufgaben set faellig_am=current_date-5 where kunden_id='{kid}' and status='offen'")
x=[q for q in a.get("/api/admin/kunden-gesundheit").json()["kunden"] if q["id"]==kid][0]; chk("Überfällige Schritte erscheinen in der Kunden-Gesundheit",any("Aufgabe(n)" in t for t in x["gruende"]),x["gruende"])
# Monatsabschluss
chk("Monat ungültig: 422",a.post("/api/admin/ablauf-monat",json={"monat":"2026-13"}).status_code==422)
mon=f"20{30+int(sfx[-2:])%60:02d}-05"
r=a.post("/api/admin/ablauf-monat",json={"monat":mon}); chk("Monatsabschluss gestartet",r.status_code==200 and r.json()["aufgaben"]==7,r.text)
chk("Monat doppelt: 409",a.post("/api/admin/ablauf-monat",json={"monat":mon}).status_code==409)
o=a.get("/api/admin/ablaeufe-offen").json()["laufend"]; chk("Übersicht zeigt Monatsabschluss und Neukunde",any(x["code"]=="monatsabschluss" and x["ref"]==mon for x in o) and any(x["ref"]==kid for x in o),[x["code"] for x in o])
chk("Monatsabschluss-Aufgaben ohne Kunde",sql(f"select count(*) from aufgaben where auto_schluessel like 'ablauf:monatsabschluss:{mon}:%' and kunden_id is null")=="7")
n=routes_ablaeufe.monatsabschluss_job(); n2=routes_ablaeufe.monatsabschluss_job()
chk("Job legt den Vormonat einmal an",n2 is False,(n,n2))
# Rechte
c=httpx.Client(base_url=B,headers=H)
chk("Ohne Anmeldung gesperrt",c.get("/api/admin/ablaeufe").status_code in (401,403) and c.post("/api/admin/ablauf-monat",json={"monat":mon}).status_code in (401,403))
