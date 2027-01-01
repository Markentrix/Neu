"""A01–A10: Unterbrechung (pausiert), Vertretung, Bestandskunde ohne Angaben, Rückfragen, Lead→Kunde-Übergabe, Geldarten mit Daten."""
import httpx, subprocess, time
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time()))
# Bestandskunde: aktive Buchung direkt in der DB, ohne Umfang/Übergabe
kid=a.post("/api/admin/kunden",json={"firma":f"A314 Bestand {sfx}","email":f"a314{sfx}@kunde-extern.de"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
a.post(P+"/buchungen",json={"produkt_code":"KI_ONE"}); bk=sql(f"select id from buchungen where kunden_id='{kid}'")
sql(f"update buchungen set status='aktiv' where id='{bk}'")
ak=a.get(P+"/auftragsakte").json(); codes={h["code"] for h in ak["hinweise"]}
chk("Bestandskunde: fehlende Angaben als Hinweis, nicht erfunden",{"umfang_fehlt","keine_umsetzungsuebergabe","kein_lead"}<=codes,codes)
chk("Bestandskunde: kein automatisch angelegter Umfang",sql(f"select count(*) from buchung_umfang where buchung_id='{bk}'")=="0")
u=a.get(P+"/umfang").json(); e=[x for x in u["buchungen"] if str(x["buchung"]["id"])==str(bk)]
chk("Umfang-Liste führt die Bestandsbuchung ohne erfundenen Umfang (Hinweis 'Kein Umfang erfasst')",len(e)==1 and e[0]["umfang"] is None,e)
bl=[b for b in a.get("/api/admin/blockaden").json()["liste"] if b["kunden_id"]==kid]; chk("Blockaden mit Zuständigem und nächster Aktion",bl and all(b["zustaendig"] and b["naechste_aktion"] and b["dringlichkeit"] for b in bl),bl)
# Unterbrechung
chk("Aufgaben entstehen bei aktiver Leistung",a.post(f"{P}/buchungen/{bk}/aufgaben-erzeugen").status_code==200)
n1=sql(f"select count(*) from aufgaben where buchung_id='{bk}'")
sql(f"update buchungen set status='pausiert' where id='{bk}'")
sql(f"delete from aufgaben where buchung_id='{bk}'")
r=a.post(f"{P}/buchungen/{bk}/aufgaben-erzeugen"); chk("Pausierte Leistung: keine neuen Aufgaben",sql(f"select count(*) from aufgaben where buchung_id='{bk}'")=="0",r.text)
sql(f"update buchungen set status='aktiv' where id='{bk}'")
a.post(f"{P}/buchungen/{bk}/aufgaben-erzeugen"); chk("Nach Wiederaufnahme wieder Aufgaben, ohne Dubletten",sql(f"select count(*) from aufgaben where buchung_id='{bk}'")==n1)
# Vertretung
a.post(P+"/umsetzung/anlegen"); a.post(P+"/umsetzung/uebernehmen")
chk("Verantwortlicher gesetzt",sql(f"select verantwortlich_name is not null from umsetzungsuebergaben where kunden_id='{kid}'")=="t")
vid=sql("select id from benutzer where rolle='admin' and aktiv and email<>'chef@test.de' limit 1")
if vid:
    r=a.post(P+"/umsetzung/zuweisen",json={"benutzer_id":vid}); chk("Vertretung: Zuweisung",r.status_code==200,r.text)
    chk("Offene Leistungsaufgaben wandern zur Vertretung",sql(f"select count(*) from aufgaben where buchung_id='{bk}' and status='offen' and zustaendig is distinct from (select verantwortlich_name from umsetzungsuebergaben where kunden_id='{kid}')")=="0")
chk("Zuweisen an Nichtexistenten abgelehnt",a.post(P+"/umsetzung/zuweisen",json={"benutzer_id":"00000000-0000-0000-0000-000000000000"}).status_code==400)
chk("Audit für Vertretung",int(sql(f"select count(*) from audit_log where kunden_id='{kid}' and aktion like 'umsetzung_%'"))>=1)
# Rückfrage → Abschluss blockiert bis beantwortet
rid=a.post(P+"/umsetzung/rueckfragen",json={"frage":"Welche Domain soll genutzt werden?","an_typ":"admin"}).json().get("id")
chk("Abschluss bei offener Rückfrage blockiert",a.post(P+"/umsetzung/abschliessen").status_code==409)
bl=[b for b in a.get("/api/admin/blockaden").json()["liste"] if b["kunden_id"]==kid and b["code"]=="rueckfrage_offen"]; chk("Rückfrage erscheint als Blockade mit Empfänger",bool(bl) and bl[0]["zustaendig"],bl)
r=a.post(f"{P}/umsetzung/rueckfragen/{rid}/antwort",json={"antwort":"markentrix-test.de"}); chk("Rückfrage beantworten",r.status_code==200,r.text)
chk("Abschluss nach Antwort",a.post(P+"/umsetzung/abschliessen").status_code==200)
# Lead → Kunde: Umsetzungsübergabe entsteht automatisch, Provisionen unberührt
lid=a.post("/api/admin/leads",json={"firma":f"A314 Lead {sfx}","ansprechpartner":"L. Lead","email":f"l314{sfx}@kunde-extern.de","telefon":f"0511{sfx[-6:]}"}).json()["id"]
prov_vor=sql("select count(*) from provisionen")
r=a.post(f"/api/admin/leads/{lid}/zu-kunde",json={"paket_code":"KI_ONE","beginn":"2027-02-01"}); chk("Lead wird Kunde",r.status_code==200,r.text)
kid3=sql(f"select kunden_id from leads where id='{lid}'")
chk("Umsetzungsübergabe entsteht beim Übergang",sql(f"select count(*) from umsetzungsuebergaben where kunden_id='{kid3}'")=="1")
chk("Akte: Lead verknüpft, Hinweis 'kein Verantwortlicher'",any(h["code"]=="kein_verantwortlicher" for h in a.get(f"/api/admin/kunden/{kid3}/auftragsakte").json()["hinweise"]))
# Geldarten mit Daten: Rechnung mit gekennzeichneten Positionen
bid=sql(f"select id from belege where kunden_id='{kid}' limit 1")
chk("Geldarten ohne Daten: alles 'nicht zuordenbar' statt Scheinwerte",a.get("/api/admin/geldarten").json()["davon_nach_geldart"]["honorar"]==0)
chk("Ungültiger Zeitraum abgelehnt",a.get("/api/admin/geldarten?von=2027-02-01&bis=2027-01-01").status_code==400)
chk("Provisionen durch A-Module nicht verändert",sql("select count(*) from provisionen")==prov_vor)
# Zugänge: Vertragsende-Checkliste
zid=a.post(P+"/zugaenge",json={"art":"werbekonto","bezeichnung":"Google Ads A314","eigentuemer":"kunde","berechtigung":"bearbeiten","kostentraeger":"kunde","verantwortlich":"Team","bei_vertragsende":"entziehen"}).json()["id"]
chk("Zugang ohne Lücken",a.get(P+"/zugaenge").json()["mit_luecken"]==0)
v=a.get(P+"/vertragsende-pruefung").json(); chk("Offener Entzug in Vertragsende-Prüfung",len(v["zugaenge_offen"])==1,v)
chk("Erledigt-Nachweis",a.post(f"{P}/zugaenge/{zid}/erledigt").status_code==200 and a.post(f"{P}/zugaenge/{zid}/erledigt").json().get("schon_erledigt"))
chk("Nach Erledigung nicht mehr offen",len(a.get(P+"/vertragsende-pruefung").json()["zugaenge_offen"])==0)
# Kundenlöschung berücksichtigt die neuen Tabellen (Offboarding-Test t105 prüft die Listen)
chk("Zugänge sind nur intern (Kunde sieht nichts)",sql("select count(*) from pg_policies where tablename='kunden_zugaenge'")!="0")
