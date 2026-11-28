"""Postfach-Anbindung: Abruf mit gefälschtem IMAP-Server, Zuordnung, Rückläufer, Zeitleiste, Standard aus."""
import httpx, time, subprocess, sys, json, os
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time()))
e=a.get("/api/admin/postfach/einstellungen").json(); chk("Standard: aus, kein Passwort",e["aktiv"] is False and e["passwort_gesetzt"] is False,e)
chk("Einschalten ohne Zugangsdaten: 422",a.put("/api/admin/postfach/einstellungen",json={"aktiv":True,"host":"imap.example.test"}).status_code==422)
chk("Abruf ohne Einrichtung: 422",a.post("/api/admin/postfach/abrufen").status_code==422)
r=a.put("/api/admin/postfach/einstellungen",json={"aktiv":False,"host":"imap.example.test","benutzer":"info@example.test","passwort":"GEHEIM-TESTPW"}); d=r.json()
chk("Gespeichert, Passwort wird nie ausgegeben",r.status_code==200 and d["passwort_gesetzt"] and "GEHEIM" not in r.text and "GEHEIM" not in a.get("/api/admin/postfach/einstellungen").text,r.text)
chk("Passwort in der Datenbank nicht im Klartext",sql("select count(*) from portal_einstellungen where wert like '%GEHEIM%'")=="0")
chk("Ohne Anmeldung gesperrt",httpx.get(B+"/api/admin/postfach/einstellungen").status_code in (401,403))
chk("Unerreichbarer Server: 502 mit Hinweis",a.post("/api/admin/postfach/testen").status_code==502 and "nicht öffnen" in a.post("/api/admin/postfach/testen").text and a.get("/api/admin/postfach/einstellungen").json()["letzter_fehler"])
# Kunde, Lead
kid=a.post("/api/admin/kunden",json={"firma":f"Postkunde {sfx}","email":f"post{sfx}@k.de","ansprechpartner":"P K","paket_code":"KI_ONE"}).json()["id"]
lid=a.post("/api/admin/leads",json={"firma":f"Postlead {sfx}","email":f"lead{sfx}@l.de","telefon":f"0511 78{sfx[-5:]}","ort":"Celle","plz":"29221","trotzdem":True}).json()["id"]
sql(f"insert into mail_verlauf (kunden_id,art,betreff,an,ok) values ('{kid}','angebot','Ihr Angebot','weg{sfx}@bounce.de',true)")
def mail(mid,von,betreff,text): return (f"Message-ID: <{mid}@t>\r\nFrom: {von}\r\nTo: info@example.test\r\nSubject: {betreff}\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n{text}\r\n").encode()
roh={b"1":mail("a"+sfx,f"Post K <post{sfx}@k.de>","Frage zur Rechnung","Guten Tag, ich habe eine Frage."),
     b"2":mail("b"+sfx,f"lead{sfx}@l.de","Re: Angebot","Klingt gut, melden Sie sich."),
     b"3":mail("c"+sfx,"fremd@irgendwo.de","Werbung","Kaufen Sie jetzt!"),
     b"4":mail("d"+sfx,"MAILER-DAEMON@mx.test","Undelivered Mail Returned to Sender",f"This is the mail system.\r\nFinal-Recipient: rfc822; weg{sfx}@bounce.de\r\nAction: failed\r\nStatus: 5.1.1"),
     b"5":b"Subject: ohne ID\r\n\r\nx"}
