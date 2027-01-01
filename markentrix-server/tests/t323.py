"""B15: Export und Löschung der Auftragsdaten: Kunde erhält Vereinbartes, Internes bleibt intern; Manifest; Löschung erst nach erledigter Zugangsübergabe; Wiederaufnahme."""
import httpx, time, re, email, subprocess, base64
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
def mail_an(adr, enthaelt=""):
    time.sleep(1.2)
    return [m for m in mails() if adr in str(m["To"]) and enthaelt in str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))) + text(m)]
def token(adr):
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m))
            if g: return g.group(1)
def linktoken(adr):
    time.sleep(1.5)
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"freigabe\?t=([A-Za-z0-9_-]+)",text(m) or "")
            if g: return g.group(1)
import concurrent.futures as cf, json, io, zipfile
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+323)
def neuer_kunde(name):
    a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True})
    kid=sql(f"select id from kunden where email='{name.lower()}{sfx}@k.de'")
    time.sleep(1.2); httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return kid,c,f"{name.lower()}{sfx}@k.de"

def zipj(raw):
    z=zipfile.ZipFile(io.BytesIO(raw)); return z,{n:z.read(n) for n in z.namelist() if n.startswith("daten/")}
kid,c,kmail=neuer_kunde("Exp"); P=f"/api/admin/kunden/{kid}"
a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"}); bw=sql(f"select id from buchungen where kunden_id='{kid}'")
a.post(f"{P}/buchungen/{bw}/umfang/uebernehmen"); a.put(f"{P}/buchungen/{bw}/umfang",json={"umfang":"Onepager mit Kontaktformular","grenzen":"Keine Shop-Funktion","zuarbeit":"Logo","zusagen":"4 Wochen"}); a.post(f"{P}/buchungen/{bw}/umfang/bestaetigen")
r=a.post(f"{P}/buchungen/{bw}/aenderungen",json={"art":"zusatz","beschreibung":"Zusätzliche Unterseite Team","neue_werte":{"umfang":"Teamseite"},"preis_einmalig_cent":15000}); aid=r.json()["aenderung"]["id"]
a.post(f"{P}/aenderungen/{aid}/bestaetigen",json={"nachweis":"Mail von Tina Test vom 02.01.2027"}); a.post(f"{P}/aenderungen/{aid}/anwenden")
r2=a.post(f"{P}/buchungen/{bw}/aenderungen",json={"art":"zusatz","beschreibung":"Nur Entwurf, nie bestätigt","neue_werte":{"zusagen":"X"}}); eid=r2.json()["aenderung"]["id"]
sql(f"update buchung_aenderungen set aufgaben_wirkung='INTERN-GEHEIM-Aufgabe' where id='{aid}'")
sql(f"insert into umsetzung_rueckfragen (kunden_id,frage,an_typ,gestellt_von) values ('{kid}','INTERN-GEHEIM Rückfrage','closer','x')")
sql(f"insert into qualitaetspruefungen (kunden_id,art,titel,punkte,status,erstellt_von) values ('{kid}','website','Prüfung Website','[]','offen','x')")
zg=a.post(P+"/zugaenge",json={"art":"domain","bezeichnung":"beispiel-firma.de","eigentuemer":"markentrix","berechtigung":"inhaber","kostentraeger":"markentrix","bei_vertragsende":"uebergeben","notiz":"INTERN-GEHEIM Notiz","ablage_verweis":"Tresor A"}).json()["id"]
# Kundenexport
r=c.get("/api/kunde/datenexport.zip"); chk("Kundenexport liefert ZIP",r.status_code==200 and r.content[:2]==b"PK",r.status_code)
z,d=zipj(r.content); alle=b" ".join(d.values()).decode("utf8","replace")
chk("Kunde: Umfang und bestätigte Änderung enthalten","Onepager mit Kontaktformular" in alle and "Zusätzliche Unterseite Team" in alle and "Mail von Tina Test" in alle)
chk("Kunde: unbestätigter Entwurf nicht enthalten","Nur Entwurf, nie bestätigt" not in alle)
chk("Kunde: interne Notizen, Rückfragen, Prüfungen, Umsetzungsnotizen nicht enthalten","INTERN-GEHEIM" not in alle and "daten/qualitaetspruefungen.json" not in d and "daten/umsetzung_rueckfragen.json" not in d and "Tresor A" not in alle,[n for n in d if "INTERN" in d[n].decode("utf8","replace")])
chk("Kunde: Zugangsdokumentation ohne Notiz/Ablage, mit Übergabestand","beispiel-firma.de" in d["daten/zugangsdokumentation.json"].decode() and "uebergabe_status" in d["daten/zugangsdokumentation.json"].decode())
man=json.loads(d["daten/AUFTRAGSDATEN_MANIFEST.json"]); chk("Manifest nennt je Bereich Export/Sichtbarkeit/Löschung",man["fuer_kunden_export"] is True and any(e["datei"].endswith("qualitaetspruefungen.json") and e["im_export"] is False and "aufbewahrt" in e["nach_vertragsende"] for e in man["eintraege"]) and any(e["datei"].endswith("leistungsumfang.json") and e["im_export"] for e in man["eintraege"]),man)
# Interner Export enthält alles
r=a.get(P+"/export.zip"); z2,d2=zipj(r.content); alle2=b" ".join(d2.values()).decode("utf8","replace")
chk("Interner Export enthält auch Internes","INTERN-GEHEIM" in alle2 and "Nur Entwurf, nie bestätigt" in alle2 and "daten/qualitaetspruefungen.json" in d2 and "daten/umsetzungsuebergaben.json" in d2)
# Löschung gesperrt wegen offener Zugangsübergabe
sql(f"update kunden set status='gekuendigt' where id='{kid}'"); kn=sql(f"select kundennummer from kunden where id='{kid}'")
r=a.post(f"{P}/loeschen",json={"bestaetigung":kn,"export_uebergeben":True}); chk("Löschung gesperrt bei offener Zugangsübergabe",r.status_code==400 and "beispiel-firma.de" in r.text,r.text)
chk("Dabei nichts gelöscht",sql(f"select count(*) from kunden_zugaenge where kunden_id='{kid}'")=="1" and sql(f"select count(*) from buchung_umfang where kunden_id='{kid}'")=="1")
# Übergabe erledigt -> Löschung möglich, Nachweise bleiben, Zugangsdoku weg
a.post(f"{P}/zugaenge/{zg}/erledigt",json={"art":"technisch_bestaetigt","nachweis":"Domain auf Kunden-Inhaberkonto umgezogen"})
r=a.post(f"{P}/loeschen",json={"bestaetigung":kn,"export_uebergeben":True}); chk("Nach erledigter Übergabe wird gelöscht",r.status_code==200,r.text)
chk("Zugangsdokumentation und interne Rückfragen gelöscht",sql(f"select count(*) from kunden_zugaenge where kunden_id='{kid}'")=="0" and sql(f"select count(*) from umsetzung_rueckfragen where kunden_id='{kid}'")=="0")
chk("Nachweise (Umfang, Änderungen, Prüfungen) bleiben erhalten",sql(f"select count(*) from buchung_umfang where kunden_id='{kid}'")=="1" and int(sql(f"select count(*) from buchung_aenderungen where kunden_id='{kid}'"))>=1 and sql(f"select count(*) from qualitaetspruefungen where kunden_id='{kid}'")=="1")
# Zugang mit 'behalten' blockiert nicht
kid2,c2,_=neuer_kunde("Exp2"); P2=f"/api/admin/kunden/{kid2}"
a.post(P2+"/zugaenge",json={"art":"werbekonto","bezeichnung":"Ads Konto bleibt","eigentuemer":"markentrix","bei_vertragsende":"behalten"})
sql(f"update kunden set status='gekuendigt' where id='{kid2}'"); kn2=sql(f"select kundennummer from kunden where id='{kid2}'")
r=a.post(f"{P2}/loeschen",json={"bestaetigung":kn2,"export_uebergeben":True}); chk("'behalten' blockiert die Löschung nicht",r.status_code==200,r.text)
# Wiederaufnahme: erneute Anfrage nach Löschung ist idempotent
r=a.post(f"{P2}/loeschen",json={"bestaetigung":kn2,"export_uebergeben":True}); chk("Wiederholung nach Abschluss: kein zweiter Löschlauf, klare Meldung",r.status_code==400 and "bereits" in r.text,r.text)
