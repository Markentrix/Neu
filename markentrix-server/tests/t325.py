"""Gesamtablauf (B-Korrektur): Lebenszyklus eines Kunden über alle Bereiche, Unterbrechung/Wiederaufnahme, Teilkündigung, Rechte über die direkte API (Kunde, Setter, Closer, eingeschränkter Admin, Volladmin)."""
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
import concurrent.futures as cf, json, io, zipfile, os, sys
sys.path.insert(0,"/home/claude/neu/markentrix-server/portal"); os.environ.setdefault("DATABASE_URL","")
from datetime import date, timedelta
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+325)
def neuer_kunde(name):
    a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True})
    kid=sql(f"select id from kunden where email='{name.lower()}{sfx}@k.de'")
    time.sleep(1.2); httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return kid,c,f"{name.lower()}{sfx}@k.de"

def partner(name,rolle):
    adr=f"{name}{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} Test","email":adr,"status":"aktiv"}).json()["id"]
    sql(f"update vertriebspartner set unterrolle='{rolle}', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
    t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"}); c=httpx.Client(base_url=B,headers=H,timeout=90)
    assert c.post("/api/login",json={"email":adr,"password":"CloserPasswort2026x"}).status_code==200
    return pid,c,adr

kid,c,kmail=neuer_kunde("Leben"); P=f"/api/admin/kunden/{kid}"
a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"}); a.post(P+"/buchungen",json={"produkt_code":"KI_ONE"})
bw=sql(f"select id from buchungen where kunden_id='{kid}' and produkt_code='WEB_LANDING'"); bk=sql(f"select id from buchungen where kunden_id='{kid}' and produkt_code='KI_ONE'")
sql(f"update buchungen set status='aktiv', monatlich_cent=4900 where id='{bk}'"); sql(f"update buchungen set status='in_einrichtung' where id='{bw}'"); sql(f"update kunden set status='aktiv' where id='{kid}'")
# 1 Neuer Websiteauftrag: Umfang -> Aufgaben -> Übergabe -> Verantwortlicher
a.post(f"{P}/buchungen/{bw}/umfang/uebernehmen"); a.put(f"{P}/buchungen/{bw}/umfang",json={"umfang":"Onepager","grenzen":"Kein Shop","zuarbeit":"Logo","zusagen":"4 Wochen"}); chk("Umfang bestätigt",a.post(f"{P}/buchungen/{bw}/umfang/bestaetigen").status_code==200)
chk("Aufgaben aus dem Umfang erzeugt",a.post(f"{P}/buchungen/{bw}/aufgaben-erzeugen").status_code==200 and int(sql(f"select count(*) from aufgaben where buchung_id='{bw}'"))>0)
a.post(P+"/umsetzung/anlegen"); r=a.post(P+"/umsetzung/uebernehmen"); chk("Volladmin übernimmt die Umsetzung",r.status_code==200 and r.json()["uebergabe"]["verantwortlich_id"],r.text)
ak=a.get(P+"/auftragsakte").json(); chk("Auftragsakte zeigt beide Leistungen und keine Blockade 'kein_verantwortlicher'",not any(h["code"]=="kein_verantwortlicher" for h in ak["hinweise"]))
# 2 Kundenänderung: bestätigt, angewendet, Folgeschritte als Aufgaben, Preis unverändert
pv=sql(f"select monatlich_cent from buchungen where id='{bw}'")
aid=a.post(f"{P}/buchungen/{bw}/aenderungen",json={"art":"zusatz","beschreibung":"Teamseite dazu","neue_werte":{"umfang":"Onepager plus Teamseite"},"preis_einmalig_cent":15000}).json()["aenderung"]["id"]
a.post(f"{P}/aenderungen/{aid}/bestaetigen",json={"nachweis":"Mail vom Kunden, 02.01.2027"}); r=a.post(f"{P}/aenderungen/{aid}/anwenden")
chk("Änderung angewendet, Preisschritt als Aufgabe statt stiller Preisänderung",r.status_code==200 and sql(f"select monatlich_cent from buchungen where id='{bw}'")==pv and int(sql(f"select count(*) from aufgaben where auto_schluessel='aend:{aid}:preis'"))==1,r.text)
# 3 Unterbrechung: pausiert -> keine Abrechnung aus Buchungen, keine neuen Leistungsaufgaben; Wiederaufnahme
a.post(P+"/abrechnungsplaene",json={"titel":"Aus Buchungen","intervall_monate":1,"aus_buchungen":True,"positionen":[],"naechste_am":(date.today()+timedelta(days=40)).isoformat()})
from app import db, auftragsumfang as au, abo
db.open_pool()
def pos():
    with db.tx("system") as cur:
        cur.execute("select * from abrechnungsplaene where kunden_id=%s and aus_buchungen",(kid,)); return abo._positionen(cur,cur.fetchone())
chk("Vor der Pause: KI-Leistung in der Abrechnung",any("ONE" in p["text"] for p in pos()),pos())
r=a.patch(f"/api/admin/buchungen/{bk}",json={"status":"pausiert"}); chk("Leistung pausiert",r.status_code==200 and sql(f"select status from buchungen where id='{bk}'")=="pausiert",r.text)
chk("In der Pause: nicht in der Abrechnung",not any("ONE" in p["text"] for p in pos()),pos())
sql(f"delete from aufgaben where buchung_id='{bk}' and auto_schluessel like 'lv:%'"); sql(f"update buchungen set aufgaben_lauf_am=null where id='{bk}'"); au.lauf()
chk("In der Pause: keine neuen Leistungsaufgaben",sql(f"select count(*) from aufgaben where buchung_id='{bk}' and auto_schluessel like 'lv:%'")=="0")
chk("Umfang/Änderungen der anderen Leistung bleiben unberührt",sql(f"select version from buchung_umfang where buchung_id='{bw}'")=="2")
r=a.patch(f"/api/admin/buchungen/{bk}",json={"status":"aktiv"}); sql(f"update buchungen set aufgaben_lauf_am=null where id='{bk}'"); au.lauf()
chk("Wiederaufnahme: wieder abgerechnet und Aufgaben wieder erzeugt",any("ONE" in p["text"] for p in pos()) and int(sql(f"select count(*) from aufgaben where buchung_id='{bk}' and auto_schluessel like 'lv:%'"))>0)
# 4 Teilkündigung: nur die KI-Leistung endet, Website läuft weiter
ende=(date.today()+timedelta(days=30)).isoformat(); r=a.post(f"{P}/buchungen/{bk}/beenden",json={"grund":"Kunde beendet nur KI","ende":ende,"bestaetigt":True})
chk("Teilkündigung erklärt, noch nicht wirksam",r.status_code==200 and r.json()["wirksam"] is False and sql(f"select status from buchungen where id='{bk}'")=="aktiv")
sql(f"update buchungen set ende_geplant='{(au.heute_berlin()-timedelta(days=1)).isoformat()}' where id='{bk}'"); au.enden_vollziehen()
chk("Nach dem Enddatum: KI-Leistung beendet, Aufgaben geschlossen, Website und Kunde unverändert",sql(f"select status from buchungen where id='{bk}'")=="gekuendigt" and sql(f"select count(*) from aufgaben where buchung_id='{bk}' and status='offen'")=="0" and sql(f"select status from buchungen where id='{bw}'")=="in_einrichtung" and sql(f"select status from kunden where id='{kid}'")=="aktiv")
chk("Nicht mehr in der Abrechnung, Website-Leistung weiter",not any("ONE" in p["text"] for p in pos()))
# 5 Zugang + Vertragsende -> Löschung erst nach Übergabe
zg=a.post(P+"/zugaenge",json={"art":"domain","bezeichnung":"leben-test.de","eigentuemer":"markentrix","berechtigung":"inhaber","kostentraeger":"markentrix","bei_vertragsende":"uebergeben"}).json()["id"]
vp=a.get(P+"/vertragsende-pruefung").json(); chk("Vertragsende-Prüfung nennt die offene Zugangsübergabe",any("Übergabe/Entzug offen" in x for x in vp["schritte"]),vp)
sql(f"update kunden set status='gekuendigt' where id='{kid}'"); kn=sql(f"select kundennummer from kunden where id='{kid}'")
chk("Löschung bei offener Übergabe gesperrt",a.post(P+"/loeschen",json={"bestaetigung":kn,"export_uebergeben":True}).status_code==400)
a.post(f"{P}/zugaenge/{zg}/erledigt",json={"art":"dokumentiert","nachweis":"Übergabeprotokoll unterschrieben"})
z=zipfile.ZipFile(io.BytesIO(c.get("/api/kunde/datenexport.zip").content)); ex=" ".join(z.read(n).decode("utf8","replace") for n in z.namelist() if n.startswith("daten/"))
chk("Export enthält vereinbarten Umfang, Änderung und Übergabe",("Onepager plus Teamseite" in ex) and ("Teamseite dazu" in ex) and "leben-test.de" in ex)
r=a.post(P+"/loeschen",json={"bestaetigung":kn,"export_uebergeben":True}); chk("Nach erledigter Übergabe: Löschung, Nachweise (Umfang/Änderung) bleiben",r.status_code==200 and sql(f"select count(*) from buchung_umfang where kunden_id='{kid}'")!="0" and sql(f"select count(*) from kunden_zugaenge where kunden_id='{kid}'")=="0",r.text)
# 6 Rechte über direkte API
kid2,c2,_=neuer_kunde("Rechte"); Q=f"/api/admin/kunden/{kid2}"; a.post(Q+"/buchungen",json={"produkt_code":"WEB_LANDING"}); b2=sql(f"select id from buchungen where kunden_id='{kid2}'")
S,cS,sa=partner("rsetter","setter"); C,cC,ca=partner("rcloser","closer")
a.post("/api/admin/mitarbeiter",json={"email":f"r325{sfx}@t.de","name":"Eva Eingeschraenkt","rechte":["kunden","leads","nachrichten"]}); time.sleep(1.5); httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"r325{sfx}@t.de"),"password":"MaxPasswort1234"})
time.sleep(1.5); eva=httpx.Client(base_url=B,headers=H,timeout=60); eva.post("/api/login",json={"email":f"r325{sfx}@t.de","password":"MaxPasswort1234"})
a.post(f"{Q}/buchungen/{b2}/umfang/uebernehmen"); a.put(f"{Q}/buchungen/{b2}/umfang",json={"umfang":"s","grenzen":"s","zuarbeit":"s","zusagen":"s"}); a.post(f"{Q}/buchungen/{b2}/umfang/bestaetigen"); a.post(Q+"/umsetzung/anlegen")
UM={"umfang":"x","grenzen":"y","zuarbeit":"z","zusagen":"w"}
AUF=[("GET",Q+"/auftragsakte",None),("GET",Q+"/umfang",None),("PUT",f"{Q}/buchungen/{b2}/umfang",UM),("POST",f"{Q}/buchungen/{b2}/aenderungen",{"art":"zusatz","beschreibung":"Test","neue_werte":{"umfang":"neu"}}),
 ("POST",Q+"/zugaenge",{"art":"domain","bezeichnung":"x.de"}),("POST",Q+"/umsetzung/uebernehmen",None),("POST",Q+"/qualitaet",{"art":"website","titel":"Qualitätsprüfung Rechte"}),
 ("GET",Q+"/export.zip",None),("GET",Q+"/belege",None),("GET","/api/admin/blockaden",None)]
