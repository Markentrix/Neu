"""Shop-Quittung (PDF/Mail) und Vertriebs-Bewerbungsseite (Standard aus, Einwilligung, Honigtopf, Einladen)."""
import httpx, time, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+5100)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
p=httpx.Client(base_url=B,headers=H,timeout=30)
# --- Bewerbung
chk("Seite /bewerbung liefert HTML",p.get("/bewerbung").status_code==200)
chk("Bewerbung standardmäßig aus",p.get("/api/public/bewerbung").json()["aktiv"] is False)
d={"name":f"Bewerber {sfx}","email":f"bew{sfx}@v.de","telefon":"0511123","einwilligung":True}
chk("Aus: 404",p.post("/api/public/bewerbung",json=d).status_code==404)
a.put("/api/admin/bewerbungen/aktiv",json={"aktiv":True})
chk("Ohne Einwilligung 400",p.post("/api/public/bewerbung",json={**d,"einwilligung":False}).status_code==400)
chk("Ungültige Mail 400",p.post("/api/public/bewerbung",json={**d,"email":"x"}).status_code==400)
chk("Honigtopf: ok, aber nichts gespeichert",p.post("/api/public/bewerbung",json={**d,"website":"spam"}).status_code==200 and sql(f"select count(*) from vertrieb_bewerbungen where email='bew{sfx}@v.de'")=="0")
rr=p.post("/api/public/bewerbung",json=d); chk("Bewerbung ok",rr.status_code==200 and sql(f"select count(*) from vertrieb_bewerbungen where email='bew{sfx}@v.de'")=="1",(rr.text,sql("select count(*) from vertrieb_bewerbungen")))
l=a.get("/api/admin/bewerbungen").json(); b=[x for x in l["bewerbungen"] if x["email"]==f"bew{sfx}@v.de"]
chk("Admin sieht Bewerbung",l["aktiv"] and len(b)==1 and b[0]["status"]=="neu",(l,sql("select status,email from vertrieb_bewerbungen"),a.get("/api/admin/bewerbungen").text[:300]))
r=a.post(f"/api/admin/bewerbungen/{b[0]['id']}/einladen"); chk("Einladen legt Vertriebler an",r.status_code==200 and "einladungslink" in r.json(),r.text)
chk("Partner existiert",sql(f"select count(*) from vertriebspartner where email='bew{sfx}@v.de'")=="1")
chk("Doppelt einladen 409",a.post(f"/api/admin/bewerbungen/{b[0]['id']}/einladen").status_code==409)
p.post("/api/public/bewerbung",json={**d,"email":f"b2{sfx}@v.de"}); b2=[x for x in a.get("/api/admin/bewerbungen").json()["bewerbungen"] if x["email"]==f"b2{sfx}@v.de"][0]
chk("Ablehnen",a.post(f"/api/admin/bewerbungen/{b2['id']}/ablehnen").status_code==200)
chk("Löschen",a.delete(f"/api/admin/bewerbungen/{b2['id']}").status_code==200)
chk("Ohne Login kein Admin-Zugriff",p.get("/api/admin/bewerbungen").status_code in (401,403))
a.put("/api/admin/bewerbungen/aktiv",json={"aktiv":False})
# --- Shop-Quittung
ok=a.post("/api/admin/kunden",json={"firma":f"Quittung GmbH {sfx}","email":f"q{sfx}@k.de","ansprechpartner":"Q Test","einladen":False})
chk("Kunde anlegbar (Vorbereitung)",ok.status_code in (200,201),ok.text)
import os, sys, datetime
os.environ.update({"DATABASE_URL":"postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest","PORTAL_SECRET":"testgeheimnis123","PORTAL_JOBS":"0"})
sys.path.insert(0,"portal")
from app.routes_shopquittung import quittung_pdf
b={"ref":"B-1","name":"Erika Muster","bezahlt_am":datetime.datetime(2026,12,1),"zwischensumme_cent":5000,"versand_cent":490,"gutschein_cent":1000,"gutschein_code":"ABC","summe_cent":5490}
pdfb=quittung_pdf({"firma":"Testshop","strasse":"Weg 1","plz":"29221","ort":"Celle"},b,[{"name":"Becher","farbe_name":"Blau","wunschtext":"Hallo","menge":2,"einzelpreis_cent":2500}])
chk("Quittungs-PDF wird erzeugt",pdfb[:4]==b"%PDF" and len(pdfb)>1500,len(pdfb))
