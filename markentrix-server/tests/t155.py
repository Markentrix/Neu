"""Ausgaben und Eingangsbelege: Auslesen, Erfassen, Beleg-Datei, Ergebnis, DATEV."""
import httpx, time, base64
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/ki",json={"api_key":"sk-test","modell":"claude-sonnet-5-5","tageslimit":50,"preis_ein_eur":3,"preis_aus_eur":15})
sfx=str(int(time.time())); jahr=time.localtime().tm_year
png=base64.b64encode(b"\x89PNG"+b"0"*300).decode(); pdf=base64.b64encode(b"%PDF-1.4\n"+b"0"*300).decode()
r=a.post("/api/admin/ausgaben/lesen",json={"typ":"image/png","daten":png}); chk("Beleg lesen liefert Vorschläge",r.status_code==200 and r.json()["felder"]["lieferant"]=="Hetzner Online GmbH" and r.json()["felder"]["kategorie"]=="hosting",r.text[:300])
chk("Lesen speichert nichts",a.get("/api/admin/ausgaben",params={"jahr":2026}).json()["summe"]["anzahl"]==a.get("/api/admin/ausgaben",params={"jahr":2026}).json()["summe"]["anzahl"] and int(__import__("subprocess").run(["su","postgres","-c","psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"select count(*) from ausgaben where lieferant like 'Hetzner Online%'\""],capture_output=True,text=True).stdout.strip() or 0)==0)
chk("PDF wird akzeptiert",a.post("/api/admin/ausgaben/lesen",json={"typ":"application/pdf","daten":pdf}).status_code==200)
chk("Falsche Dateiart (Bytes passen nicht): 400",a.post("/api/admin/ausgaben/lesen",json={"typ":"application/pdf","daten":png}).status_code==400)
chk("Ungültiger Typ: 422",a.post("/api/admin/ausgaben/lesen",json={"typ":"text/html","daten":png}).status_code==422)
body={"datum":f"{jahr}-11-03","lieferant":f"Hetzner {sfx}","bezeichnung":"Server November","kategorie":"hosting","belegnummer":f"R{sfx}","brutto_cent":11900,"ust_satz":19,"bezahlt_am":f"{jahr}-11-05","datei":{"typ":"application/pdf","daten":pdf}}
r=a.post("/api/admin/ausgaben",json=body); chk("Ausgabe erfasst",r.status_code==200,r.text); aid=r.json()["id"]
l=a.get("/api/admin/ausgaben",params={"jahr":jahr}).json(); x=[z for z in l["ausgaben"] if z["id"]==aid][0]
chk("Netto und Steuer berechnet (119 -> 100 + 19)",x["netto_cent"]==10000 and x["ust_cent"]==1900 and x["brutto_cent"]==11900 and x["hat_datei"],x)
chk("Doppelte Rechnung: 409",a.post("/api/admin/ausgaben",json=body).status_code==409)
d=a.get(f"/api/admin/ausgaben/{aid}/datei"); chk("Beleg-Datei abrufbar",d.status_code==200 and d.headers["content-type"].startswith("application/pdf") and d.content.startswith(b"%PDF"))
chk("Ungültiger Steuersatz: 422",a.post("/api/admin/ausgaben",json={**body,"belegnummer":"x","ust_satz":16}).status_code==422)
chk("Unbekannte Kategorie: 422",a.post("/api/admin/ausgaben",json={**body,"belegnummer":"y","kategorie":"yacht"}).status_code==422)
chk("Unbekannter Kunde: 404",a.post("/api/admin/ausgaben",json={**body,"belegnummer":"z","kunden_id":"00000000-0000-0000-0000-000000000000"}).status_code==404)
r2=a.post("/api/admin/ausgaben",json={**body,"belegnummer":"","bezahlt_am":None,"brutto_cent":10700,"ust_satz":7,"kategorie":"material","datei":None}); chk("Ohne Datei, 7 %, offen",r2.status_code==200)
chk("Ohne Datei: 404 bei Abruf",a.get(f"/api/admin/ausgaben/{r2.json()['id']}/datei").status_code==404)
e=a.get("/api/admin/ausgaben-ergebnis",params={"jahr":jahr}).json(); m=[x for x in e["monate"] if x["monat"]==11][0]
chk("Ergebnis: Ausgaben im November",m["ausgaben_cent"]>=20000 and e["summe"]["ausgaben_cent"]>=20000 and any(k["kategorie"]=="hosting" for k in e["kategorien"]),e["summe"])
chk("Ergebnis = Einnahmen minus Ausgaben",all(x["ergebnis_cent"]==x["einnahmen_cent"]-x["ausgaben_cent"] for x in e["monate"]))
a.put("/api/admin/datev-einstellungen",json={"skr":"03","berater":"12345","mandant":"7"})
t=a.get("/api/admin/datev-export.csv",params={"jahr":jahr}).content.decode("cp1252").split("\r\n")
zl=[l for l in t if f"R{sfx}" in l]
chk("DATEV: Ausgabe 119,00 Aufwand 4980 an Bank 1200, BU 9",any(l.startswith('119,00;"S";"EUR";;;;4980;1200;9;0311;') for l in zl),zl)
zo=[l for l in t if l.startswith('107,00;"S";"EUR";;;;4980;1600;8;')]
chk("DATEV: offene Rechnung an Kreditor 1600, BU 8 bei 7 %",bool(zo),[l for l in t if "4980" in l])
chk("DATEV ohne Ausgaben",f"R{sfx}" not in a.get("/api/admin/datev-export.csv",params={"jahr":jahr,"ausgaben":"false"}).content.decode("cp1252"))
chk("Löschen",a.delete(f"/api/admin/ausgaben/{aid}").status_code==200 and a.delete(f"/api/admin/ausgaben/{aid}").status_code==404)
chk("Datei mit gelöscht",a.get(f"/api/admin/ausgaben/{aid}/datei").status_code==404)
c=httpx.Client(base_url=B,headers=H)
chk("Ohne Anmeldung gesperrt",c.get("/api/admin/ausgaben").status_code in (401,403) and c.post("/api/admin/ausgaben/lesen",json={"typ":"image/png","daten":png}).status_code in (401,403))
