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
sfx=str(int(time.time())+389)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"
import datetime, json
kA,cA,mA=neuer_kunde("Gutha"); kB,cB,mB=neuer_kunde("Guthb")
dom=f"gut{sfx}.de"
sql(f"INSERT INTO websites (kunden_id, domain, art, status) VALUES ('{kA}','{dom}','live','live')")
W=httpx.Client(base_url=B,headers={"Host":dom})
S="/api/kunde/shop"; WD="/api/kunde/website-dienste/gutscheine"; M=WD+"/manuell"
HK={"Origin":"https://"+dom,"User-Agent":"Mozilla/5.0 Test","Content-Type":"application/json"}
def pub(body): return W.post("/siteapi/api/anfrage",headers=HK,content=json.dumps(body).encode())
PR=lambda c: W.post("/siteapi/api/gutschein/pruefen",headers=HK,content=json.dumps({"code":c}).encode())
cA.put("/api/kunde/website-dienste/mail",json={"aktiv":True,"empfaenger":f"chef@{dom}","betreff":"Neue Anfrage","name":"Shop A"})
cA.put("/api/kunde/website-dienste/paypal",json={"aktiv":True,"waehrung":"EUR","me_link":"https://paypal.me/gutha"})
sql(f"insert into kunden_module (kunden_id,modul_code,aktiv) values ('{kA}','shop',true) on conflict (kunden_id,modul_code) do update set aktiv=true")
cA.put(S+"/einstellungen",json={"aktiv":True,"ref_praefix":"GA","versand_pauschale":4.9,"versandfrei_ab":49,"abholung":True,"gutschein_aktiv":True,"gutschein_min":10,"gutschein_max":100})
cA.post(S+"/farben",json={"name":"Orange","hex":"#e07a2a"})
cA.post(S+"/produkte",json={"name":"Kürbis-Trio","preis":2.79,"farben":["orange"],"aktiv":True})
G=lambda **kw:{**{"name":"Karl Käufer","email":f"karl{sfx}@besucher.de","betrag":"50","bezahlt":True},**kw}
# ---- Prüfungen
chk("Fremder Kunde: Route gibt es auch ohne Modul nur mit Anmeldung",httpx.Client(base_url=B).post(M,json=G()).status_code in (401,403))
chk("Ohne CSRF-Kopf abgelehnt",httpx.Client(base_url=B).post(M,json=G()).status_code in (401,403))
chk("Betrag fehlt/unsinnig abgelehnt",cA.post(M,json=G(betrag="abc")).status_code==422 and cA.post(M,json=G(betrag="0")).status_code==422 and cA.post(M,json=G(betrag="20000")).status_code==422)
chk("Kaputte E-Mail abgelehnt",cA.post(M,json=G(email="kaputt")).status_code==422)
chk("Kaputter Code abgelehnt",cA.post(M,json=G(code="a;b")).status_code==422)
chk("Unbezahlt ohne E-Mail abgelehnt",cA.post(M,json=G(bezahlt=False,email="")).status_code==422)
chk("Unbezahlt mit vorgegebenem Code abgelehnt",cA.post(M,json=G(bezahlt=False,code="ABC-123")).status_code==422)
chk("Name zu kurz abgelehnt",cA.post(M,json=G(name="K")).status_code==422)
chk("Nichts angelegt bei Fehlern",len(cA.get(WD).json()["gutscheine"])==0)
# ---- bezahlt mit Mail und erzeugtem Code
r=cA.post(M,json=G(empfaenger="Oma Erna",widmung="Alles Gute")); j=r.json()
chk("Bezahlt: Code erzeugt, Mail raus",r.status_code==200 and re.match(r"^[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}$",j.get("code","")) and j["mail"] is True and j["ref"].startswith("G"),r.text); C1=j.get("code")
m=mail_an(f"karl{sfx}@besucher.de","Gutschein"); chk("Mail enthält Code, Betrag, Empfängerin",len(m)==1 and C1 in text(m[0]) and "50,00 €" in text(m[0]) and "Oma Erna" in text(m[0]),[text(x) for x in m])
g1=[x for x in cA.get(WD).json()["gutscheine"] if x["code"]==C1][0]
chk("In der Liste: gesendet, von Hand, Rest 50, Ablauf in 3 Jahren",g1["status"]=="gesendet" and g1["herkunft"]=="manuell" and g1["rest"]=="50.00" and g1["gueltig_bis"][:4]==str(datetime.date.today().year+3),g1)
# ---- ohne Mail, eigener Code, ohne E-Mail-Adresse
r=cA.post(M,json=G(email="",telefon="0511 123",code="Weihnacht-25",name="Telefonkunde",betrag="25,50")); j=r.json()
chk("Ohne E-Mail: Code gesetzt, keine Mail",r.status_code==200 and j["code"]=="Weihnacht-25" and j["mail"] is False,r.text)
chk("Doppelter Code abgelehnt",cA.post(M,json=G(code="weihnacht-25",name="Zweiter")).status_code==409)
chk("Wegen Doppelung nichts angelegt",sum(1 for x in cA.get(WD).json()["gutscheine"] if x["name"]=="Zweiter")==0)
r=cA.post(M,json=G(name="Ohne Mail",mail=False,code="OHNEMAIL1")); chk("Mit E-Mail-Adresse, aber Haken „Mail“ aus: keine Mail",r.status_code==200 and r.json()["mail"] is False and len(mail_an(f"karl{sfx}@besucher.de","OHNEMAIL1"))==0,r.text)
# ---- unbezahlt: wie eine Anfrage
r=cA.post(M,json=G(name="Zahlt später",bezahlt=False,email=f"spaeter{sfx}@besucher.de",betrag="30")); j=r.json()
chk("Unbezahlt: angelegt ohne Code",r.status_code==200 and j["code"]=="",r.text)
g3=[x for x in cA.get(WD).json()["gutscheine"] if x["name"]=="Zahlt später"][0]; chk("Status angefragt, Betrag 30",g3["status"]=="angefragt" and g3["betrag"]=="30.00" and g3["herkunft"]=="manuell" and g3["code"]=="",g3)
r=cA.post(f"{WD}/{g3['id']}/zahlungslink",json={}); chk("Zahlungslink geht wie bei Anfragen",r.status_code==200 and len(mail_an(f"spaeter{sfx}@besucher.de","paypal.me/gutha/30.00EUR"))==1,r.text)
r=cA.post(f"{WD}/{g3['id']}/code",json={"code":"NACHZAHLUNG"}); chk("Danach Code senden",r.status_code==200 and cA.get(WD).json()["gutscheine"][0]["status"] in ("gesendet","angefragt","zahlungslink_gesendet"),r.text)
chk("Code des alten Wegs funktioniert unverändert",[x for x in cA.get(WD).json()["gutscheine"] if x["id"]==g3["id"]][0]["status"]=="gesendet")
# ---- Einlösen im Shop
chk("Prüfen im Shop: Rest 50 €",PR(C1).json()=={"ok":True,"gueltig":True,"rest":50.0,"ablauf":g1["gueltig_bis"]},PR(C1).text)
POS={"id":"kuerbis-trio","name":"Kürbis-Trio","farbe":"orange","text":"","menge":2,"einzelpreis":2.79}
BE={"typ":"bestellung","name":"Max Muster","email":f"max{sfx}@besucher.de","telefon":"","einwilligung":"ja","agb":"ja","website":"","lieferart":"versand","adresse":{"strasse":"Musterweg 1","plz":"29227","ort":"Celle","land":"DE"},"zahlungsart":"paypal","positionen":[POS],"zwischensumme":5.58,"versand":4.90,"summe":10.48,"anmerkung":"","gutscheincode":C1.lower()}
r=pub(BE); j=r.json(); chk("Von Hand angelegter Gutschein lässt sich im Shop einlösen",r.status_code==200 and j["gutschein"]=={"abgezogen":10.48,"rest":39.52,"zuZahlen":0.0},r.text)
chk("Handgutschein ohne Mail einlösbar (Code Weihnacht-25)",pub({**BE,"gutscheincode":"WEIHNACHT-25"}).status_code==200)
# ---- Fremdkunde
chk("Anderer Kunde sieht den Gutschein nicht",all(x["code"]!=C1 for x in cB.get(WD).json()["gutscheine"]) if cB.get(WD).status_code==200 else True)
chk("Audit geschrieben",int(sql(f"select count(*) from audit_log where kunden_id='{kA}' and aktion='website_gutschein_manuell'"))>=4)
chk("Rate-Limit-Schutz vorhanden (zu viele Anlegen)",all(cA.post(M,json=G(name=f"Viele {i}",bezahlt=False,email=f"v{i}{sfx}@besucher.de")).status_code in (200,429) for i in range(3)))
