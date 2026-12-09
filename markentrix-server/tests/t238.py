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
sfx=str(int(time.time())+388)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"
import datetime, json
sfx2=sfx
kA,cA,mA=neuer_kunde("Rabatta"); kB,cB,mB=neuer_kunde("Rabattb")
dom=f"rab{sfx}.de"
sql(f"INSERT INTO websites (kunden_id, domain, art, status) VALUES ('{kA}','{dom}','live','live')")
W=httpx.Client(base_url=B,headers={"Host":dom})
S="/api/kunde/shop"; R=S+"/rabattcodes"
HK={"Origin":"https://"+dom,"User-Agent":"Mozilla/5.0 Test","Content-Type":"application/json"}
def pub(body): return W.post("/siteapi/api/anfrage",headers=HK,content=json.dumps(body).encode())
def pr(body,h=None): return W.post("/siteapi/api/rabatt/pruefen",headers=h or HK,content=json.dumps(body).encode())
cA.put("/api/kunde/website-dienste/mail",json={"aktiv":True,"empfaenger":f"chef@{dom}","betreff":"Neue Anfrage","name":"Shop A"})
cA.put("/api/kunde/website-dienste/paypal",json={"aktiv":True,"waehrung":"EUR","me_link":"https://paypal.me/rabatta"})
sql(f"insert into kunden_module (kunden_id,modul_code,aktiv) values ('{kA}','shop',true) on conflict (kunden_id,modul_code) do update set aktiv=true")
chk("Ohne Modul: Rabattcodes gesperrt",cB.post(R,json={"code":"ABC10","art":"prozent","wert":10}).status_code==403)
cA.put(S+"/einstellungen",json={"aktiv":True,"ref_praefix":"RA","versand_pauschale":4.9,"versandfrei_ab":49,"abholung":True})
cA.post(S+"/farben",json={"name":"Orange","hex":"#e07a2a"})
r=cA.post(S+"/produkte",json={"name":"Kürbis-Trio","preis":2.79,"farben":["orange"],"aktiv":True}); chk("Artikel",r.status_code==200,r.text)
POS=lambda **kw:{**{"id":"kuerbis-trio","name":"Kürbis-Trio","farbe":"orange","text":"","menge":2,"einzelpreis":2.79},**kw}
BE=lambda **kw:{**{"typ":"bestellung","name":"Max Muster","email":f"max{sfx}@besucher.de","telefon":"","einwilligung":"ja","agb":"ja","website":"","lieferart":"versand","adresse":{"strasse":"Musterweg 1","plz":"29227","ort":"Celle","land":"DE"},"zahlungsart":"paypal","positionen":[POS()],"zwischensumme":5.58,"versand":4.90,"summe":10.48,"anmerkung":""},**kw}
# ---- Anlegen und prüfen
C=lambda **kw:{**{"code":"SOMMER10","art":"prozent","wert":10},**kw}
r=cA.post(R,json=C()); chk("Prozent-Code anlegen",r.status_code==200,r.text)
chk("Doppelter Code (andere Schreibweise) abgelehnt",cA.post(R,json=C(code="sommer10")).status_code==409)
chk("Prozent über 100 abgelehnt",cA.post(R,json=C(code="ZUVIEL",wert=150)).status_code==422)
chk("Prozent mit Komma abgelehnt",cA.post(R,json=C(code="KOMMA",wert=12.5)).status_code==422)
chk("Code mit Sonderzeichen abgelehnt",cA.post(R,json=C(code="a;b")).status_code==422)
chk("Zu kurzer Code abgelehnt",cA.post(R,json=C(code="ab")).status_code==422)
chk("Ab nach Bis abgelehnt",cA.post(R,json=C(code="DATUM1",gueltig_von="2030-02-01",gueltig_bis="2030-01-01")).status_code==422)
chk("Kaputtes Datum abgelehnt",cA.post(R,json=C(code="DATUM2",gueltig_von="morgen")).status_code==422)
chk("Betrag 0 abgelehnt",cA.post(R,json=C(code="NULL0",art="betrag",wert=0.001)).status_code==422)
d=cA.get(S).json(); c1=[x for x in d["rabattcodes"] if x["code"]=="SOMMER10"][0]
chk("Code in der Übersicht",c1["art"]=="prozent" and c1["wert"]==10 and c1["eingeloest"]==0 and c1["aktiv"] is True,c1)
chk("Fremder Kunde sieht den Code nicht",all(x["code"]!="SOMMER10" for x in (cB.get(S).json().get("rabattcodes") or [])) if cB.get(S).status_code==200 else True)
p=pr({"code":"sommer10","zwischensumme":5.58}); j=p.json(); chk("Prüfen: gültig, Rabatt 0,56 €",p.status_code==200 and j["gueltig"] is True and j["rabatt"]==0.56 and j["art"]=="prozent" and j["wert"]==10,p.text)
j=pr({"code":"GIBTSNICHT"}).json(); chk("Prüfen: unbekannter Code ungültig",j["gueltig"] is False and "message" in j,j)
# ---- Bestellung mit Prozent-Code
n0=int(sql(f"select eingeloest from shop_rabattcodes where kunden_id='{kA}' and code='SOMMER10'"))
r=pub(BE(rabattcode="Sommer10",summe=9.92)); j=r.json(); chk("Bestellung mit 10 %: Rabatt 0,56 €, Gesamt 9,92 €",r.status_code==200 and j["rabatt"]=={"code":"SOMMER10","abgezogen":0.56} and j["paypalUrl"]=="https://paypal.me/rabatta/9.92EUR",r.text); ref1=j.get("ref")
chk("Bestellung gespeichert mit Rabatt",sql(f"select zwischensumme_cent||'|'||rabatt_cent||'|'||rabatt_code||'|'||versand_cent||'|'||summe_cent from shop_bestellungen where ref='{ref1}'")=="558|56|SOMMER10|490|992")
chk("Einlösung gezählt",int(sql(f"select eingeloest from shop_rabattcodes where kunden_id='{kA}' and code='SOMMER10'"))==n0+1)
r=pub(BE(rabattcode="SOMMER10")); chk("Alte Summe ohne Rabatt bei Code: 422 summe",r.status_code==422 and "summe" in r.json()["errors"],r.text)
r=pub(BE(rabattcode="SOMMER10",summe=9.92,rabatt=0.5)); chk("Falsche Rabatthöhe der Website: 422",r.status_code==422 and "summe" in r.json()["errors"],r.text)
r=pub(BE(rabatt=1,summe=9.48)); chk("Rabatt ohne Code behauptet: 422",r.status_code==422,r.text)
r=pub(BE()); chk("Bestellung ohne Code unverändert 10,48 €",r.status_code==200 and sql(f"select rabatt_cent||'|'||summe_cent from shop_bestellungen where ref='{r.json()['ref']}'")=="0|1048",r.text)
r=pub(BE(rabattcode="UNBEKANNT",summe=9.92)); chk("Unbekannter Code: 422 auf rabattcode",r.status_code==422 and "rabattcode" in r.json()["errors"],r.text)
chk("Mail an Kunden nennt den Rabatt",any("Rabatt SOMMER10" in (text(m) or "") for m in mail_an(f"max{sfx}@besucher.de")))
bid=[b for b in cA.get(S).json()["bestellungen"] if b["ref"]==ref1][0]; chk("Portal zeigt Rabatt an der Bestellung",bid["rabatt_code"]=="SOMMER10" and bid["rabatt"]==0.56 and bid["summe"]==9.92 and bid["zu_zahlen"]==9.92,bid)
# ---- Storno gibt Einlösung zurück
r=cA.put(S+"/bestellungen/"+bid["id"],json={"status":"storniert"}); chk("Stornieren",r.status_code==200,r.text)
chk("Storno gibt Einlösung zurück",int(sql(f"select eingeloest from shop_rabattcodes where kunden_id='{kA}' and code='SOMMER10'"))==n0)
r=cA.put(S+"/bestellungen/"+bid["id"],json={"status":"storniert"}); chk("Zweites Storno zählt nicht doppelt",int(sql(f"select eingeloest from shop_rabattcodes where kunden_id='{kA}' and code='SOMMER10'"))==n0)
# ---- Festbetrag, nie über den Warenwert
cA.post(R,json=C(code="FIVE",art="betrag",wert=5)); cA.post(R,json=C(code="TEN",art="betrag",wert=10))
r=pub(BE(rabattcode="FIVE",summe=5.48)); chk("5 € Rabatt: Gesamt 5,48 €",r.status_code==200 and r.json()["rabatt"]["abgezogen"]==5.0,r.text)
r=pub(BE(rabattcode="TEN",summe=4.90)); chk("10 € Rabatt auf 5,58 €: höchstens Warenwert, Versand bleibt",r.status_code==200 and r.json()["rabatt"]["abgezogen"]==5.58 and r.json()["paypalUrl"].endswith("/4.90EUR"),r.text)
# ---- Mindestbestellwert
cA.post(R,json=C(code="MIN20",mindest=20))
r=pub(BE(rabattcode="MIN20",summe=9.92)); chk("Mindestbestellwert nicht erreicht: 422 mit Text",r.status_code==422 and "20,00" in r.json()["errors"]["rabattcode"],r.text)
j=pr({"code":"MIN20","zwischensumme":5.58}).json(); chk("Prüfen zeigt Mindestwert",j["gueltig"] is False and "20,00" in j["message"],j)
r=pub(BE(positionen=[POS(menge=8)],rabattcode="MIN20",zwischensumme=22.32,summe=24.99+0,versand=4.90)); 
chk("Warenwert 22,32 € erreicht den Mindestwert",r.status_code==200 and r.json()["rabatt"]["abgezogen"]==2.23,r.text)
# ---- Versandfrei-Schwelle zählt nach dem Rabatt
cA.post(R,json=C(code="HALB",wert=20))
r=pub(BE(positionen=[POS(menge=18)],rabattcode="HALB",zwischensumme=50.22,versand=4.90,summe=45.08)); chk("50,22 € minus 20 % = 40,18 € liegt unter 49 €: Versand 4,90 €",r.status_code==200 and sql(f"select versand_cent||'|'||summe_cent from shop_bestellungen where ref='{r.json()['ref']}'")=="490|4508",r.text)
# ---- Einlösungslimit
cA.post(R,json=C(code="EINMAL",max_einloesungen=1))
r=pub(BE(rabattcode="EINMAL",summe=9.92)); chk("Erste Einlösung",r.status_code==200,r.text)
r=pub(BE(rabattcode="EINMAL",summe=9.92)); chk("Limit erreicht: 422",r.status_code==422 and "rabattcode" in r.json()["errors"],r.text)
# ---- Zeitraum und Aus
cA.post(R,json=C(code="ALT",gueltig_bis="2020-01-01")); cA.post(R,json=C(code="SPAETER",gueltig_von="2099-01-01")); cA.post(R,json=C(code="AUS",aktiv=False))
for c in ("ALT","SPAETER","AUS"):
    r=pub(BE(rabattcode=c,summe=9.92)); chk(f"{c}: nicht einlösbar",r.status_code==422 and "rabattcode" in r.json()["errors"],r.text)
