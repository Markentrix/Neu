"""Nachprüfung 2, Befund 5: Shop-Rechnung mit vollständigem Ausstellungsstand, Altbestand gekennzeichnet, Stornobeleg."""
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
sfx=str(int(time.time())+3360)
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
import subprocess as sp, tempfile, os
def ptext(b):
    f=tempfile.NamedTemporaryFile(suffix=".pdf",delete=False); f.write(b); f.close()
    t=sp.run(["pdftotext","-layout",f.name,"-"],capture_output=True,text=True).stdout; os.unlink(f.name); return t
HAVE=bool(sp.run(["which","pdftotext"],capture_output=True,text=True).stdout.strip())
cA.put(S+"/einstellungen",json={"aktiv":True,"ref_praefix":"SE","versand_pauschale":4.9,"versandfrei_ab":49,"abholung":True})
cA.put(S+"/rechnung-einstellungen",json={"re_aktiv":True,"re_praefix":"RE","re_steuernr":"12/345/67890","re_kleinunternehmer":False,"re_mwst":19,"re_zahlungsziel_tage":14,"re_bank":"IBAN ALT"})
def neu(name="Max Muster"):
    r=pub(BE(name=name,summe=5.58+4.9)); assert r.status_code==200,r.text
    return sql(f"select id from shop_bestellungen where ref='{r.json()['ref']}'")
b1=neu()
chk("Rechnung ausgestellt",cA.post(S+f"/bestellungen/{b1}/rechnung").status_code==200)
stand=json.loads(sql(f"select rechnung_stand from shop_bestellungen where id='{b1}'"))
chk("Stand Version 2 enthält Bestellung, Empfänger, Beträge, Positionen und Betrieb",stand.get("version")==2 and stand["bestellung"]["name"]=="Max Muster" and stand["bestellung"]["summe_cent"]==1048 and len(stand["positionen"])==1 and stand["betrieb"]["ort"]=="Celle" and stand["einstellungen"]["re_bank"]=="IBAN ALT",stand)
p1=cA.get(S+f"/bestellungen/{b1}/rechnung.pdf"); t1=ptext(p1.content) if HAVE else ""
# nachträgliche Änderungen an allem, was das PDF zeigt
sql(f"update shop_bestellungen set name='Erika Änderung', summe_cent=99999, zwischensumme_cent=99999, versand_cent=1, email='neu@x.de', adresse=jsonb_build_object('strasse','Neuweg 1','plz','10115','ort','Berlin','land','DE') where id='{b1}'")
chk("Änderung an der Bestellung wurde wirklich geschrieben",sql(f"select name from shop_bestellungen where id='{b1}'")=="Erika Änderung")
sql(f"update shop_positionen set name='Geänderter Artikel', einzelpreis_cent=77777, menge=9 where bestellung_id='{b1}'")
sql(f"update kunden set ort='Anderswo', firma='Umbenannt GmbH' where id='{kA}'")
cA.put(S+"/rechnung-einstellungen",json={"re_aktiv":True,"re_praefix":"RE","re_steuernr":"99/999/99999","re_kleinunternehmer":True,"re_mwst":7,"re_zahlungsziel_tage":30,"re_bank":"IBAN NEU"})
p2=cA.get(S+f"/bestellungen/{b1}/rechnung.pdf"); t2=ptext(p2.content) if HAVE else ""
if HAVE:
    chk("Änderung von Stammdaten, Einstellungen, Bestellung und Positionen ändert die ausgestellte Rechnung nicht",t1==t2 and "Max Muster" in t2 and "Celle" in t2 and "Anderswo" not in t2 and "Geänderter" not in t2 and "Berlin" not in t2 and "999,99" not in t2,t2[:500])
