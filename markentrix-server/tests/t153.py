import subprocess
"""Login-Protokoll, Rückläufer und Erinnerungs-Obergrenze im Mail-Verlauf, Kunden-Gesundheit, DATEV-Export."""
import httpx, time, re, email, subprocess, os, sys
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, angebotserinnerung, datev
db.open_pool()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
def token(adr):
    time.sleep(1.2)
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m) or "")
            if g: return g.group(1)
ADMPW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":ADMPW})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","steuernummer":"12/345/67890","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","bank":"Testbank","kleinunternehmer":False,"mwst_satz":19})
sfx=str(int(time.time()))
# ---------------------------------------------------------------- Login-Protokoll
k=a.post("/api/admin/kunden",json={"firma":f"Loginkunde {sfx}","ansprechpartner":"Lena Login","email":f"ll{sfx}@k.de","telefon":"0511 123456","strasse":"Weg 1","plz":"29221","ort":"Celle","branche":"Kfz","paket_code":"KI_ONE","einladen":True}).json()
kid=k["id"]
httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"ll{sfx}@k.de"),"password":"InhaberPasswort1"})
c=httpx.Client(base_url=B,headers={**H,"User-Agent":"Mozilla/5.0 (Windows NT 10.0) Chrome/120.0 Safari/537.36"})
chk("Falsches Passwort abgelehnt",c.post("/api/login",json={"email":f"ll{sfx}@k.de","password":"falsch"}).status_code==401)
chk("Zweites falsches Passwort",c.post("/api/login",json={"email":f"ll{sfx}@k.de","password":"nochfalsch"}).status_code==401)
chk("Unbekannte Adresse wird nicht protokolliert",c.post("/api/login",json={"email":f"niemand{sfx}@k.de","password":"x"}).status_code==401 and sql("select count(*) from login_protokoll where benutzer_id is null")=="0")
chk("Anmeldung klappt",c.post("/api/login",json={"email":f"ll{sfx}@k.de","password":"InhaberPasswort1"}).status_code==200)
d=c.get("/api/kunde/anmeldungen").json()
chk("Inhaber sieht 2 Fehlversuche und 1 Erfolg",d["fehler_7_tage"]==2 and d["erfolge_7_tage"]==1,d)
chk("Neueste Anmeldung zuerst, Gerät grob, IP gekürzt",d["eintraege"][0]["ok"] and "Chrome auf Windows"==d["eintraege"][0]["geraet"] and d["eintraege"][0]["ip"].endswith(".0"),d["eintraege"][0])
chk("Fehlergrund gespeichert",{x["grund"] for x in d["eintraege"] if not x["ok"]}=={"passwort"},d["eintraege"])
chk("Eigene Anmeldungen",len(c.get("/api/konto/anmeldungen").json()["eintraege"])==3)
chk("Admin sieht das Protokoll beim Kunden",a.get(f"/api/admin/kunden/{kid}/anmeldungen").json()["fehler_7_tage"]==2)
chk("Ohne Anmeldung gesperrt",httpx.get(B+"/api/kunde/anmeldungen",headers=H).status_code in (401,403))
chk("Kunde nicht im Admin-Protokoll",c.get(f"/api/admin/kunden/{kid}/anmeldungen").status_code in (401,403))
chk("Unbekannter Kunde 404",a.get("/api/admin/kunden/00000000-0000-0000-0000-000000000000/anmeldungen").status_code==404)
sql(f"insert into login_protokoll (benutzer_id, kunden_id, ok, art) select id, kunden_id, true, 'passwort' from benutzer where kunden_id='{kid}' limit 1")
sql(f"update login_protokoll set zeit=now()-interval '200 days' where id=(select max(id) from login_protokoll where kunden_id='{kid}')")
from app import loginlog
with db.tx("system") as cur: n=loginlog.aufraeumen(cur)
chk("Aufräumen löscht nur Einträge über 180 Tage",n==1 and int(sql(f"select count(*) from login_protokoll where kunden_id='{kid}'"))==3,n)
# ---------------------------------------------------------------- Rückläufer
lid=a.post("/api/admin/leads",json={"firma":f"Grenzlead {sfx}","telefon":f"0511 78{sfx[-5:]}","ort":"Celle","plz":"29221","email":f"gl{sfx}@lead.de","ansprechpartner":"Herr Grenz","trotzdem":True}).json()["id"]
a.put("/api/admin/einstellungen/angebote",json={"auto_erinnerung":True})
pos=[{"text":"BUSINESS – monatlich","menge":1,"einheit":"Monat","preis_cent":19900}]
bids=[]
for i in range(2):
    b=a.post(f"/api/admin/leads/{lid}/angebote",json={"betreff":f"A{i}","einleitung":"H","schluss":"D","positionen":pos,"leistungen":[]}).json()["id"]
    a.post(f"/api/admin/leads/{lid}/angebote/{b}/senden",json={"gueltig_tage":30}); sql(f"update belege set versendet_am=now()-interval '5 days', erinnert_am=NULL where id='{b}'"); bids.append(b)
