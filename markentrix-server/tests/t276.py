import httpx, time, re, email, subprocess, io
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
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+276)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"


import os, sys, json
sys.path.insert(0,os.getcwd())
from app import db, sitedienste as sd
db.open_pool()
kA,cA,mA=neuer_kunde("Antwa")
def antwort_von(an,betreff):
    for _ in range(10):
        time.sleep(0.5)
        for m in reversed(mails()):
            if an in str(m["To"]) and betreff in str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))): return m
    return None
MAILBODY=lambda emp: {"aktiv":True,"empfaenger":emp,"betreff":"","name":"","signatur":"","bewertung":False,"facebook":"","instagram":"","hinweis":""}
# 1) Ohne eingetragenen Empfänger: Kontaktadresse des Kunden
z=cA.get("/api/kunde/website-dienste").json(); chk("Antwort-Adresse ohne Empfänger = Kontaktadresse des Kunden",z["mail"]["antwort_an"]==mA,z["mail"].get("antwort_an"))
gast=f"gast{sfx}@kunde.de"
ok,via=sd.kundenmail(kA,gast,f"Bestätigung A {sfx}","Ihre Anfrage ist eingegangen."); m=antwort_von(gast,f"Bestätigung A {sfx}")
chk("Mail an den Gast: gesendet",ok and m is not None,(ok,via))
chk("Mail an den Gast: Reply-To = Adresse des Betriebs, nicht Markentrix",m is not None and mA in str(m["Reply-To"]) and "markentrix.de" not in str(m["Reply-To"]),m["Reply-To"] if m else None)
chk("Absender bleibt Markentrix (ohne eigenes Postfach), Anzeigename ist der Betrieb",m is not None and "info@markentrix.de" in str(m["From"]),m["From"] if m else None)
# 2) Eigene Empfänger eingetragen: die erste Adresse zählt
emp=f"chef{sfx}@betrieb.de, zweite{sfx}@betrieb.de"
r=cA.put("/api/kunde/website-dienste/mail",json=MAILBODY(emp)); chk("Empfänger speichern",r.status_code==200,r.text)
z=cA.get("/api/kunde/website-dienste").json(); chk("Antwort-Adresse = erster Empfänger",z["mail"]["antwort_an"]==f"chef{sfx}@betrieb.de",z["mail"].get("antwort_an"))
sd.kundenmail(kA,gast,f"Bestätigung B {sfx}","Text"); m=antwort_von(gast,f"Bestätigung B {sfx}")
chk("Mail an den Gast: Reply-To = erster Empfänger des Betriebs",m is not None and f"chef{sfx}@betrieb.de" in str(m["Reply-To"]),m["Reply-To"] if m else None)
# 3) Mail an den Betrieb selbst: kein Reply-To-Zwang
sd.kundenmail(kA,f"zweite{sfx}@betrieb.de",f"Intern {sfx}","Nur für Sie"); m=antwort_von(f"zweite{sfx}@betrieb.de",f"Intern {sfx}")
chk("Mail an den Betrieb selbst: kein Reply-To auf sich selbst",m is not None and m["Reply-To"] is None,m["Reply-To"] if m else None)
# 4) Ausdrücklich gesetzte Antwortadresse (z. B. Gast bei Mails an den Betrieb) bleibt
sd.kundenmail(kA,f"chef{sfx}@betrieb.de",f"Anfrage {sfx}","Text",reply_to=gast); m=antwort_von(f"chef{sfx}@betrieb.de",f"Anfrage {sfx}")
chk("Ausdrücklich gesetztes Reply-To bleibt erhalten",m is not None and gast in str(m["Reply-To"]),m["Reply-To"] if m else None)
# 5) Groß-/Kleinschreibung der eigenen Adresse
sd.kundenmail(kA,f"CHEF{sfx}@Betrieb.de",f"Gross {sfx}","Text"); m=antwort_von(f"CHEF{sfx}@Betrieb.de".lower(),f"Gross {sfx}") or antwort_von(f"CHEF{sfx}@Betrieb.de",f"Gross {sfx}")
chk("Eigene Adresse in anderer Schreibweise wird erkannt (kein Reply-To)",m is not None and m["Reply-To"] is None,m["Reply-To"] if m else None)
# 6) Kontaktformular der Website: Anfrage an den Betrieb hat weiter Reply-To = Absender, Bestätigung an Gast hat Reply-To = Betrieb
a.post(f"/api/admin/kunden/{kA}/domains",json={"domain":f"antw{sfx}.de","registrar":"INWX","inhaber":"markentrix","auto_verlaengern":True,"status":"aktiv"})
sid=cA.get("/api/kunde/website-dienste").json()["site_id"]
r=httpx.post(B+f"/site/{sid}/kontakt",headers={"Origin":f"https://antw{sfx}.de","Content-Type":"text/plain"},content=json.dumps({"name":"Gast G","email":gast,"telefon":"0511","nachricht":"Hallo, ich hätte gern einen Termin am Samstag.","einwilligung":True}).encode())
chk("Kontaktformular nimmt Anfrage an",r.status_code==200,r.text[:200])
m=antwort_von(f"chef{sfx}@betrieb.de","Neue Anfrage")
chk("Anfrage an den Betrieb: Reply-To = Gast",m is not None and gast in str(m["Reply-To"]),m["Reply-To"] if m else None)
# 6b) Onboarding: Schritt „Eigenes Postfach“ ist für jeden Kunden da und offen
a.get(f"/api/admin/kunden/{kA}/onboarding")
chk("Onboarding: Punkt „postfach“ vorhanden und offen vor dem Einrichten",sql(f"select erledigt from onboarding_punkte where kunden_id='{kA}' and code='postfach'")=="f")
# 6c) Ohne eigenes Postfach: Mail an Dritte wird nicht verschickt (in der Testumgebung ist der Ersatzversand erlaubt, hier schalten wir das ab)
from app import config
config.SITE_LOKAL_ERLAUBT=False
kN,cN,mN=neuer_kunde("Ohnepf"); g2=f"gast2{sfx}@kunde.de"
ok,via=sd.kundenmail(kN,g2,f"Ohne {sfx}","Text"); time.sleep(1.2)
chk("Ohne Postfach: Mail an Gast wird NICHT verschickt, klare Meldung",(not ok) and "Postfach" in via and antwort_von(g2,f"Ohne {sfx}") is None,(ok,via))
ok,via=sd.kundenmail(kN,mN,f"Intern3 {sfx}","Nur Betrieb")
chk("Ohne Postfach: interne Mail an den Betrieb kommt als Portal-Mail",ok and via=="markentrix",(ok,via))
m=antwort_von(mN,f"Intern3 {sfx}"); chk("Interne Mail trägt „Markentrix-Portal“ im Absendernamen",m is not None and "Markentrix-Portal" in str(email.header.make_header(email.header.decode_header(m["From"]))),m["From"] if m else None)
r=cN.post("/api/kunde/website-dienste/mail/test",json={"an":g2}); chk("Testmail ohne Postfach wird mit Hinweis abgelehnt",r.status_code==400 and "Postfach" in r.text,r.text)
config.SITE_LOKAL_ERLAUBT=True
# 7) Eigenes Postfach: Versand mit Absender des Betriebs, bei Ausfall KEIN Ersatzversand über Markentrix an Dritte
eig=f"info{sfx}@betrieb.de"
r=cA.put("/api/kunde/website-dienste/smtp",json={"absender":eig,"host":"127.0.0.1","port":8025,"sicherung":"keine","benutzer":"","passwort":"x"}); chk("Eigenes Postfach speichern",r.status_code==200,r.text)
ok,via=sd.kundenmail(kA,gast,f"Eigen {sfx}","Text"); m=antwort_von(gast,f"Eigen {sfx}")
chk("Mit eigenem Postfach: Absender ist die Betriebsadresse",ok and via=="eigen" and m is not None and eig in str(m["From"]) and "markentrix" not in str(m["From"]),(ok,via,m["From"] if m else None))
orig=sd.smtp_verbinden
def kaputt(c): raise OSError("Verbindung abgelehnt")
sd.smtp_verbinden=kaputt
ok,via=sd.kundenmail(kA,gast,f"Ausfall {sfx}","Text"); time.sleep(1.2)
chk("Postfach fällt aus: Mail an Dritte wird NICHT über Markentrix ersetzt",(not ok) and antwort_von(gast,f"Ausfall {sfx}") is None,(ok,via))
ok,via=sd.kundenmail(kA,f"zweite{sfx}@betrieb.de",f"Intern2 {sfx}","Nur Betrieb")
chk("Postfach fällt aus: interne Mail an den Betrieb geht ersatzweise raus",ok and via=="markentrix",(ok,via))
sd.smtp_verbinden=orig
config.SITE_LOKAL_ERLAUBT=False
ok,via=sd.kundenmail(kA,gast,f"Ausfall2 {sfx}","Text")
chk("Mit Postfach, aber ausgefallen: auch ohne Testmodus kein Ersatzversand",not ok,(ok,via))
config.SITE_LOKAL_ERLAUBT=True
a.get(f"/api/admin/kunden/{kA}/onboarding")
ob=a.get(f"/api/admin/kunden/{kA}/onboarding").json()
pk=[p for p in (ob if isinstance(ob,list) else ob.get("punkte",[])) if p["code"]=="postfach"]
chk("Onboarding: „postfach“ gilt nach dem Einrichten automatisch als erledigt",bool(pk) and pk[0]["fertig"],pk)