else: chk("PDF-Vergleich (Bytegröße, pdftotext fehlt)",abs(len(p1.content)-len(p2.content))<60)
# Versand: gleicher Stand wie Download
sql("truncate table pg_temp.dummy") if False else None
m0=len(mails()); r=cA.post(S+f"/bestellungen/{b1}/rechnung-senden"); chk("Versand ok",r.status_code==200,r.text)
time.sleep(1.5)
neue=[m for m in mails()[m0:] if "neu@x.de" in str(m["To"])]
anh=[p for m in neue for p in m.walk() if p.get_filename()]
chk("Versendete Rechnung hat denselben Stand wie der Download",len(anh)==1 and (not HAVE or ptext(anh[0].get_payload(decode=True))==t1),len(anh))
# Altbestand: ohne Stand
b2=neu("Alt Kunde"); cA.post(S+f"/bestellungen/{b2}/rechnung"); sql(f"update shop_bestellungen set rechnung_stand=null where id='{b2}'")
lst=cA.get(S).json()
bl=[x for x in (lst.get("bestellungen") or []) if x["id"]==b2]
chk("Altbestand ohne Stand ist in der Übersicht gekennzeichnet",bool(bl) and bl[0]["rechnung_altbestand"] is True and bl[0]["rechnung_nummer"],bl[:1])
pa=cA.get(S+f"/bestellungen/{b2}/rechnung.pdf"); ta=ptext(pa.content) if HAVE else ""
chk("Altbestand-PDF trägt den Hinweis und wird nicht still als Original ausgegeben",pa.status_code==200 and (not HAVE or "nicht als Original nachweisbar" in ta.replace("\n"," ")),ta[-400:])
chk("Altbestand wird beim Abruf nicht nachträglich festgeschrieben",sql(f"select rechnung_stand is null from shop_bestellungen where id='{b2}'")=="t")
bn=[x for x in (lst.get("bestellungen") or []) if x["id"]==b1]
chk("Neue Rechnung ist nicht als Altbestand gekennzeichnet",bool(bn) and bn[0]["rechnung_altbestand"] is False,bn[:1])
# Storno
chk("Stornobeleg vor Storno nicht möglich (409)",cA.post(S+f"/bestellungen/{b1}/stornobeleg").status_code==409)
r=cA.put(S+f"/bestellungen/{b1}",json={"status":"storniert","sendungsnummer":"","abholtermin":"","notiz":"","mail":False}); chk("Storno",r.status_code==200,r.text)
chk("Rechnung bleibt nach Storno unverändert abrufbar",cA.get(S+f"/bestellungen/{b1}/rechnung.pdf").status_code==200 and sql(f"select rechnung_nummer is not null and rechnung_stand is not null from shop_bestellungen where id='{b1}'")=="t")
s1=cA.post(S+f"/bestellungen/{b1}/stornobeleg"); chk("Stornobeleg erstellt",s1.status_code==200 and s1.json()["nummer"].startswith("ST-"),s1.text)
s2=cA.post(S+f"/bestellungen/{b1}/stornobeleg"); chk("Zweiter Aufruf liefert dieselbe Nummer (einmalig)",s2.json()["nummer"]==s1.json()["nummer"])
rn=sql(f"select rechnung_nummer from shop_bestellungen where id='{b1}'")
sp1=cA.get(S+f"/bestellungen/{b1}/stornobeleg.pdf"); ts=ptext(sp1.content) if HAVE else ""
chk("Stornobeleg verweist eindeutig auf die Rechnung, zeigt negative Beträge und den Steuerhinweis als offen",sp1.status_code==200 and (not HAVE or (rn in ts and s1.json()["nummer"] in ts and "-10,48" in ts and "Steuerberatung" in ts and "Max Muster" in ts)),ts[:600])
chk("Stornobeleg ändert die Rechnung nicht",ptext(cA.get(S+f"/bestellungen/{b1}/rechnung.pdf").content)==t1 if HAVE else True)
chk("Rechnung einer stornierten Bestellung wird nicht versendet",cA.post(S+f"/bestellungen/{b1}/rechnung-senden").status_code==409)
# Stornobeleg bleibt nach späteren Änderungen gleich
sql(f"update shop_bestellungen set name='Nochmal anders' where id='{b1}'")
chk("Stornobeleg nach späterer Änderung unverändert",ptext(cA.get(S+f"/bestellungen/{b1}/stornobeleg.pdf").content)==ts if HAVE else True)
# Mandanten: fremder Kunde sieht nichts
chk("Fremder Kunde: Stornobeleg/Rechnung 404",cB.get(S+f"/bestellungen/{b1}/stornobeleg.pdf").status_code in (403,404) and cB.post(S+f"/bestellungen/{b1}/stornobeleg").status_code in (403,404))
# Nummernkreis je Jahr
b3=neu("Dritter"); cA.post(S+f"/bestellungen/{b3}/rechnung"); cA.put(S+f"/bestellungen/{b3}",json={"status":"storniert","sendungsnummer":"","abholtermin":"","notiz":"","mail":False})
s3=cA.post(S+f"/bestellungen/{b3}/stornobeleg"); chk("Fortlaufende Stornonummer",int(s3.json()["nummer"].split("-")[-1])==int(s1.json()["nummer"].split("-")[-1])+1,s3.text)
b4=neu("Ohne Rechnung"); cA.put(S+f"/bestellungen/{b4}",json={"status":"storniert","sendungsnummer":"","abholtermin":"","notiz":"","mail":False})
chk("Ohne Rechnung kein Stornobeleg",cA.post(S+f"/bestellungen/{b4}/stornobeleg").status_code in (404,409))