chk("Obergrenze ist standardmäßig aus",a.get("/api/admin/mail-grenzen").json()["erinnerung_max"]==0)
chk("Ungültige Obergrenze abgelehnt",a.put("/api/admin/mail-grenzen",json={"erinnerung_max":99,"tage":14}).status_code==422)
chk("Obergrenze 1 in 14 Tagen setzen",a.put("/api/admin/mail-grenzen",json={"erinnerung_max":1,"tage":14}).status_code==200)
n0=len(mails()); n=angebotserinnerung.auto_lauf(); time.sleep(1.5)
z=lambda b: sql(f"select erinnerungen from belege where id='{b}'")
chk("Nur eine automatische Erinnerung, die zweite wird zurückgehalten",n==1 and sorted([z(bids[0]),z(bids[1])])==["0","1"] and len(mails())-n0==1,[n,z(bids[0]),z(bids[1])])
d=a.get(f"/api/admin/leads/{lid}/mails").json()
chk("Verlauf: 1 Erinnerung gezählt, 1 zurückgehalten, kein Fehler",any(x["art"]=="erinnerung" and x["n"]==1 for x in d["arten"]) and d["uebersprungen"]==1 and d["fehler"]==0,d["arten"])
chk("Zurückgehaltene Mail ist am Angebot kein Mailfehler",sql(f"select count(*) from belege where id in ('{bids[0]}','{bids[1]}') and mail_fehler is not null")=="0")
angebotserinnerung.auto_lauf()
chk("Erneuter Lauf: kein zweiter Eintrag am selben Tag",a.get(f"/api/admin/leads/{lid}/mails").json()["uebersprungen"]==1)
a.put("/api/admin/mail-grenzen",json={"erinnerung_max":0,"tage":14})
bz=[b for b in bids if z(b)=="0"][0]; sql(f"update belege set erinnert_am=NULL where id='{bz}'")
n=angebotserinnerung.auto_lauf(); time.sleep(1.2)
chk("Obergrenze aus: die zurückgehaltene geht raus",n==1 and z(bz)=="1",n)
# Rückläufer markieren
mid=[x for x in a.get(f"/api/admin/leads/{lid}/mails").json()["mails"] if x["ok"] and not x["uebersprungen"]][0]["id"]
r=a.post(f"/api/admin/leads/{lid}/mails/{mid}/zurueck",json={"zurueck":True}); chk("Rückläufer markiert",r.status_code==200,r.text)
d=a.get(f"/api/admin/leads/{lid}/mails").json(); chk("Verlauf zählt Rückläufer",d["zurueck"]==1 and any(x["zurueck"] for x in d["mails"]),d["zurueck"])
chk("Rückläufer zurücknehmen",a.post(f"/api/admin/leads/{lid}/mails/{mid}/zurueck",json={"zurueck":False}).status_code==200 and a.get(f"/api/admin/leads/{lid}/mails").json()["zurueck"]==0)
chk("Fremde Mail-ID: 404",a.post(f"/api/admin/leads/{lid}/mails/999999999/zurueck",json={"zurueck":True}).status_code==404)
d=a.get(f"/api/admin/kunden/{kid}/mails").json(); m1=[x for x in d["mails"] if x["ok"]][0]["id"]
a.post(f"/api/admin/kunden/{kid}/mails/{m1}/zurueck",json={"zurueck":True})
st=a.get(f"/api/admin/kunden/{kid}/stammdaten-check").json(); chk("Rückläufer an die Kundenadresse erscheinen im Stammdaten-Check",any(p["feld"]=="email_funktioniert" and not p["ok"] for p in st["punkte"]),st)
# ---------------------------------------------------------------- Gesundheit
g=a.get("/api/admin/kunden-gesundheit"); chk("Gesundheit lädt",g.status_code==200 and "kunden" in g.json(),g.text[:200])
x=[q for q in g.json()["kunden"] if q["id"]==kid]
chk("Kunde mit Rückläufer steht drin, mit Grund",bool(x) and x[0]["stufe"] in ("rot","gelb") and any("Mails" in t for t in x[0]["gruende"]),x)
chk("Sortiert nach Dringlichkeit",all(g.json()["kunden"][i]["punkte"]>=g.json()["kunden"][i+1]["punkte"] for i in range(len(g.json()["kunden"])-1)))
chk("Inhaber ohne Zwei-Faktor wird vermerkt",bool(x) and any("Zwei-Faktor" in t for t in x[0]["gruende"]),x[0]["gruende"] if x else None)
sql(f"update benutzer set letzter_login=now()-interval '90 days' where kunden_id='{kid}'")
x=[q for q in a.get("/api/admin/kunden-gesundheit").json()["kunden"] if q["id"]==kid][0]; chk("Lange nicht angemeldet wird vermerkt",any("Tagen nicht angemeldet" in t for t in x["gruende"]),x["gruende"])
chk("Kunde darf Gesundheit nicht lesen",c.get("/api/admin/kunden-gesundheit").status_code in (401,403))
# ---------------------------------------------------------------- DATEV
sql("delete from portal_einstellungen where schluessel='datev'")
chk("Ohne Einstellungen: 400 mit Hinweis",a.get("/api/admin/datev-export.csv",params={"jahr":2026}).status_code==400 and "Beraternummer" in a.get("/api/admin/datev-export.csv",params={"jahr":2026}).text)
chk("Einstellungen mit Buchstaben abgelehnt",a.put("/api/admin/datev-einstellungen",json={"skr":"03","berater":"12a45","mandant":"1"}).status_code==400)
chk("Einstellungen speichern",a.put("/api/admin/datev-einstellungen",json={"skr":"03","berater":"12345","mandant":"7"}).status_code==200)
e=a.get("/api/admin/datev-einstellungen").json(); chk("Einstellungen lesen",e["berater"]=="12345" and e["mandant"]=="7" and "03" in e["standard"],e)
def rechnung(kunde,preis):
    a.post(f"/api/admin/kunden/{kunde}/belege",json={"art":"rechnung","betreff":"DATEV","positionen":[{"text":"Leistung","menge":1,"einheit":"","preis_cent":preis}]})
    rid=a.get(f"/api/admin/kunden/{kunde}/belege").json()[0]["id"]; subprocess.run(["su","postgres","-c","psql -q -h /var/tmp/pgtest -p 54329 markentrix -c \"update kunden set strasse=coalesce(nullif(strasse,''),'Teststr. 1'), plz=coalesce(nullif(plz,''),'29221'), ort=coalesce(nullif(ort,''),'Celle')\""],capture_output=True); a.post(f"/api/admin/belege/{rid}/ausstellen"); return rid
