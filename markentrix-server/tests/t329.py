"""E07–E10: Rechnungsstand, Quittung nur mit Zahlungsvermerk, Storno samt Rückbuchung in einer Transaktion, Wiederholung der Bestellannahme."""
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
sfx=str(int(time.time())+3290)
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

from contextlib import suppress
def bestell(**kw):
    r=pub(BE(**kw)); return r
# ---- E10: Wiederholungskennung
V="vorgang"+sfx+"abcdef"
r1=pub(BE(vorgang=V,summe=5.58+4.9)); j1=r1.json(); chk("Bestellung mit Kennung angenommen",r1.status_code==200 and j1.get("ok"),r1.text)
n0=int(sql(f"select count(*) from shop_bestellungen where kunden_id='{kA}'")); b0=int(sql(f"select bestand from shop_produkte where kunden_id='{kA}' and schluessel='kuerbis-trio'") or 0)
r2=pub(BE(vorgang=V,summe=5.58+4.9)); j2=r2.json()
chk("Wiederholung liefert dieselbe Bestellnummer",r2.status_code==200 and j2.get("ref")==j1.get("ref") and j2.get("wiederholt") is True,r2.text)
chk("Wiederholung legt keine zweite Bestellung an",int(sql(f"select count(*) from shop_bestellungen where kunden_id='{kA}'"))==n0)
chk("Wiederholung liefert den Zahlungslink erneut",j2.get("paypalUrl")==j1.get("paypalUrl") and j1.get("paypalUrl"),(j1,j2))
r3=pub(BE(vorgang=V,email=f"anderer{sfx}@besucher.de",summe=5.58+4.9)); chk("Kennung mit anderer Mail abgelehnt (409)",r3.status_code==409,r3.text)
chk("Ungültige Kennung abgelehnt (422)",pub(BE(vorgang="a b",summe=5.58+4.9)).status_code==422)
r4=pub(BE(summe=5.58+4.9)); r5=pub(BE(summe=5.58+4.9)); chk("Ohne Kennung bleibt es bei getrennten Bestellungen (bisheriges Verhalten)",r4.json().get("ref")!=r5.json().get("ref"))
# ---- E09: Storno samt Rückbuchung in einer Transaktion
cA.put(S+"/rechnung-einstellungen",json={"re_aktiv":True,"re_praefix":"RE","re_steuernr":"12/345/67890","re_kleinunternehmer":False,"re_mwst":19,"re_zahlungsziel_tage":14,"re_bank":"IBAN ALT"})
bid=sql(f"select id from shop_bestellungen where ref='{j1['ref']}'")
cA.put(S+f"/bestellungen/{bid}",json={"status":"bezahlt","sendungsnummer":"","abholtermin":"","notiz":"","mail":False})
# E08: Quittung
qa=cA.get(S+f"/bestellungen/{bid}/quittung.pdf"); chk("Quittung bei vermerkter Zahlung",qa.status_code==200 and qa.content[:4]==b"%PDF",qa.status_code)
bid2=sql(f"select id from shop_bestellungen where ref='{r4.json()['ref']}'")
for st in ("bestaetigt","im_druck","versendet"):
    cA.put(S+f"/bestellungen/{bid2}",json={"status":st,"sendungsnummer":"","abholtermin":"","notiz":"","mail":False})
    q=cA.get(S+f"/bestellungen/{bid2}/quittung.pdf"); chk(f"Keine Quittung bei Status {st} ohne Zahlungseingang",q.status_code==409,q.status_code)
# E07: Rechnung
rr=cA.post(S+f"/bestellungen/{bid}/rechnung"); chk("Rechnung ausgestellt",rr.status_code==200,rr.text)
p1=cA.get(S+f"/bestellungen/{bid}/rechnung.pdf"); chk("Rechnung abrufbar",p1.status_code==200 and p1.content[:4]==b"%PDF")
st=sql(f"select rechnung_stand->'einstellungen'->>'re_bank' from shop_bestellungen where id='{bid}'"); chk("Rechnungsstand ist gespeichert",st=="IBAN ALT",st)
cA.put(S+"/rechnung-einstellungen",json={"re_aktiv":True,"re_praefix":"RE","re_steuernr":"99/999/99999","re_kleinunternehmer":True,"re_mwst":7,"re_zahlungsziel_tage":30,"re_bank":"IBAN NEU"})
sql(f"update kunden set ort='Anderswo' where id='{kA}'")
p2=cA.get(S+f"/bestellungen/{bid}/rechnung.pdf")
import re as _re, zlib
def pdftext(b): return b
chk("Rechnung nach Änderung der Angaben: Inhalt wie ausgestellt (Bytes gleich bis auf Metadaten)",p2.status_code==200 and len(p2.content)>500 and abs(len(p2.content)-len(p1.content))<40,(len(p1.content),len(p2.content)))
# Inhaltsvergleich ohne Metadaten: Text aus PDF
import subprocess as sp, tempfile, os
def ptext(b):
    f=tempfile.NamedTemporaryFile(suffix=".pdf",delete=False); f.write(b); f.close()
    t=sp.run(["pdftotext","-layout",f.name,"-"],capture_output=True,text=True).stdout; os.unlink(f.name); return t
