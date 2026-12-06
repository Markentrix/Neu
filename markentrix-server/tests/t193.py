"""Ansicht als: Admin sieht Kunden- und Vertriebsansicht (nur lesen, 30 Minuten), Beenden bringt ihn zurück, alles im Protokoll."""
import httpx, time, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
sfx=str(int(time.time())+193)
admin_id=a.get("/api/me").json()["id"]

k=a.post("/api/admin/kunden",json={"firma":f"Ansicht Kunde {sfx}","ansprechpartner":"Ada Ansicht","email":f"ak{sfx}@k.de","telefon":"0511 5","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()["id"]
p=a.post("/api/admin/vertrieb/partner",json={"name":f"Vera Ansicht {sfx}","email":f"va{sfx}@v.de","status":"aktiv","einladen":True}).json()["id"]
leer=a.post("/api/admin/vertrieb/partner",json={"name":f"Ohne Zugang {sfx}","status":"aktiv","einladen":False}).json()["id"]

# --- Kundenansicht
r=a.post("/api/admin/ansicht",json={"kunden_id":k}); chk("Kundenansicht startet",r.status_code==200 and r.json()["ziel"]=="/app",r.text)
me=a.get("/api/me").json()
chk("Danach ist man als Kunde unterwegs, mit Ansicht-Markierung",me["rolle"]=="kunde" and me["kunden_id"]==k and me["ansicht"] and me["ansicht"]["bis"],me)
chk("Kunden-Startseite lässt sich ansehen",a.get("/api/kunde/start").status_code==200,a.get("/api/kunde/start").text)
r=a.post("/api/kunde/kontakte",json={"name":"Soll nicht entstehen","telefon":"0511 1"}); chk("Schreiben ist gesperrt (POST)",r.status_code==403 and "Ansichtsmodus" in r.text,(r.status_code,r.text))
r=a.patch("/api/kunde/profil",json={"name":"Hacker"}); chk("Schreiben ist gesperrt (PATCH)",r.status_code==403,(r.status_code,r.text))
r=a.delete("/api/kunde/kontakte/00000000-0000-0000-0000-000000000000"); chk("Löschen ist gesperrt (DELETE)",r.status_code==403,(r.status_code,r.text))
chk("Admin-Bereich ist in der Kundenansicht zu",a.get("/api/admin/kunden").status_code==403)
chk("Verschachtelt starten geht nicht",a.post("/api/admin/ansicht",json={"kunden_id":k}).status_code==403)
r=a.post("/api/ansicht/beenden"); chk("Beenden klappt, Ziel ist der Admin",r.status_code==200 and r.json()["ziel"]=="/admin",r.text)
me=a.get("/api/me").json(); chk("Wieder als Admin angemeldet (ohne neues Passwort)",me["rolle"]=="admin" and me["id"]==admin_id and not me["ansicht"],me)
chk("Admin kann wieder schreiben",a.get("/api/admin/kunden").status_code==200)
chk("Ansichtssitzung ist gelöscht",sql(f"select count(*) from sitzungen where ansicht_von='{admin_id}'")=="0")
chk("Beenden ohne Ansicht: 400",a.post("/api/ansicht/beenden").status_code==400)

# --- Vertriebsansicht
r=a.post("/api/admin/ansicht",json={"vertriebspartner_id":p}); chk("Vertriebsansicht startet",r.status_code==200 and r.json()["ziel"]=="/vertrieb",r.text)
me=a.get("/api/me").json(); chk("Jetzt als Vertriebler",me["rolle"]=="vertrieb" and me["vertriebspartner_id"]==p and me["ansicht"],me)
chk("Leads des Vertrieblers lassen sich ansehen",a.get("/api/vertrieb/leads").status_code==200,a.get("/api/vertrieb/leads").text)
r=a.post("/api/vertrieb/leads",json={"firma":"Soll nicht entstehen","telefon":"0511 0"}); chk("Lead anlegen ist gesperrt",r.status_code==403 and "Ansichtsmodus" in r.text,(r.status_code,r.text))
chk("Kein Lead wurde angelegt",sql("select count(*) from leads where firma='Soll nicht entstehen'")=="0")
chk("Abmelden/Beenden geht",a.post("/api/ansicht/beenden").status_code==200)

# --- Fehlerfälle
r=a.post("/api/admin/ansicht",json={"vertriebspartner_id":leer}); chk("Ohne aktiven Zugang: verständlicher Fehler",r.status_code==404 and "Zugang" in r.text,(r.status_code,r.text))
chk("Weder noch: 400",a.post("/api/admin/ansicht",json={}).status_code==400)
chk("Beides: 400",a.post("/api/admin/ansicht",json={"kunden_id":k,"vertriebspartner_id":p}).status_code==400)
chk("Ungültige ID: 404",a.post("/api/admin/ansicht",json={"kunden_id":"kaputt"}).status_code==404)
chk("Ohne Anmeldung: 401",httpx.Client(base_url=B,headers=H).post("/api/admin/ansicht",json={"kunden_id":k}).status_code==401)

# --- Protokoll und Ablauf
n=sql(f"select count(*) from audit_log where aktion='ansicht_start' and benutzer_id='{admin_id}' and zeit>now()-interval '10 minutes'")
e=sql(f"select count(*) from audit_log where aktion='ansicht_ende' and benutzer_id='{admin_id}' and zeit>now()-interval '10 minutes'")
chk("Start und Ende stehen im Protokoll (auf den Admin)",int(n)>=2 and int(e)>=2,(n,e))
a.post("/api/admin/ansicht",json={"kunden_id":k})
sql(f"update sitzungen set ablauf=now()-interval '1 minute' where ansicht_von='{admin_id}'")
chk("Abgelaufene Ansicht gilt nicht mehr (401)",a.get("/api/me").status_code==401)