jahr=int(sql("select extract(year from current_date)::int"))
r1=rechnung(kid,10000); r2=rechnung(kid,20000); a.post(f"/api/admin/belege/{r2}/bezahlt",json={})
x=a.get("/api/admin/datev-export.csv",params={"jahr":jahr}); chk("Export liefert Datei",x.status_code==200 and "EXTF_Buchungsstapel" in x.headers.get("content-disposition",""),x.text[:200])
t=x.content.decode("cp1252").split("\r\n")
chk("Kopfzeile EXTF 700, Buchungsstapel, 31 Felder",t[0].startswith('EXTF;700;21;"Buchungsstapel";13;') and len(t[0].split(";"))==31,len(t[0].split(";")))
chk("Berater, Mandant, Kontenrahmen im Kopf",t[0].split(";")[10:12]==["12345","7"] and t[0].split(";")[26]=='"03"' and t[0].split(";")[13]=="4",t[0])
chk("Spaltenüberschriften, 14 Spalten",len(t[1].split(";"))==14 and t[1].startswith("Umsatz"))
nr=sql(f"select nummer from belege where id='{r1}'"); zeilen=[l for l in t[2:] if l]
mine=[l for l in zeilen if nr in l]
chk("Rechnung: 119,00 Soll, Debitor 10000+Kundennummer, Erlöskonto 8400",any(l.startswith('119,00;"S";"EUR";;;;') and ";8400;" in l for l in mine),mine)
debi=str(10000+int(re.sub(r"\D","",sql(f"select kundennummer from kunden where id='{kid}'"))))
chk("Debitor je Kunde",any(f";{debi};8400;" in l for l in mine),(debi,mine))
nr2=sql(f"select nummer from belege where id='{r2}'"); z2=[l for l in zeilen if nr2 in l]
chk("Bezahlte Rechnung: Rechnung und Zahlungseingang (Bank 1200)",len(z2)==2 and any(";1200;"+debi+";" in l for l in z2),z2)
x2=a.get("/api/admin/datev-export.csv",params={"jahr":jahr,"zahlungen":"false"}).content.decode("cp1252")
chk("Ohne Zahlungen keine Bankbuchung",";1200;" not in x2)
chk("Monatsexport nur der Monat",a.get("/api/admin/datev-export.csv",params={"jahr":jahr,"monat":int(sql("select extract(month from current_date)::int"))}).status_code==200 and a.get("/api/admin/datev-export.csv",params={"jahr":2020,"monat":1}).content.decode("cp1252").count("RE-")==0)
sid=a.post(f"/api/admin/belege/{r1}/stornieren").json()["id"]
t=a.get("/api/admin/datev-export.csv",params={"jahr":jahr}).content.decode("cp1252")
chk("Storno steht als Haben-Buchung",any(l.startswith('119,00;"H"') for l in t.split("\r\n")),t[-600:])
chk("Umlaute korrekt (Windows-1252)","BU-Schlüssel" in t)
a.put("/api/admin/datev-einstellungen",json={"skr":"04","berater":"12345","mandant":"7"})
y=a.get("/api/admin/datev-export.csv",params={"jahr":jahr}); chk("SKR 04: 19 % mit Standardkonto 4400",y.status_code==200 and ";4400;" in y.content.decode("cp1252"),y.text[:200])
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","steuernummer":"12/345/67890","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","bank":"Testbank","kleinunternehmer":True,"mwst_satz":19})
r3=rechnung(kid,5000)
y=a.get("/api/admin/datev-export.csv",params={"jahr":jahr}); chk("Rechnung ohne USt bei SKR 04 ohne Konto: 400 mit Hinweis",y.status_code==400 and "ohne Umsatzsteuer" in y.text,y.text[:200])
a.put("/api/admin/datev-einstellungen",json={"skr":"03","berater":"12345","mandant":"7"})
y=a.get("/api/admin/datev-export.csv",params={"jahr":jahr}); chk("SKR 03: Kleinunternehmer-Konto 8195",y.status_code==200 and ";8195;" in y.content.decode("cp1252"),y.text[:200])
chk("Export wird protokolliert",int(sql("select count(*) from audit_log where aktion='datev_export'"))>=5)
chk("Export nur für Admin",c.get("/api/admin/datev-export.csv",params={"jahr":jahr}).status_code in (401,403))
# Einheiten
chk("Debitor-Bereich",datev.debitor("MK-1001")=="11001" and datev.debitor("MK-99999999")=="10000" and datev.debitor(None)=="10000")
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","steuernummer":"12/345/67890","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","bank":"Testbank","kleinunternehmer":False,"mwst_satz":19})
