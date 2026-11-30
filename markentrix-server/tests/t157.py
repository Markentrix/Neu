import subprocess
"""Zeiterfassung und Rentabilität je Kunde."""
import httpx, time, base64, subprocess
from datetime import date, timedelta
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","bank":"Testbank","kleinunternehmer":False,"mwst_satz":19})
sfx=str(int(time.time()))
k=a.post("/api/admin/kunden",json={"firma":f"Zeitfirma {sfx}","ansprechpartner":"Zita Zeit","email":f"zf{sfx}@k.de","telefon":"0511 123456","strasse":"Weg 1","plz":"29221","ort":"Celle","branche":"Kfz","paket_code":"KI_ONE"}).json(); kid=k["id"]
heute=date.today().isoformat()
r=a.post(f"/api/admin/kunden/{kid}/zeit",json={"datum":heute,"minuten":90,"taetigkeit":"Briefing","art":"beratung"}); chk("Zeit erfasst",r.status_code==200,r.text); zid=r.json()["id"]
a.post(f"/api/admin/kunden/{kid}/zeit",json={"datum":heute,"minuten":30,"taetigkeit":"Support","art":"support"})
chk("Zukunft abgelehnt",a.post(f"/api/admin/kunden/{kid}/zeit",json={"datum":(date.today()+timedelta(days=2)).isoformat(),"minuten":10}).status_code==422)
chk("0 Minuten abgelehnt",a.post(f"/api/admin/kunden/{kid}/zeit",json={"datum":heute,"minuten":0}).status_code==422)
chk("Unbekannte Art abgelehnt",a.post(f"/api/admin/kunden/{kid}/zeit",json={"datum":heute,"minuten":10,"art":"yoga"}).status_code==422)
chk("Unbekannter Kunde: 404",a.post("/api/admin/kunden/00000000-0000-0000-0000-000000000000/zeit",json={"datum":heute,"minuten":10}).status_code==404)
z=a.get(f"/api/admin/kunden/{kid}/zeit").json(); chk("Liste und Summe: 120 Minuten",z["gesamt_minuten"]==120 and len(z["eintraege"])==2 and z["arten"][0]["art"]=="beratung",z)
# Einnahmen 1000 netto, Ausgabe 100 netto, KI-Kosten
a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"rechnung","betreff":"Z","positionen":[{"text":"L","menge":1,"einheit":"","preis_cent":100000}]})
rid=a.get(f"/api/admin/kunden/{kid}/belege").json()[0]["id"]; a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","steuernummer":"12/345/67890","zahlungsziel_tage":14,"mwst_satz":19,"kleinunternehmer":False}); subprocess.run(["su","postgres","-c","psql -q -h /var/tmp/pgtest -p 54329 markentrix -c \"update kunden set strasse=coalesce(nullif(strasse,''),'Teststr. 1'), plz=coalesce(nullif(plz,''),'29221'), ort=coalesce(nullif(ort,''),'Celle')\""],capture_output=True); a.post(f"/api/admin/belege/{rid}/ausstellen")
pdf=base64.b64encode(b"%PDF-1.4\n"+b"0"*300).decode()
a.post("/api/admin/ausgaben",json={"datum":heute,"lieferant":f"Werbung {sfx}","kategorie":"werbung","brutto_cent":11900,"ust_satz":19,"kunden_id":kid,"belegnummer":sfx})
sql(f"insert into kosten_log (kunden_id, dienst, einheit, menge, kosten_cent) values ('{kid}','anthropic','tokens',1000,500)")
r=a.get(f"/api/admin/kunden/{kid}/rentabilitaet").json(); k0=r["kunde"]
chk("Einnahmen 1000, Ausgaben 100, KI 5 €",k0["einnahmen_cent"]==100000 and k0["ausgaben_cent"]==10000 and k0["ki_cent"]==500 and k0["minuten"]==120,k0)
chk("Deckungsbeitrag 885 €",k0["deckung_cent"]==89500,k0["deckung_cent"])
chk("Ertrag pro Stunde (895 € / 2 Std.)",k0["ertrag_pro_stunde_cent"]==44750,k0["ertrag_pro_stunde_cent"])
chk("Ohne Stundensatz kein Ergebnis nach Zeitkosten",k0["ergebnis_cent"] is None and r["stundensatz_eur"]==0)
chk("Stundensatz setzen (100 €)",a.put("/api/admin/stundensatz",json={"stundensatz_eur":100}).status_code==200 and a.get("/api/admin/stundensatz").json()["stundensatz_eur"]==100)
k0=a.get(f"/api/admin/kunden/{kid}/rentabilitaet").json()["kunde"]; chk("Ergebnis = 895 € - 200 € = 695 €, grün",k0["zeit_kosten_cent"]==20000 and k0["ergebnis_cent"]==69500 and k0["ampel"]=="gruen",k0)
chk("Negativer Stundensatz abgelehnt",a.put("/api/admin/stundensatz",json={"stundensatz_eur":-5}).status_code==422)
a.put("/api/admin/stundensatz",json={"stundensatz_eur":1000})
k0=a.get(f"/api/admin/kunden/{kid}/rentabilitaet").json()["kunde"]; chk("Hoher Stundensatz: Ergebnis negativ, rot",k0["ergebnis_cent"]<0 and k0["ampel"]=="rot",k0)
al=a.get("/api/admin/rentabilitaet").json(); chk("Gesamtliste enthält den Kunden, schlechteste zuerst",any(x["id"]==kid for x in al["kunden"]) and [x["ergebnis_cent"] if x["ergebnis_cent"] is not None else x["deckung_cent"] for x in al["kunden"]]==sorted(x["ergebnis_cent"] if x["ergebnis_cent"] is not None else x["deckung_cent"] for x in al["kunden"]))
a.put("/api/admin/stundensatz",json={"stundensatz_eur":0})
zl=a.get(f"/api/admin/kunden/{kid}/zeitleiste").json(); chk("Zeit steht in der Zeitleiste",any(e["art"]=="zeit" for e in zl["eintraege"]),[e["art"] for e in zl["eintraege"]])
chk("Löschen",a.delete(f"/api/admin/zeit/{zid}").status_code==200 and a.delete(f"/api/admin/zeit/{zid}").status_code==404 and a.get(f"/api/admin/kunden/{kid}/zeit").json()["gesamt_minuten"]==30)
c=httpx.Client(base_url=B,headers=H)
chk("Ohne Anmeldung gesperrt",c.get(f"/api/admin/kunden/{kid}/zeit").status_code in (401,403) and c.get("/api/admin/rentabilitaet").status_code in (401,403))