cA.post(R,json=C(code="HEUTE",gueltig_von=str(datetime.date.today()),gueltig_bis=str(datetime.date.today())))
chk("Letzter Gültigkeitstag zählt noch",pr({"code":"HEUTE"}).json()["gueltig"] is True)
# ---- Ändern, Löschen, Fremdzugriff
cid=[x for x in cA.get(S).json()["rabattcodes"] if x["code"]=="AUS"][0]["id"]
r=cA.put(R+"/"+cid,json=C(code="AUS",aktiv=True)); chk("Code wieder einschalten",r.status_code==200 and pr({"code":"AUS"}).json()["gueltig"] is True,r.text)
chk("Fremder Kunde ändert nichts",cB.put(R+"/"+cid,json=C(code="AUS")).status_code in (403,404))
r=cA.delete(R+"/"+cid); chk("Code löschen",r.status_code==200 and cA.delete(R+"/"+cid).status_code==404)
chk("Gelöschter Code ungültig",pr({"code":"AUS"}).json()["gueltig"] is False)
chk("Ohne CSRF-Kopf abgelehnt",httpx.Client(base_url=B).post(R,json=C(code="NOCSRF")).status_code in (401,403))
# ---- anderer Shop kennt den Code nicht, Begrenzung
sql(f"INSERT INTO websites (kunden_id, domain, art, status) VALUES ('{kB}','b{dom}','live','live')")
sql(f"insert into kunden_module (kunden_id,modul_code,aktiv) values ('{kB}','shop',true) on conflict (kunden_id,modul_code) do update set aktiv=true")
cB.put(S+"/einstellungen",json={"aktiv":True})
WB=httpx.Client(base_url=B,headers={"Host":"b"+dom}); HB={"Origin":"https://b"+dom,"User-Agent":"Mozilla/5.0 Test","Content-Type":"application/json"}
chk("Fremder Shop kennt den Code nicht",WB.post("/siteapi/api/rabatt/pruefen",headers=HB,content=json.dumps({"code":"SOMMER10"}).encode()).json().get("gueltig") is False)
st=[pr({"code":"RATE"+str(i)}).status_code for i in range(12)]; chk("Durchprobieren wird begrenzt (429)",429 in st,st)
chk("Audit geschrieben",int(sql(f"select count(*) from audit_log where kunden_id='{kA}' and aktion like 'shop_rabattcode%'"))>=5)
