"""A01–A10 Hauptablauf: Websiteauftrag und Anzeigenbetreuung als Kombikunde, Umfang, Änderung, Aufgabenvorlagen, Übergabe, Vertragsende nur für eine Leistung."""
import httpx, subprocess, time
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time()))
kid=a.post("/api/admin/kunden",json={"firma":f"A312 Kombi {sfx}","email":f"a312{sfx}@kunde-extern.de"}).json()["id"]
P=f"/api/admin/kunden/{kid}"
r=a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"}); chk("Buchung Website",r.status_code==200,r.text); 
r2=a.post(P+"/buchungen",json={"produkt_code":"KI_ONE"}); chk("Buchung KI",r2.status_code==200,r2.text)
bs=sql(f"select id||'|'||produkt_code from buchungen where kunden_id='{kid}' order by produkt_code").split("\n"); bw=[x.split("|")[0] for x in bs if "WEB_" in x][0]; bk=[x.split("|")[0] for x in bs if "KI_" in x][0]
# Bestand ohne Umfang
u=a.get(P+"/umfang"); chk("Umfang-Liste",u.status_code==200,u.text)
ak=a.get(P+"/auftragsakte").json()
chk("Akte zeigt fehlenden Umfang als Hinweis",any(h["code"]=="umfang_fehlt" for h in ak["hinweise"]),ak["hinweise"])
chk("Akte nennt maßgebliche Quellen",len(ak["massgebliche_quellen"])>5)
# Umfang übernehmen, bearbeiten, bestätigen, sperren
r=a.post(f"{P}/buchungen/{bw}/umfang/uebernehmen"); chk("Umfang übernehmen",r.status_code==200 and r.json()["umfang"]["pruefbeduerftig"],r.text)
r=a.post(f"{P}/buchungen/{bw}/umfang/uebernehmen"); chk("Wiederholung idempotent",r.status_code==200,r.text)
r=a.put(f"{P}/buchungen/{bw}/umfang",json={"umfang":"Onepager mit Kontaktformular","grenzen":"Keine Texte, keine Shop-Funktion","zuarbeit":"Logo und Bilder vom Kunden","zusagen":"Live in 4 Wochen"}); chk("Entwurf speichern",r.status_code==200,r.text)
r=a.post(f"{P}/buchungen/{bw}/umfang/bestaetigen"); chk("Umfang bestätigen",r.status_code==200 and r.json()["umfang"]["version"]==1,r.text)
r=a.put(f"{P}/buchungen/{bw}/umfang",json={"umfang":"Heimlich mehr"}); chk("Bestätigter Umfang nicht direkt änderbar",r.status_code in (400,409),r.text)
chk("DB-Sperre greift auch bei direktem UPDATE",subprocess.run(["su","postgres","-c",f"psql -q -h /var/tmp/pgtest -p 54329 markentrix -c \"update buchung_umfang set umfang='x' where buchung_id='{bw}'\""],capture_output=True,text=True).stderr.find("bestätigte Leistungsumfang")>=0)
# Änderung: Auswirkung, Bestätigung mit Nachweis, Anwendung genau einmal, Preise unverändert
preis_vor=sql(f"select monatlich_cent||'/'||projekt_cent from buchungen where id='{bw}'")
r=a.post(f"{P}/buchungen/{bw}/aenderungen",json={"art":"zusatz","beschreibung":"Zusätzliche Unterseite Team","neue_werte":{"umfang":"Onepager mit Kontaktformular und Teamseite"},"preis_einmalig_cent":15000,"aufgaben_wirkung":"Eine Aufgabe Teamseite","termin_wirkung":"+3 Tage"}); chk("Änderung anlegen mit Auswirkung",r.status_code==200 and "auswirkung" in r.json(),r.text)
aid=r.json()["aenderung"]["id"]
r=a.post(f"{P}/aenderungen/{aid}/anwenden"); chk("Ohne Bestätigung nicht anwendbar",r.status_code in (400,409),r.text)
r=a.post(f"{P}/aenderungen/{aid}/bestaetigen",json={"nachweis":"kurz"}); chk("Nachweis zu kurz abgelehnt",r.status_code in (400,422),r.text)
r=a.post(f"{P}/aenderungen/{aid}/bestaetigen",json={"nachweis":"Mail von Herrn Test vom 01.01.2027, schriftlich zugestimmt"}); chk("Bestätigung mit Nachweis",r.status_code==200,r.text)
r=a.post(f"{P}/aenderungen/{aid}/anwenden"); chk("Anwenden",r.status_code==200,r.text)
r=a.post(f"{P}/aenderungen/{aid}/anwenden"); chk("Zweites Anwenden ohne Doppelwirkung",r.status_code in (200,409) and sql(f"select version from buchung_umfang where buchung_id='{bw}'")=="2",r.text)
chk("Stand-Historie beide Versionen",sql(f"select count(*) from buchung_umfang_staende where buchung_id='{bw}'")=="2")
chk("Preise unverändert",sql(f"select monatlich_cent||'/'||projekt_cent from buchungen where id='{bw}'")==preis_vor)
# Aufgabenvorlagen: nur einmal
r=a.post(f"{P}/buchungen/{bw}/aufgaben-erzeugen"); chk("Aufgaben erzeugen",r.status_code==200,r.text)
n1=sql(f"select count(*) from aufgaben where kunden_id='{kid}' and buchung_id='{bw}'")
a.post(f"{P}/buchungen/{bw}/aufgaben-erzeugen"); n2=sql(f"select count(*) from aufgaben where kunden_id='{kid}' and buchung_id='{bw}'")
chk("Aufgaben kommen nur einmal",n1==n2 and int(n1)>0,(n1,n2))
chk("Vorlagen ohne Prüfung sind gekennzeichnet",int(sql(f"select count(*) from aufgaben where buchung_id='{bw}' and vorlage_status='entwurf'"))>0)
# Übergabe
r=a.post(P+"/umsetzung/anlegen"); chk("Umsetzungsübergabe anlegen",r.status_code==200,r.text)
bl=a.get("/api/admin/blockaden").json()
chk("Blockade: kein Verantwortlicher",any(b["kunden_id"]==kid and b["code"]=="kein_verantwortlicher" for b in bl["liste"]),bl["liste"][:3])
r=a.post(P+"/umsetzung/uebernehmen"); chk("Übernahme",r.status_code in (200,409),r.text)
bl=a.get("/api/admin/blockaden").json()
chk("Blockade verschwindet nach Übernahme",not any(b["kunden_id"]==kid and b["code"]=="kein_verantwortlicher" for b in bl["liste"]),[b for b in bl["liste"] if b["kunden_id"]==kid])
r=a.post(P+"/umsetzung/rueckfragen",json={"frage":"Ist das Logo vektorisiert vorhanden?","an_typ":"admin"}); chk("Rückfrage stellen",r.status_code==200,r.text)
# Qualität
r=a.post(P+"/qualitaet",json={"art":"website","titel":"Website Start","buchung_id":bw}); qid=r.json().get("id"); chk("Prüfung anlegen",r.status_code==200 and qid,r.text)
r2=a.post(P+"/qualitaet",json={"art":"website","titel":"Website Start","buchung_id":bw}); chk("Keine zweite offene Prüfung",r2.json().get("vorhanden") is True,r2.text)
r=a.post(f"{P}/qualitaet/{qid}/abschliessen"); chk("Abschluss ohne Punkte abgelehnt",r.status_code==409,r.text)
for k in ("mobil","formulare","links","umfang"): a.put(f"{P}/qualitaet/{qid}/punkt",json={"schluessel":k,"status":"ok"})
r=a.put(f"{P}/qualitaet/{qid}/punkt",json={"schluessel":"freigabe","status":"ok"}); chk("Automatischer Punkt nicht manuell setzbar",r.status_code==400,r.text)
r=a.post(f"{P}/qualitaet/{qid}/abschliessen"); chk("Abschluss weiterhin blockiert (keine Kundenfreigabe)",r.status_code==409 and "freigegeben" in r.text,r.text)
r=a.post(f"{P}/qualitaet/{qid}/ausnahme",json={"grund":"kurz"}); chk("Ausnahme braucht Begründung",r.status_code in (400,422))
r=a.post(f"{P}/qualitaet/{qid}/ausnahme",json={"grund":"Kunde hat mündlich freigegeben, Nachweis folgt"}); chk("Ausnahme mit Begründung",r.status_code==200 and r.json()["offene_punkte"],r.text)
# Zugänge
r=a.post(P+"/zugaenge",json={"art":"domain","bezeichnung":"beispiel-a312.de","ablage_verweis":"Passwort: geheim123"}); chk("Passwort im Verweis abgelehnt",r.status_code==400,r.text)
r=a.post(P+"/zugaenge",json={"art":"domain","bezeichnung":"beispiel-a312.de","ablage_verweis":"Tresor: Domain Beispiel"}); chk("Zugang ohne Secret",r.status_code==200,r.text)
z=a.get(P+"/zugaenge").json(); chk("Lücken sichtbar statt geraten",z["mit_luecken"]==1 and "Eigentümer nicht geklärt" in z["zugaenge"][0]["luecken"],z)
# Vertragsende nur eine Leistung
v=a.get(P+"/vertragsende-pruefung").json(); chk("Vertragsende-Prüfung",len(v["laufende_leistungen"])==2 and v["schritte"],v)
r=a.post(f"{P}/buchungen/{bk}/beenden",json={"grund":"Kunde kündigt KI"}); chk("Ohne Bestätigung nur Vorschau",r.status_code==200 and sql(f"select status from buchungen where id='{bk}'")!="beendet",r.text)
r=a.post(f"{P}/buchungen/{bk}/beenden",json={"grund":"Kunde kündigt KI","bestaetigt":True}); chk("Beenden bestätigt",r.status_code==200,r.text)
chk("Nur die KI-Leistung beendet",sql(f"select status from buchungen where id='{bw}'") not in ("beendet","gekuendigt") and sql(f"select status from buchungen where id='{bk}'") in ("beendet","gekuendigt"))
chk("Website-Aufgaben bleiben offen",int(sql(f"select count(*) from aufgaben where buchung_id='{bw}' and status='offen'"))>0)
chk("Nichts gelöscht: Umfang und Änderungen bleiben",sql(f"select count(*) from buchung_aenderungen where kunden_id='{kid}'")!="0")
r=a.post(f"{P}/buchungen/{bk}/beenden",json={"grund":"Kunde kündigt KI","bestaetigt":True}); chk("Wiederholung beenden harmlos",r.status_code in (200,409),r.text)
# Geldarten
g=a.get("/api/admin/geldarten").json(); chk("Geldarten getrennt, Liquidität nicht geraten",{"rechnungsbetrag_netto","zahlungseingang","offene_forderung_brutto","kosten","provisionen"}<=set(g) and "nicht berechnet" in g["liquiditaet"],g)
chk("Ohne Anmeldung gesperrt",httpx.get(B+"/api/admin/auftragsakte",headers=H).status_code in (401,403,404))