def ruf(cl,m,u,b): return cl.request(m,u,json=b).status_code
for name,cl in (("Kunde",c2),("Setter",cS),("Closer",cC)):
    res=[(m,u.split("/")[-1],ruf(cl,m,u,b)) for m,u,b in AUF]; chk(f"{name}: kein Zugriff auf Auftrags-/Akten-Endpunkte (alle 401/403)",all(s in (401,403) for _,_,s in res),res)
chk("Ohne Anmeldung: alle abgewiesen",all(ruf(httpx.Client(base_url=B,headers=H),m,u,b) in (401,403) for m,u,b in AUF))
res={(m,u.split("/")[-1]):ruf(eva,m,u,b) for m,u,b in AUF}
chk("Eingeschränkter Admin (Bereich kunden): Akte, Umfang, Änderung, Zugang, Qualität erlaubt",all(res[k]==200 for k in (("GET","auftragsakte"),("GET","umfang"),("POST","aenderungen"),("POST","zugaenge"),("POST","qualitaet"))),res)
chk("Eingeschränkter Admin: Belegliste verweigert; bestätigter Umfang gesperrt (409) wie beim Volladmin",res[("GET","belege")]==403 and res[("PUT","umfang")]==409,res)
# B11 (Entscheidung Inhaber): Der Export enthält Angebote/Rechnungen nur mit Bereich "finanzen"
ze=zipfile.ZipFile(io.BytesIO(eva.get(Q+"/export.zip").content)); za=zipfile.ZipFile(io.BytesIO(a.get(Q+"/export.zip").content))
chk("Export: Bereich kunden ohne Belege (Hinweis, keine belege.json), Volladmin mit Belegen",res[("GET","export.zip")]==200 and "belege/HINWEIS.txt" in ze.namelist() and "daten/belege.json" not in ze.namelist() and "daten/angebote.json" not in ze.namelist() and "daten/belege.json" in za.namelist() and "belege/HINWEIS.txt" not in za.namelist(),ze.namelist())
chk("Eingeschränkter Admin darf nicht Verantwortlicher werden/übernehmen",res[("POST","uebernehmen")] in (400,403),res)
resv={(m,u.split("/")[-1]):ruf(a,m,u,b) for m,u,b in AUF}; chk("Volladmin: alle Endpunkte erreichbar",all(s in (200,409) for s in resv.values()) and resv[("PUT","umfang")]==409,resv)
