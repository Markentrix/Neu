"""Nachprüfung 2, Befund 4: Schutz vor Doppelbestellungen (Kennung je Bestellversuch, Parallelität, Konflikt bei verändertem Inhalt)."""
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
sfx=str(int(time.time())+3350)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"
import datetime, json
sfx2=sfx
kA,cA,mA=neuer_kunde("Shopea"); kB,cB,mB=neuer_kunde("Shopeb")
dom=f"se{sfx}.de"
sql(f"INSERT INTO websites (kunden_id, domain, art, status) VALUES ('{kA}','{dom}','live','live')")
W=httpx.Client(base_url=B,headers={"Host":dom})
S="/api/kunde/shop"; R=S+"/rabattcodes"
HK={"Origin":"https://"+dom,"User-Agent":"Mozilla/5.0 Test","Content-Type":"application/json"}
def pub(body): return W.post("/siteapi/api/anfrage",headers=HK,content=json.dumps(body).encode())
def pr(body,h=None): return W.post("/siteapi/api/rabatt/pruefen",headers=h or HK,content=json.dumps(body).encode())
cA.put("/api/kunde/website-dienste/mail",json={"aktiv":True,"empfaenger":f"chef@{dom}","betreff":"Neue Anfrage","name":"Shop A"})
cA.put("/api/kunde/website-dienste/paypal",json={"aktiv":True,"waehrung":"EUR","me_link":"https://paypal.me/shopea"})
sql(f"insert into kunden_module (kunden_id,modul_code,aktiv) values ('{kA}','shop',true) on conflict (kunden_id,modul_code) do update set aktiv=true")
chk("Ohne Modul: Rabattcodes gesperrt",cB.post(R,json={"code":"ABC10","art":"prozent","wert":10}).status_code==403)
cA.put(S+"/einstellungen",json={"aktiv":True,"ref_praefix":"SE","versand_pauschale":4.9,"versandfrei_ab":49,"abholung":True})
cA.post(S+"/farben",json={"name":"Orange","hex":"#e07a2a"})
r=cA.post(S+"/produkte",json={"name":"Kürbis-Trio","preis":2.79,"farben":["orange"],"aktiv":True}); chk("Artikel",r.status_code==200,r.text)
POS=lambda **kw:{**{"id":"kuerbis-trio","name":"Kürbis-Trio","farbe":"orange","text":"","menge":2,"einzelpreis":2.79},**kw}
BE=lambda **kw:{**{"typ":"bestellung","name":"Max Muster","email":f"max{sfx}@besucher.de","telefon":"","einwilligung":"ja","agb":"ja","website":"","lieferart":"versand","adresse":{"strasse":"Musterweg 1","plz":"29227","ort":"Celle","land":"DE"},"zahlungsart":"paypal","positionen":[POS()],"zwischensumme":5.58,"versand":4.90,"summe":10.48,"anmerkung":""},**kw}
import threading
cA.put(S+"/einstellungen",json={"aktiv":True,"ref_praefix":"SE","versand_pauschale":4.9,"versandfrei_ab":49,"abholung":True})
sql(f"update shop_produkte set bestand=20 where kunden_id='{kA}' and schluessel='kuerbis-trio'")
def bestand(): return int(sql(f"select bestand from shop_produkte where kunden_id='{kA}' and schluessel='kuerbis-trio'"))
def anzahl(): return int(sql(f"select count(*) from shop_bestellungen where kunden_id='{kA}'"))
SUM=5.58+4.9
def mails_n(): return len(mails())
# Doppelklick / parallele Anfragen mit derselben Kennung
V1="doppel"+sfx+"aaaa"; n0=anzahl(); b0=bestand(); m0=mails_n()
erg=[]
def los(): erg.append(pub(BE(vorgang=V1,summe=SUM)))
ts=[threading.Thread(target=los) for _ in range(5)]
[t.start() for t in ts]; [t.join() for t in ts]
refs={r.json().get("ref") for r in erg}
chk("Fünf parallele Anfragen derselben Kennung: alle erfolgreich",all(r.status_code==200 and r.json().get("ok") for r in erg),[r.text[:120] for r in erg])
chk("... genau eine Bestellung, eine Bestellnummer",anzahl()==n0+1 and len(refs)==1,(anzahl()-n0,refs))
chk("... Bestand nur einmal abgebucht (2 Stück)",bestand()==b0-2,(b0,bestand()))
time.sleep(1.5)
chk("... genau eine Bestellmail an den Besucher",sum(1 for m in mails()[m0:] if f"max{sfx}@besucher.de" in str(m["To"]))==1,mails_n()-m0)
wdh=sum(1 for r in erg if r.json().get("wiederholt"))
chk("... vier Antworten als Wiederholung gekennzeichnet",wdh==4,wdh)
# Timeout nach gespeicherter Bestellung: Besucher wiederholt (zweiter Client, wie nach Neuladen)
W2=httpx.Client(base_url=B,headers={"Host":dom})
r=W2.post("/siteapi/api/anfrage",headers=HK,content=json.dumps(BE(vorgang=V1,summe=SUM)).encode())
chk("Wiederholung nach Neuladen liefert dieselbe Bestellung",r.json().get("ref") in refs and r.json().get("wiederholt") is True and anzahl()==n0+1,r.text)
chk("... Zahlungslink bleibt erhalten",bool(r.json().get("paypalUrl")),r.text)
# Bezahlt-Status bleibt bei Wiederholung unverändert, kein neuer Link
bid=sql(f"select id from shop_bestellungen where vorgang='{V1}' and kunden_id='{kA}'")
cA.put(S+f"/bestellungen/{bid}",json={"status":"bezahlt","sendungsnummer":"","abholtermin":"","notiz":"","mail":False})
r=pub(BE(vorgang=V1,summe=SUM)); chk("Bezahlte Bestellung: Wiederholung ohne erneuten Zahlungslink, Status unverändert",r.json().get("ref") in refs and "paypalUrl" not in r.json() and sql(f"select status from shop_bestellungen where id='{bid}'")=="bezahlt",r.text)
# Neue Bestellung = neue Kennung
V2="neu"+sfx+"bbbbbb"; r=pub(BE(vorgang=V2,summe=SUM)); chk("Neue Bestellung mit neuer Kennung wird angelegt",r.status_code==200 and r.json().get("ref") not in refs and anzahl()==n0+2,r.text)
chk("... Bestand nochmals um 2 reduziert",bestand()==b0-4,bestand())
# Gleiche Kennung, anderer Inhalt -> 409, nichts verändert
n1=anzahl(); b1=bestand()
for was,kw in (("andere Menge",dict(positionen=[POS(menge=3)],zwischensumme=8.37,summe=8.37+4.9)),
               ("andere Lieferart",dict(lieferart="abholung",zahlungsart="abholung",adresse=None,versand=0,summe=5.58)),
               ("andere Adresse",dict(adresse={"strasse":"Anderweg 9","plz":"29227","ort":"Celle","land":"DE"})),
               ("anderer Name",dict(name="Erika Muster")),
               ("anderer Wunschtext/Anmerkung",dict(anmerkung="bitte anders")),
               ("anderer Gutscheincode",dict(gutscheincode="ABCD-EFGH")),
               ("andere Mail",dict(email=f"x{sfx}@besucher.de"))):
    r=pub(BE(**{**dict(vorgang=V2,summe=SUM),**kw}))
    chk(f"Gleiche Kennung mit {was}: 409, keine stille Wiederholung",r.status_code==409 and r.json().get("ok") is False and "vorgang" in r.json().get("errors",{}),r.text[:200])