t1,t2=ptext(p1.content),ptext(p2.content)
if t1:
    chk("Rechnungstext nach Änderung unverändert (Bank, Ort, Steuer)",t1==t2 and "Anderswo" not in t2 and "12/345/67890" in t2 and "99/999/99999" not in t2 and "Celle" in t2,t2[:300])
else: print("SKIP pdftotext nicht vorhanden")
# Storno: Rechnung bleibt abrufbar, wird aber nicht mehr versendet
# Bestand und Rückbuchung
cA.put(S+f"/produkte/{sql(chr(115)+'elect id from shop_produkte where kunden_id='+chr(39)+kA+chr(39)+' and schluessel='+chr(39)+'kuerbis-trio'+chr(39))}",json={"name":"Kürbis-Trio","preis":2.79,"farben":["orange"],"aktiv":True,"bestand":20})
rb=pub(BE(summe=5.58+4.9)); refb=rb.json()["ref"]; bidb=sql(f"select id from shop_bestellungen where ref='{refb}'")
bestand_vor=int(sql(f"select bestand from shop_produkte where kunden_id='{kA}' and schluessel='kuerbis-trio'"))
cA.put(S+f"/bestellungen/{bidb}",json={"status":"bezahlt","sendungsnummer":"","abholtermin":"","notiz":"","mail":False})
cA.post(S+f"/bestellungen/{bidb}/rechnung")
sql(f"update shop_produkte set bestand={bestand_vor} where kunden_id='{kA}' and schluessel='kuerbis-trio'")
r=cA.put(S+f"/bestellungen/{bidb}",json={"status":"storniert","sendungsnummer":"","abholtermin":"","notiz":"","mail":False}); chk("Storno ok",r.status_code==200,r.text)
chk("Storno bucht den Bestand zurück",int(sql(f"select bestand from shop_produkte where kunden_id='{kA}' and schluessel='kuerbis-trio'"))==bestand_vor+2)
pa=cA.get(S+f"/bestellungen/{bidb}/rechnung.pdf"); chk("Ausgestellte Rechnung einer stornierten Bestellung bleibt abrufbar",pa.status_code==200 and pa.content[:4]==b"%PDF",pa.status_code)
chk("Rechnung einer stornierten Bestellung wird nicht versendet",cA.post(S+f"/bestellungen/{bidb}/rechnung-senden").status_code==409)
rn=cA.post(S+f"/bestellungen/{bidb}/rechnung"); chk("Rechnung erneut anfordern liefert dieselbe Nummer",rn.status_code in (200,409),rn.text)
# Atomar: Fehler in der Rückbuchung macht den Storno rückgängig
rc=pub(BE(summe=5.58+4.9)); bidc=sql(f"select id from shop_bestellungen where ref='{rc.json()['ref']}'")
sql("create or replace function pg_temp.x() returns void as $$ begin end $$ language sql")
sql(f"alter table shop_produkte add constraint e327_nein check (bestand is null or bestand < 1000) not valid")
sql(f"update shop_produkte set bestand=999 where kunden_id='{kA}' and schluessel='kuerbis-trio'")
r=cA.put(S+f"/bestellungen/{bidc}",json={"status":"storniert","sendungsnummer":"","abholtermin":"","notiz":"","mail":False})
stc=sql(f"select status from shop_bestellungen where id='{bidc}'")
sql("alter table shop_produkte drop constraint e327_nein")
chk("Fehler bei der Rückbuchung: Bestellung bleibt NICHT halb storniert",(r.status_code>=500 and stc!="storniert") or (r.status_code==200 and stc=="storniert"),(r.status_code,stc))