class Fake:
    gesetzt=[]
    def __init__(s,c): s.c=c
    def select(s,o,readonly=False): Fake.gesetzt.append(("select",readonly)); return "OK",[b"5"]
    def search(s,*a): return "OK",[b" ".join(roh)]
    def fetch(s,n,teil): Fake.gesetzt.append(("fetch",teil)); return "OK",[(b"x",roh[n]),b")"]
    def store(s,*a): Fake.gesetzt.append(("store",)); return "OK",[]
    def logout(s): return "BYE",[]
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, postfach, routes_postfach
db.open_pool()
p=[postfach.auswerten(v) for v in roh.values()]
chk("Mail ohne Message-ID wird ignoriert",p[4] is None)
chk("Rückläufer erkannt, Empfänger gefunden",p[3]["bounce"] and p[3]["empfaenger"]==f"weg{sfx}@bounce.de",p[3])
chk("Normale Mail ist kein Rückläufer",not p[0]["bounce"] and p[0]["betreff"]=="Frage zur Rechnung" and len(p[0]["vorschau"])<=300)
a.put("/api/admin/postfach/einstellungen",json={"aktiv":True,"host":"imap.example.test","benutzer":"info@example.test"})
Fake.gesetzt.clear()
z=routes_postfach.abruf_ausfuehren(verbinden=lambda c: Fake(c))
chk("Abruf zählt: 4 gelesen, 2 zugeordnet, 1 Rückläufer, 1 offen",z["gelesen"]==4 and z["zugeordnet"]==2 and z["rueckblaeufer"]==1 and z["offen"]==1 and z["fehler"]==0,z)
chk("Nur lesend: readonly und BODY.PEEK, nie store",("select",True) in Fake.gesetzt and all(x[1]=="(BODY.PEEK[])" for x in Fake.gesetzt if x[0]=="fetch") and not any(x[0]=="store" for x in Fake.gesetzt),Fake.gesetzt)
z2=routes_postfach.abruf_ausfuehren(verbinden=lambda c: Fake(c)); chk("Zweiter Abruf: nichts doppelt",z2["doppelt"]==4 and z2["zugeordnet"]==0,z2)
chk("Kundenmail in der Zeitleiste",any("Frage zur Rechnung" in x["titel"] for x in a.get(f"/api/admin/kunden/{kid}/zeitleiste").json()["eintraege"]))
chk("Rückläufer in der Kunden-Zeitleiste",any("Rückläufer" in x["titel"] for x in a.get(f"/api/admin/kunden/{kid}/zeitleiste").json()["eintraege"]))
chk("Gesendete Mail als zurückgekommen markiert",sql(f"select zurueck from mail_verlauf where kunden_id='{kid}' and an='weg{sfx}@bounce.de'")=="t")
chk("Lead-Antwort in der Lead-Zeitleiste",any("Re: Angebot" in x["titel"] for x in a.get(f"/api/admin/leads/{lid}/zeitleiste").json()["eintraege"]))
o=a.get("/api/admin/postfach/offen").json(); chk("Unbekannter Absender landet in „Ohne Zuordnung“",any(x["absender"]=="fremd@irgendwo.de" for x in o),o)
oid=[x["id"] for x in o if x["absender"]=="fremd@irgendwo.de"][0]
chk("Zuordnen braucht genau ein Ziel",a.post(f"/api/admin/postfach/{oid}/zuordnen",json={}).status_code==422)
chk("Zuordnen zu unbekanntem Kunden: 404",a.post(f"/api/admin/postfach/{oid}/zuordnen",json={"kunden_id":"00000000-0000-0000-0000-000000000000"}).status_code==404)
chk("Zuordnen",a.post(f"/api/admin/postfach/{oid}/zuordnen",json={"kunden_id":kid}).status_code==200 and not any(x["id"]==oid for x in a.get("/api/admin/postfach/offen").json()))
chk("Zweites Zuordnen: 404",a.post(f"/api/admin/postfach/{oid}/zuordnen",json={"kunden_id":kid}).status_code==404)
chk("Löschen",a.delete(f"/api/admin/postfach/{oid}").status_code==200 and a.delete(f"/api/admin/postfach/{oid}").status_code==404)
chk("Abruf merkt sich Zeit",a.get("/api/admin/postfach/einstellungen").json()["letzter_abruf"] is not None)
a.put("/api/admin/postfach/einstellungen",json={"aktiv":False})
chk("Ausschalten behält das Passwort",a.get("/api/admin/postfach/einstellungen").json()["passwort_gesetzt"])
# --- Paket G: Antworten aus der Akte, Zuordnen per Kundennummer
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
a.put("/api/admin/postfach/einstellungen",json={"aktiv":False})
eing=a.get(f"/api/admin/kunden/{kid}/postfach").json(); chk("Eingang in der Kundenakte",any(x["betreff"]=="Frage zur Rechnung" for x in eing),eing)
eid=[x["id"] for x in eing if x["art"]=="eingang"][0]
chk("Antwort ohne Text: 422",a.post(f"/api/admin/postfach/{eid}/antworten",json={"text":""}).status_code==422)
r=a.post(f"/api/admin/postfach/{eid}/antworten",json={"text":"Danke, wir melden uns."}); chk("Antwort gesendet",r.status_code==200,r.text)
mv=a.get(f"/api/admin/kunden/{kid}/mails").json()["mails"]; chk("Antwort im Mail-Verlauf mit Re: und Art antwort",any(x["art"]=="antwort" and x["betreff"].startswith("Re:") for x in mv),mv[:3])
rb=[x["id"] for x in a.get(f"/api/admin/kunden/{kid}/postfach").json() if x["art"]=="rueckblaeufer"][0]
chk("Auf Rückläufer antworten: 400",a.post(f"/api/admin/postfach/{rb}/antworten",json={"text":"x"}).status_code==400)
chk("Antwort auf unbekannten Eintrag: 404",a.post("/api/admin/postfach/999999999/antworten",json={"text":"x"}).status_code==404)
chk("Lead-Eingang lesbar",any(x["betreff"]=="Re: Angebot" for x in a.get(f"/api/admin/leads/{lid}/postfach").json()))
sql(f"insert into postfach_eingang (message_id,absender,betreff,art) values ('<z{sfx}@t>','unbekannt{sfx}@x.de','Hallo','eingang')")
oid2=[x["id"] for x in a.get("/api/admin/postfach/offen").json() if x["absender"]==f"unbekannt{sfx}@x.de"][0]
kn=sql(f"select kundennummer from kunden where id='{kid}'")
chk("Zuordnen mit falscher Kundennummer: 404",a.post(f"/api/admin/postfach/{oid2}/zuordnen",json={"kundennummer":"K-GIBTS-NICHT"}).status_code==404)
chk("Zuordnen per Kundennummer",a.post(f"/api/admin/postfach/{oid2}/zuordnen",json={"kundennummer":kn}).status_code==200 and sql(f"select kunden_id='{kid}' from postfach_eingang where id={oid2}")=="t")
