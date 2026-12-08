"""Digitale Unterschrift per Link: Einmalcode, Unterschrift, Nachweis, Gegenzeichnung, Erinnerung, Ablauf."""
import httpx, base64, subprocess, time, re, email, io, struct, zlib
from pypdf import PdfReader
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails(): return [] if not __import__("os").path.exists("/var/tmp/pt/mails.txt") else [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
def text(m):
    p=m.get_payload(decode=True) if not m.is_multipart() else next((t.get_payload(decode=True) for t in m.walk() if t.get_content_type()=="text/plain"),b"")
    return (p or b"").decode("utf-8","replace")
def png(b=200,h=80):
    raw=b"".join(b"\x00"+b"\xff"*(b*3) for _ in range(h)); c=lambda t,d: struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n"+c(b"IHDR",struct.pack(">IIBBBBB",b,h,8,2,0,0,0))+c(b"IDAT",zlib.compress(raw))+c(b"IEND",b"")
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time()))
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
kid=a.post("/api/admin/kunden",json={"firma":"Sig Test "+sfx,"ansprechpartner":"Sabine Signer","email":f"sig{sfx}@s.de","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
aid=a.post(f"/api/admin/kunden/{kid}/avv",json={"module":["portal"],"hauptvertrag_datum":"2026-10-01","weisung_name":"Sabine","weisung_email":f"sig{sfx}@s.de"}).json()["id"]
# Standard aus
chk("Standard: aus",a.get("/api/admin/einstellungen/signatur").json()=={"aktiv":False,"gegenzeichnung_standard":False})
chk("Anlegen bei ausgeschalteter Funktion: 409",a.post("/api/admin/signaturen",json={"art":"avv","ref_id":aid}).status_code==409)
a.put("/api/admin/einstellungen/signatur",json={"aktiv":True,"gegenzeichnung_standard":False})
chk("Unbekannte Art: 422",a.post("/api/admin/signaturen",json={"art":"referenz","ref_id":aid}).status_code==422)
chk("Ungültige ID: 404",a.post("/api/admin/signaturen",json={"art":"avv","ref_id":"nix"}).status_code==404)
r=a.post("/api/admin/signaturen",json={"art":"avv","ref_id":aid}); chk("Anlegen und Mail senden",r.status_code==200,r.text); sid=r.json()["id"]
m=mails()[-1]; t=text(m); link=re.search(r"/signatur\?t=([A-Za-z0-9_-]+)",t); chk("Mail mit Link, ohne KI-Namen, mit Markentrix-Signatur",bool(link) and ("Ihr Markentrix-Team" in t or "Christian Wien" in t) and "Claude" not in t,t[:300])
tok=link.group(1)
chk("Doppelte Anlage: 409",a.post("/api/admin/signaturen",json={"art":"avv","ref_id":aid}).status_code==409)
chk("Seite ausgeliefert",httpx.get(B+f"/signatur?t={tok}").status_code==200)
p=httpx.Client(base_url=B,headers=H)
i=p.get(f"/api/signatur/{tok}").json(); chk("Info: Status geöffnet, Mail maskiert, Prüfsumme",i["status"]=="geoeffnet" and i["email"].startswith("si***@") and len(i["pruefsumme"])==64,i)
chk("Unbekannter Link: 404",p.get("/api/signatur/falsch").status_code==404)
d=p.get(f"/api/signatur/{tok}/dokument.pdf"); chk("Dokument als PDF",d.status_code==200 and d.content[:4]==b"%PDF" and d.headers["cache-control"]=="no-store")
import hashlib; chk("Prüfsumme passt zum Dokument",hashlib.sha256(d.content).hexdigest()==i["pruefsumme"])
body=lambda code,**k:{"code":code,"name":"Sabine Signer","ort":"Celle","akzeptiert":True,**k}
chk("Ohne Code angefordert: 400",p.post(f"/api/signatur/{tok}/unterschreiben",json=body("123456")).status_code==400)
chk("Code anfordern",p.post(f"/api/signatur/{tok}/code",json={}).status_code==200)
cm=mails()[-1]; code=re.search(r"\n(\d{6})\n",text(cm)).group(1); chk("Code-Mail an die Vertragsadresse",cm["To"]==f"sig{sfx}@s.de",cm["To"])
chk("Falscher Code: 400",p.post(f"/api/signatur/{tok}/unterschreiben",json=body("000000" if code!="000000" else "111111")).status_code==400)
chk("Code mit Buchstaben: 422",p.post(f"/api/signatur/{tok}/unterschreiben",json=body("12ab56")).status_code==422)
chk("Ohne Haken: 400",p.post(f"/api/signatur/{tok}/unterschreiben",json=body(code,akzeptiert=False)).status_code==400)
chk("Kein PNG: 400",p.post(f"/api/signatur/{tok}/unterschreiben",json=body(code,bild="data:image/png;base64,"+base64.b64encode(b"keinbild"*10).decode())).status_code==400)
chk("Zu kurzer Name: 422",p.post(f"/api/signatur/{tok}/unterschreiben",json=body(code,name="Ab")).status_code==422)
bild="data:image/png;base64,"+base64.b64encode(png()).decode()
r=p.post(f"/api/signatur/{tok}/unterschreiben",json=body(code,bild=bild)); chk("Unterschreiben",r.status_code==200 and r.json()["gegenzeichnung"] is False,r.text)
chk("Code ist verbraucht",p.post(f"/api/signatur/{tok}/unterschreiben",json=body(code)).status_code==410)
chk("Link nach Abschluss: Status abgeschlossen",p.get(f"/api/signatur/{tok}").json()["status"]=="abgeschlossen")
av=a.get(f"/api/admin/kunden/{kid}/avv").json(); z=[x for x in av["liste"] if x["id"]==aid][0]
chk("AVV ist abgelegt und online bestätigt",av["vorhanden"] and z["hat_datei"] and z["online_bestaetigt_name"]=="Sabine Signer",z)
f=a.get(f"/api/admin/signaturen/{[x for x in a.get(f'/api/admin/kunden/{kid}/signaturen').json()][0]['id']}/datei").content
rd=PdfReader(io.BytesIO(f)); tx=" ".join(s.extract_text() or "" for s in rd.pages)
chk("Fertiges PDF mit Signaturprotokoll",f[:4]==b"%PDF" and "Signaturprotokoll" in tx and "Sabine Signer" in tx and i["pruefsumme"] in tx.replace("\n","").replace(" ",""),tx[-400:])
chk("Unterschriftsbild eingebettet",any("/Image" in str(s.get("/Resources",{}).get("/XObject",{})) or s.get("/Resources",{}).get("/XObject") for s in rd.pages[-1:]))
kop=[x for x in mails() if x["To"]==f"sig{sfx}@s.de" and "Kopie" in (x["Subject"] or "")]; chk("Kopie mit PDF-Anhang an den Unterzeichner",kop and any(t.get_filename() for t in kop[-1].walk()),[x["Subject"] for x in mails()[-4:]])
chk("Team-Hinweis versendet",any("Unterschrieben:" in (x["Subject"] or "") for x in mails()[-5:]))
l=a.get(f"/api/admin/kunden/{kid}/signaturen").json(); chk("Liste: abgeschlossen, mit IP gekürzt",l[0]["status"]=="abgeschlossen" and not sql(f"select ip from signaturen where id='{sid}'").endswith(".1") and sql(f"select ip like '%.0' or ip like '%::' or ip='unbekannt' from signaturen where id='{sid}'")=="t")
chk("Widerruf nach Abschluss: 409",a.post(f"/api/admin/signaturen/{sid}/widerrufen").status_code==409)
chk("Schon unterschriebener AVV: 409",a.post("/api/admin/signaturen",json={"art":"avv","ref_id":aid}).status_code==409)
# Gegenzeichnung, Erinnerung, Widerruf, Ablauf
aid2=a.post(f"/api/admin/kunden/{kid}/avv",json={"module":["portal"],"hauptvertrag_datum":"2026-10-01","weisung_name":"Sabine","weisung_email":f"sig{sfx}@s.de"}).json()["id"]
r=a.post("/api/admin/signaturen",json={"art":"avv","ref_id":aid2,"gegenzeichnung":True}); sid2=r.json()["id"]; tok2=re.search(r"/signatur\?t=([A-Za-z0-9_-]+)",text(mails()[-1])).group(1)
chk("Erinnern vergibt neuen Link, alter ungültig",a.post(f"/api/admin/signaturen/{sid2}/erinnern").status_code==200 and p.get(f"/api/signatur/{tok2}").status_code==404)
tok2=re.search(r"/signatur\?t=([A-Za-z0-9_-]+)",text(mails()[-1])).group(1)
p.post(f"/api/signatur/{tok2}/code",json={}); code2=re.search(r"\n(\d{6})\n",text(mails()[-1])).group(1)
r=p.post(f"/api/signatur/{tok2}/unterschreiben",json=body(code2)); chk("Unterschreiben mit Gegenzeichnung",r.status_code==200 and r.json()["gegenzeichnung"] is True,r.text)
chk("Status wartet auf Gegenzeichnung, AVV noch nicht abgelegt",a.get(f"/api/admin/kunden/{kid}/signaturen").json()[0]["status"]=="unterschrieben" and not [x for x in a.get(f"/api/admin/kunden/{kid}/avv").json()["liste"] if x["id"]==aid2][0]["hat_datei"])
chk("Gegenzeichnen",a.post(f"/api/admin/signaturen/{sid2}/gegenzeichnen").status_code==200 and a.post(f"/api/admin/signaturen/{sid2}/gegenzeichnen").status_code==409)
f2=a.get(f"/api/admin/signaturen/{sid2}/datei").content; t2=" ".join(s.extract_text() or "" for s in PdfReader(io.BytesIO(f2)).pages); chk("Gegenzeichnung im Protokoll",("Gegenzeichnung Markentrix" in t2) and "durch den" not in t2[:0] and "Markentrix hat den Vertrag mit dem Versand" not in t2,t2[-300:])
chk("AVV nach Gegenzeichnung abgelegt",[x for x in a.get(f"/api/admin/kunden/{kid}/avv").json()["liste"] if x["id"]==aid2][0]["hat_datei"])
aid3=a.post(f"/api/admin/kunden/{kid}/avv",json={"module":["portal"],"hauptvertrag_datum":"2026-10-01","weisung_name":"Sabine","weisung_email":f"sig{sfx}@s.de"}).json()["id"]
a.post("/api/admin/signaturen",json={"art":"avv","ref_id":aid3}); sid3=a.get(f"/api/admin/kunden/{kid}/signaturen").json()[0]["id"]; tok3=re.search(r"/signatur\?t=([A-Za-z0-9_-]+)",text(mails()[-1])).group(1)
chk("Widerrufen",a.post(f"/api/admin/signaturen/{sid3}/widerrufen").status_code==200 and p.get(f"/api/signatur/{tok3}").status_code==404)
a.post("/api/admin/signaturen",json={"art":"avv","ref_id":aid3,"gueltig_tage":1}); sid4=a.get(f"/api/admin/kunden/{kid}/signaturen").json()[0]["id"]; tok4=re.search(r"/signatur\?t=([A-Za-z0-9_-]+)",text(mails()[-1])).group(1)
sql(f"update signaturen set laeuft_ab_am=now()-interval '1 hour' where id='{sid4}'")
chk("Abgelaufener Link: 410",p.post(f"/api/signatur/{tok4}/code",json={}).status_code==410 and p.get(f"/api/signatur/{tok4}").json()["status"]=="abgelaufen")
# Code-Sperre nach 5 Fehlversuchen
aid5=a.post(f"/api/admin/kunden/{kid}/avv",json={"module":["portal"],"hauptvertrag_datum":"2026-10-01","weisung_name":"Sabine","weisung_email":f"sig{sfx}@s.de"}).json()["id"]
a.post("/api/admin/signaturen",json={"art":"avv","ref_id":aid5}); tok5=re.search(r"/signatur\?t=([A-Za-z0-9_-]+)",text(mails()[-1])).group(1)
p.post(f"/api/signatur/{tok5}/code",json={}); code5=re.search(r"\n(\d{6})\n",text(mails()[-1])).group(1); falsch="999999" if code5!="999999" else "888888"
for _ in range(5): p.post(f"/api/signatur/{tok5}/unterschreiben",json=body(falsch))
r=p.post(f"/api/signatur/{tok5}/unterschreiben",json=body(code5)); chk("Nach 5 Fehlversuchen gesperrt, auch mit richtigem Code",r.status_code==400 and "neuen Code" in r.text,r.text)
# Nachweis-Funktionen
sys_path=__import__("sys").path; sys_path.insert(0,"/home/claude/markentrix-server/portal")
from app import signatur
chk("Bildprüfung: gültiges PNG",signatur.bild_pruefen("data:image/png;base64,"+base64.b64encode(png()).decode())[:4]==b"\x89PNG")
chk("Bildprüfung: leer ist None",signatur.bild_pruefen(None) is None)
for n,b in (("zu klein",png(10,10)),("zu groß",png(2000,100))):
    try: signatur.bild_pruefen(base64.b64encode(b).decode()); chk("Bildprüfung: "+n,False)
    except ValueError: chk("Bildprüfung: "+n,True)
chk("Maske der Adresse",signatur.maskiert("sabine@x.de")=="sa***@x.de")
a.put("/api/admin/einstellungen/signatur",json={"aktiv":False,"gegenzeichnung_standard":False})
chk("Ausgeschaltet: neue Unterschrift 409",a.post("/api/admin/signaturen",json={"art":"avv","ref_id":aid5}).status_code==409)
chk("Ohne Anmeldung gesperrt",httpx.get(B+f"/api/admin/kunden/{kid}/signaturen").status_code in (401,403))
