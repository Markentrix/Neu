import httpx, time, re, email, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain":
            if str(p.get("Content-Transfer-Encoding","")).lower()=="8bit": return p.get_payload()     # kurze Zeilen gehen unkodiert (8bit) raus
            return p.get_payload(decode=True).decode("utf8","replace")
def mail_an(adr, enthaelt=""):
    time.sleep(1.2)
    return [m for m in mails() if adr in str(m["To"]) and enthaelt in str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))) + text(m)]
def token(adr):
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m))
            if g: return g.group(1)
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+391)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"
from app import db
db.open_pool()

kid,c,adr=neuer_kunde("Betroffene")
kid2,c2,adr2=neuer_kunde("Fremder")
M=f"gast{sfx}@x.de"; T="0511 123456"
def ins(q):
    r=subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True)
    if r.returncode or r.stderr: chk('SQLFEHLER',False,r.stderr)
ins(f"insert into anfragen (kunden_id,name,kontakt,nachricht) values ('{kid}','Gast Eins','{M.upper()}','Bitte Rückruf')")
ins(f"insert into anfragen (kunden_id,name,kontakt,nachricht) values ('{kid}','Gast Eins','{T}','Noch eine')")
ins(f"insert into anfragen (kunden_id,name,kontakt,nachricht) values ('{kid}','Anderer','andere{sfx}@x.de','bleibt')")
ins(f"insert into anfragen (kunden_id,name,kontakt,nachricht) values ('{kid2}','Gast Eins','{M}','fremder Kunde')")
ins(f"insert into kontakte (kunden_id,name,email,telefon) values ('{kid}','Gast Eins','{M}','0511/123456')")
ins(f"insert into website_warteliste (kunden_id,name,email,tag) values ('{kid}','Gast Eins','{M}',current_date)")
ins(f"insert into website_gutscheine (kunden_id,ref,name,email,betrag,empfaenger,widmung) values ('{kid}','G-{sfx}','Gast Eins','{M}',50,'Oma','Alles Gute')")
ins(f"insert into shop_bestellungen (kunden_id,ref,nr,name,email,telefon,lieferart,adresse,zahlungsart,zwischensumme_cent,versand_cent,summe_cent,anmerkung,erstellt_am) values ('{kid}','N-NEU-{sfx}',9001,'Gast Eins','{M}','{T}','versand',jsonb_build_object('strasse','Weg 1'),'paypal',1000,0,1000,'Klingeln',now())")
ins(f"insert into shop_bestellungen (kunden_id,ref,nr,name,email,telefon,lieferart,adresse,zahlungsart,zwischensumme_cent,versand_cent,summe_cent,anmerkung,erstellt_am) values ('{kid}','N-ALT-{sfx}',9002,'Gast Eins','{M}','{T}','abholung',null,'abholung',500,0,500,'alt',now()-interval '11 years')")
ins(f"insert into shop_positionen (kunden_id,bestellung_id,produkt_schluessel,name,wunschtext,menge,einzelpreis_cent) select '{kid}',id,'p','Becher','Für Gast',1,1000 from shop_bestellungen where ref='N-NEU-{sfx}'")
ins(f"insert into shop_positionen (kunden_id,bestellung_id,produkt_schluessel,name,wunschtext,menge,einzelpreis_cent) select '{kid}',id,'p','Becher','Für Gast alt',1,500 from shop_bestellungen where ref='N-ALT-{sfx}'")
ins(f"insert into termine (kunden_id,titel,beginn,kontakt_name,kontakt_info) values ('{kid}','Beratung',now(),'Gast Eins','{M}')")
# Suche
r=c.post("/api/kunde/betroffene/suche",json={"email":M}); t=r.json()["treffer"]
chk("Suche über E-Mail findet alle Bereiche ohne Groß-/Kleinschreibung",r.status_code==200 and t.get("anfragen",{}).get("anzahl")==1 and "kontakte" in t and "website_warteliste" in t and "website_gutscheine" in t and t.get("shop_bestellungen",{}).get("anzahl")==2 and "termine" in t,r.text)
chk("Suche gibt nur Anzahlen, keine Inhalte","Gast" not in r.text)
r=c.post("/api/kunde/betroffene/suche",json={"telefon":"0511/123 456"}); t=r.json()["treffer"]
chk("Suche über Telefon vergleicht nur Ziffern",t.get("anfragen",{}).get("anzahl")==1 and t.get("kontakte",{}).get("anzahl")==1 and t.get("shop_bestellungen",{}).get("anzahl")==2,r.text)
chk("Teiltreffer gibt es nicht",c.post("/api/kunde/betroffene/suche",json={"email":f"gast{sfx}@x.dee"}).json()["treffer"]=={})
chk("Ohne Kriterium oder mit kurzer Nummer: 400",c.post("/api/kunde/betroffene/suche",json={}).status_code==400 and c.post("/api/kunde/betroffene/suche",json={"telefon":"123"}).status_code==400 and c.post("/api/kunde/betroffene/suche",json={"email":"kaputt"}).status_code==400)
chk("Anderer Kunde sieht nichts von diesen Daten",c2.post("/api/kunde/betroffene/suche",json={"email":M}).json()["treffer"].get("anfragen",{}).get("anzahl")==1 and "kontakte" not in c2.post("/api/kunde/betroffene/suche",json={"email":M}).json()["treffer"])
# Anfrage
r=c.post("/api/kunde/betroffene",json={"art":"auskunft","name":"Gast Eins","email":M,"quelle":"mail"}); aid=r.json().get("id")
chk("Anfrage anlegen",r.status_code==200 and aid,r.text)
chk("Unbekannte Art wird abgelehnt",c.post("/api/kunde/betroffene",json={"art":"x","name":"Ab"}).status_code==400)
l=c.get("/api/kunde/betroffene").json()["anfragen"]; chk("Liste zeigt Anfrage mit 30 Tagen Frist",len(l)==1 and sql(f"select frist_am=eingang_am+30 from kunden_betroffene where id='{aid}'")=="t")
# Identitätssperre
chk("Auskunft ohne Identitätsprüfung: 400",c.post("/api/kunde/betroffene/auskunft",json={"email":M,"anfrage_id":aid}).status_code==400)
chk("Löschung ohne Identitätsprüfung: 400",c.post("/api/kunde/betroffene/loeschen",json={"email":M,"anfrage_id":aid,"bestaetigt":True}).status_code==400)
chk("Fremde Anfrage-ID: 404",c2.post("/api/kunde/betroffene/auskunft",json={"email":M,"anfrage_id":aid}).status_code in (400,404) and c2.patch(f"/api/kunde/betroffene/{aid}",json={"status":"erledigt"}).status_code==404)
chk("Identität bestätigen",c.patch(f"/api/kunde/betroffene/{aid}",json={"identitaet_geprueft":True}).status_code==200)
# Auskunft
r=c.post("/api/kunde/betroffene/auskunft",json={"email":M,"anfrage_id":aid}); j=r.json() if r.status_code==200 else {}
b=j.get("bereiche",{})
chk("Auskunft enthält alle Bereiche und bestellte Artikel",r.status_code==200 and {"anfragen","kontakte","website_warteliste","website_gutscheine","shop_bestellungen","shop_positionen","termine"}<=set(b),list(b))
chk("Auskunft enthält die Inhalte der Person, nicht die anderer",any("Rückruf" in str(x) for x in b.get("anfragen",{}).get("daten",[])) and "bleibt" not in str(b) and "fremder" not in str(b))
chk("Auskunft ohne interne Schlüssel (kunden_id, Token)","kunden_id" not in r.text and "token" not in r.text)
chk("Anfrage steht danach auf „in Arbeit“",sql(f"select status from kunden_betroffene where id='{aid}'")=="in_arbeit")
# Löschung
chk("Ohne Bestätigung keine Löschung",c.post("/api/kunde/betroffene/loeschen",json={"email":M,"anfrage_id":aid}).status_code==400)
r=c.post("/api/kunde/betroffene/loeschen",json={"email":M,"telefon":T,"anfrage_id":aid,"bestaetigt":True}); j=r.json()
chk("Löschung meldet Anonymisierung und Aufbewahrung",r.status_code==200 and j["anonymisiert"].get("anfragen")==2 and j["geloescht"].get("website_warteliste")==1 and j["aufbewahrt"].get("shop_bestellungen")==1,r.text)
chk("Anfragen anonymisiert, fremde Daten unberührt",sql(f"select count(*) from anfragen where kunden_id='{kid}' and name='[gelöscht]' and kontakt='[gelöscht]'")=="2" and sql(f"select nachricht from anfragen where kunden_id='{kid}' and name='Anderer'")=="bleibt" and sql(f"select kontakt from anfragen where kunden_id='{kid2}'")==M)
chk("Warteliste gelöscht, Gutschein anonymisiert mit Betrag und Referenz",sql(f"select count(*) from website_warteliste where kunden_id='{kid}'")=="0" and sql(f"select name||email||empfaenger||widmung||betrag from website_gutscheine where kunden_id='{kid}'")=="[gelöscht][gelöscht][gelöscht][gelöscht]50.00" and sql(f"select ref from website_gutscheine where kunden_id='{kid}'")==f"G-{sfx}")
chk("Junge Bestellung bleibt vollständig (Aufbewahrung)",sql(f"select name||email from shop_bestellungen where ref='N-NEU-{sfx}'")==f"Gast Eins{M}" and sql(f"select wunschtext from shop_positionen p join shop_bestellungen b on b.id=p.bestellung_id where b.ref='N-NEU-{sfx}'")=="Für Gast")
chk("Bestellung älter als 10 Jahre anonymisiert, Betrag bleibt",sql(f"select name||email||coalesce(adresse::text,'')||summe_cent from shop_bestellungen where ref='N-ALT-{sfx}'")=="[gelöscht][gelöscht]500" and sql(f"select wunschtext from shop_positionen p join shop_bestellungen b on b.id=p.bestellung_id where b.ref='N-ALT-{sfx}'")=="[gelöscht]")
chk("Kontakt und Termin anonymisiert",sql(f"select name||email||telefon from kontakte where kunden_id='{kid}'")=="[gelöscht][gelöscht][gelöscht]" and sql(f"select kontakt_name||kontakt_info from termine where kunden_id='{kid}'")=="[gelöscht][gelöscht]")
chk("Anfrage ist erledigt",sql(f"select status||erledigt_am::text from kunden_betroffene where id='{aid}'")=="erledigt"+sql("select current_date::text"))
chk("Danach findet die Suche nur noch die aufbewahrte Bestellung",c.post("/api/kunde/betroffene/suche",json={"email":M}).json()["treffer"].get("shop_bestellungen",{}).get("anzahl")==1 and "anfragen" not in c.post("/api/kunde/betroffene/suche",json={"email":M}).json()["treffer"])
chk("Protokoll ohne personenbezogene Daten",int(sql(f"select count(*) from audit_log where aktion like 'betroffene_%' and kunden_id='{kid}'"))>=4 and M not in sql(f"select string_agg(details::text,' ') from audit_log where aktion like 'betroffene_%' and kunden_id='{kid}'"))
# Rechte
vl=httpx.Client(base_url=B,headers=H)
chk("Ohne Anmeldung: kein Zugriff",vl.get("/api/kunde/betroffene").status_code in (401,403) and vl.post("/api/kunde/betroffene/suche",json={"email":M}).status_code in (401,403))
chk("Vertragsende löscht die Anfragen mit (offboarding-Liste)","kunden_betroffene" in __import__("app.offboarding",fromlist=["x"]).LOESCH_TABELLEN)
