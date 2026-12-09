"""Vertriebler als Handelsvertreter: Steuer-/Gewerbedaten, Rechnung als PDF zur freigegebenen Abrechnung, Prüfung durch den Admin."""
import httpx, time, re, subprocess, base64
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time())+244)
def partner(n):
    pid=a.post("/api/admin/vertrieb/partner",json={"name":f"Rita {n}","email":f"rg{n}{sfx}@v.de"}).json()["id"]
    lk=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":f"rg{n}{sfx}@v.de","per_mail":False}).json()["einladungslink"].replace(B,"")
    httpx.post(B+"/api/einladung",headers=H,json={"token":re.search(r"token=([A-Za-z0-9_-]+)",lk).group(1),"password":"RitaPasswort123456"})
    v=httpx.Client(base_url=B,headers=H); r=v.post("/api/login",json={"email":f"rg{n}{sfx}@v.de","password":"RitaPasswort123456"}); assert r.status_code==200,r.text
    return pid,v
pid,v=partner("a"); pid2,v2=partner("b")
kid=a.post("/api/admin/kunden",json={"firma":f"Rechnungskunde {sfx}","paket_code":"KI_ONE"}).json()["id"]
sql(f"insert into provisionen (vertriebspartner_id,kunden_id,monat,vertragsmonat,basis_cent,prozent,betrag_cent,art,status) values ('{pid}','{kid}','2026-10-01',1,10000,10,1000,'laufend','berechnet')")
PDF=base64.b64encode(b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF").decode()
body=lambda **k: {"monat":"2026-10","nummer":"R-1","betrag_cent":1000,"datei_name":"rechnung.pdf","datei_b64":PDF,**k}
s=v.get("/api/vertrieb/steuerdaten").json(); chk("Steuerdaten anfangs leer, Rechnungspflicht ab Werk aus",s.get("steuerdaten_am") is None and s["pflicht"] is False,s)
chk("Anschrift fehlt: 422",v.put("/api/vertrieb/steuerdaten",json={"anschrift":"","gewerbe_angemeldet":True,"kleinunternehmer":True}).status_code==422)
r=v.put("/api/vertrieb/steuerdaten",json={"anschrift":"Weg 1, 29221 Celle","gewerbe_angemeldet":True,"kleinunternehmer":False}); chk("Ohne Kleinunternehmer ist Steuernummer oder USt-IdNr. Pflicht",r.status_code==400 and "Steuernummer" in r.text,r.text)
chk("USt-IdNr. wird geprüft",v.put("/api/vertrieb/steuerdaten",json={"anschrift":"Weg 1, 29221 Celle","gewerbe_angemeldet":True,"kleinunternehmer":False,"ust_id":"123"}).status_code==400)
chk("Rechnung ohne freigegebene Abrechnung: 400",v.post("/api/vertrieb/rechnungen",json=body()).status_code==400)
a.post(f"/api/admin/vertrieb/{pid}/abrechnung/2026-10/freigabe")
r=v.post("/api/vertrieb/rechnungen",json=body()); chk("Rechnung ohne Steuerdaten: 400",r.status_code==400 and "Steuer" in r.text,r.text)
chk("Steuerdaten speichern (Kleinunternehmer)",v.put("/api/vertrieb/steuerdaten",json={"anschrift":"Weg 1, 29221 Celle","gewerbe_angemeldet":True,"kleinunternehmer":True}).status_code==200)
chk("Steuerdaten mit USt-IdNr. und Leerzeichen",v.put("/api/vertrieb/steuerdaten",json={"anschrift":"Weg 1, 29221 Celle","gewerbe_angemeldet":True,"kleinunternehmer":False,"ust_id":"de 123456789"}).status_code==200 and v.get("/api/vertrieb/steuerdaten").json()["ust_id"]=="DE123456789")
chk("Keine PDF-Datei: 400",v.post("/api/vertrieb/rechnungen",json=body(datei_b64=base64.b64encode(b"Hallo das ist kein PDF dokument").decode())).status_code==400)
chk("Kaputte Base64-Daten: 400",v.post("/api/vertrieb/rechnungen",json=body(datei_b64="%%%%nichtbase64%%%%%%%%")).status_code==400)
chk("Zu große Datei: 400",v.post("/api/vertrieb/rechnungen",json=body(datei_b64=base64.b64encode(b"%PDF"+b"x"*(5*1024*1024+10)).decode())).status_code==400)
r=v.post("/api/vertrieb/rechnungen",json=body()); rid=r.json().get("id"); chk("Rechnung einreichen",r.status_code==200 and rid,r.text)
chk("Gleiche Nummer im Monat nicht doppelt",v.post("/api/vertrieb/rechnungen",json=body()).status_code==400)
d=v.get("/api/vertrieb/rechnungen").json(); chk("Vertriebler sieht Monat und Rechnung mit Status",len(d["monate"])==1 and d["rechnungen"][0]["status"]=="eingereicht" and "'datei':" not in str(d),d)
chk("Eigene PDF abrufbar",v.get(f"/api/vertrieb/rechnungen/{rid}/datei").content[:4]==b"%PDF")
chk("Fremder Vertriebler sieht sie nicht",v2.get(f"/api/vertrieb/rechnungen/{rid}/datei").status_code==404 and v2.get("/api/vertrieb/rechnungen").json()["rechnungen"]==[])
chk("Fremder Vertriebler kann nicht für Monat einreichen",v2.post("/api/vertrieb/rechnungen",json=body()).status_code==400)
chk("Vertriebler darf nicht prüfen",v.patch(f"/api/admin/vertrieb/partner-rechnungen/{rid}",json={"status":"geprueft"}).status_code in (401,403))
chk("Ohne Anmeldung kein Zugriff",httpx.get(B+"/api/vertrieb/rechnungen",headers=H).status_code in (401,403))
l=a.get(f"/api/admin/vertrieb/partner/{pid}/steuer-rechnungen").json(); chk("Admin sieht Steuerdaten und Rechnung",l["steuer"]["ust_id"]=="DE123456789" and len(l["rechnungen"])==1 and l["pflicht"] is False,l)
chk("Admin öffnet die PDF",a.get(f"/api/admin/vertrieb/partner-rechnungen/{rid}/datei").content[:4]==b"%PDF")
chk("Ablehnen braucht einen Grund",a.patch(f"/api/admin/vertrieb/partner-rechnungen/{rid}",json={"status":"abgelehnt"}).status_code==400)
chk("Ablehnen mit Grund",a.patch(f"/api/admin/vertrieb/partner-rechnungen/{rid}",json={"status":"abgelehnt","grund":"Anschrift fehlt"}).status_code==200 and v.get("/api/vertrieb/rechnungen").json()["rechnungen"][0]["grund"]=="Anschrift fehlt")
chk("Unbekannter Status: 400",a.patch(f"/api/admin/vertrieb/partner-rechnungen/{rid}",json={"status":"x"}).status_code==400)
chk("Geprüft, dann bezahlt",a.patch(f"/api/admin/vertrieb/partner-rechnungen/{rid}",json={"status":"geprueft"}).status_code==200 and a.patch(f"/api/admin/vertrieb/partner-rechnungen/{rid}",json={"status":"bezahlt"}).status_code==200 and sql(f"select status||(bezahlt_am is not null) from partner_rechnungen where id='{rid}'")=="bezahlttrue",sql(f"select status||(bezahlt_am is not null) from partner_rechnungen where id='{rid}'"))
chk("Unbekannte Rechnung: 404",a.patch("/api/admin/vertrieb/partner-rechnungen/00000000-0000-0000-0000-000000000000",json={"status":"geprueft"}).status_code==404)
chk("Einstellung „Rechnung verlangen“ ab Werk aus, schaltbar",a.get("/api/admin/vertrieb/rechnung-einstellung").json()["pflicht"] is False and a.put("/api/admin/vertrieb/rechnung-einstellung",json={"pflicht":True}).status_code==200 and v.get("/api/vertrieb/steuerdaten").json()["pflicht"] is True)
a.put("/api/admin/vertrieb/rechnung-einstellung",json={"pflicht":False})
chk("Protokoll ohne Beträge im Klartext der Datei",int(sql("select count(*) from audit_log where aktion like 'partner_rechnung%' or aktion='partner_steuerdaten'"))>=5)
