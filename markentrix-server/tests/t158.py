"""Kontakte außerhalb des Portals (Telefon, WhatsApp ...) in der Kundenakte."""
import httpx, time, subprocess
from datetime import date, timedelta
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time()))
kid=a.post("/api/admin/kunden",json={"firma":f"Kontaktfirma {sfx}","ansprechpartner":"Karl Kontakt","email":f"kk{sfx}@k.de","telefon":"0511 123456","strasse":"Weg 1","plz":"29221","ort":"Celle","branche":"Kfz","paket_code":"KI_ONE"}).json()["id"]
r=a.post(f"/api/admin/kunden/{kid}/kontakte",json={"kanal":"whatsapp","richtung":"eingehend","notiz":"Fragt nach Öffnungszeiten auf der Website"}); chk("WhatsApp festgehalten",r.status_code==200 and r.json()["aufgabe"] is None,r.text)
r=a.post(f"/api/admin/kunden/{kid}/kontakte",json={"kanal":"telefon","notiz":"Angebot besprochen","aufgabe_titel":"Angebot nachfassen","aufgabe_faellig":(date.today()+timedelta(days=3)).isoformat()}); chk("Telefonat mit Folgeaufgabe",r.status_code==200 and r.json()["aufgabe"],r.text)
chk("Folgeaufgabe steht in den Aufgaben",any(x["titel"]=="Angebot nachfassen" for x in a.get("/api/admin/aufgaben").json()))
chk("Folgeaufgabe ohne Datum: 422",a.post(f"/api/admin/kunden/{kid}/kontakte",json={"kanal":"telefon","notiz":"x","aufgabe_titel":"Y"}).status_code==422)
chk("Unbekannter Kanal: 422",a.post(f"/api/admin/kunden/{kid}/kontakte",json={"kanal":"brieftaube","notiz":"x"}).status_code==422)
chk("Leere Notiz: 422",a.post(f"/api/admin/kunden/{kid}/kontakte",json={"kanal":"telefon","notiz":""}).status_code==422)
chk("Falsche Richtung: 422",a.post(f"/api/admin/kunden/{kid}/kontakte",json={"kanal":"telefon","richtung":"quer","notiz":"x"}).status_code==422)
chk("Zukunft: 422",a.post(f"/api/admin/kunden/{kid}/kontakte",json={"kanal":"telefon","notiz":"x","zeit":(time.strftime("%Y-%m-%dT%H:%M:%S+00:00",time.gmtime(time.time()+86400*3)))}).status_code==422)
chk("Unbekannter Kunde: 404",a.post("/api/admin/kunden/00000000-0000-0000-0000-000000000000/kontakte",json={"kanal":"telefon","notiz":"x"}).status_code==404)
d=a.get(f"/api/admin/kunden/{kid}/kontakte").json(); chk("Liste neueste zuerst, 2 Kanäle",len(d["kontakte"])==2 and d["kontakte"][0]["kanal"]=="telefon" and {x["kanal"] for x in d["kanaele"]}=={"telefon","whatsapp"},d)
z=a.get(f"/api/admin/kunden/{kid}/zeitleiste",params={"art":"kontakt"}).json(); chk("Kontakte in der Zeitleiste",len(z["eintraege"])==2 and any("Whatsapp" in e["titel"] for e in z["eintraege"]),z["eintraege"])
cid=d["kontakte"][0]["id"]; chk("Löschen",a.delete(f"/api/admin/kontakte/{cid}").status_code==200 and a.delete(f"/api/admin/kontakte/{cid}").status_code==404 and len(a.get(f"/api/admin/kunden/{kid}/kontakte").json()["kontakte"])==1)
c=httpx.Client(base_url=B,headers=H); chk("Ohne Anmeldung gesperrt",c.get(f"/api/admin/kunden/{kid}/kontakte").status_code in (401,403))