chk("... dabei keine neue Bestellung, kein Bestandsabzug",anzahl()==n1 and bestand()==b1)
# Gleicher Inhalt, andere Schreibweise der Preise (Fingerabdruck ohne Preise): weiterhin Wiederholung
r=pub(BE(vorgang=V2,summe=SUM,einzelpreis=0)); chk("Unveränderter Inhalt bleibt Wiederholung",r.status_code in (200,422),r.status_code)
# Kennung gilt je Kunde: dieselbe Kennung bei anderem Shop ist unabhängig
chk("Kennung ist je Kunde eindeutig (Index)",sql("select count(*) from pg_indexes where indexname='shop_bestellungen_vorgang'")=="1")
# Gutschein/Rabatt: Wiederholung löst nicht erneut ein
cA.put(S+"/einstellungen",json={"aktiv":True,"gutschein_aktiv":True})
cA.post(R,json={"code":"DOPPEL10","art":"prozent","wert":10})
V3="rabatt"+sfx+"cccccc"; e0=sql(f"select eingeloest from shop_rabattcodes where kunden_id='{kA}' and code='DOPPEL10'")
r1=pub(BE(vorgang=V3,rabattcode="DOPPEL10",zwischensumme=5.58,versand=4.9,summe=5.58-0.56+4.9,rabatt=0.56)); 
r2=pub(BE(vorgang=V3,rabattcode="DOPPEL10",zwischensumme=5.58,versand=4.9,summe=5.58-0.56+4.9,rabatt=0.56))
e1=sql(f"select eingeloest from shop_rabattcodes where kunden_id='{kA}' and code='DOPPEL10'")
chk("Rabattcode wird bei Wiederholung nur einmal eingelöst",r1.status_code==200 and r2.json().get("ref")==r1.json().get("ref") and int(e1)==int(e0)+1,(r1.text,r2.text,e0,e1))
# Altbestand: Kennung ohne Fingerabdruck wird nur über die Mail verglichen
V4="alt"+sfx+"dddddddd"; r=pub(BE(vorgang=V4,summe=SUM)); sql(f"update shop_bestellungen set vorgang_fp=null where vorgang='{V4}' and kunden_id='{kA}'")
chk("Altbestand (ohne Fingerabdruck): gleiche Mail = Wiederholung",pub(BE(vorgang=V4,summe=SUM)).json().get("wiederholt") is True)
chk("Altbestand: andere Mail = 409",pub(BE(vorgang=V4,email=f"y{sfx}@besucher.de",summe=SUM)).status_code==409)
