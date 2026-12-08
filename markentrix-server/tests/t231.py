"""Absender-Adressen: Admin-Aktionen von Christian.Wien@, Rechnungen von rechnung@, Aktionen ohne Admin (Passwort-Link) von der allgemeinen Adresse."""
import httpx, time, email, email.header, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def von(an,betreff):
    for m in reversed(mails()):
        if an in str(m["To"]) and betreff in str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))): return str(email.header.make_header(email.header.decode_header(m["From"])))
    return ""
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3500)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","steuernummer":"12/345/67890","zahlungsziel_tage":14,"mwst_satz":19,"kleinunternehmer":False})
s=a.get("/api/admin/einstellungen").json()["smtp"]
chk("Standard: Admin- und Rechnungsadresse vorbelegt",s["absender_admin"]=="Christian.Wien@markentrix.de" and s["absender_rechnung"]=="rechnung@markentrix.de",s)
chk("Ungültige Adresse abgelehnt",a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de","absender_admin":"kaputt"}).status_code==400)
chk("Admin-Testmail kommt von Christian.Wien@",a.post("/api/admin/einstellungen/testmail",json={"an":f"t{sfx}@x.de"}).status_code==200 and (time.sleep(1.5) or True) and "Christian.Wien@markentrix.de" in von(f"t{sfx}@x.de","Testnachricht"),von(f"t{sfx}@x.de","Testnachricht"))
r=a.post("/api/admin/kunden",json={"firma":f"Absender {sfx}","ansprechpartner":"Ab Sender","email":f"abs{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":False}); kid=r.json()["id"]
pos=[{"text":"BUSINESS – monatlich","menge":1,"einheit":"Monat","preis_cent":19900}]
for art,erw,wort in (("angebot","Christian.Wien@","Angebot"),("rechnung","rechnung@markentrix.de","Rechnung")):
    b=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":art,"betreff":"Test","einleitung":"H","schluss":"D","positionen":pos,"leistungen":[]}).json()["id"]
    a.post(f"/api/admin/belege/{b}/ausstellen",json={}); r=a.post(f"/api/admin/belege/{b}/senden"); time.sleep(1.5)
    f=von(f"abs{sfx}@k.de",wort); chk(f"{wort} an den Kunden von {erw}",r.status_code==200 and erw in f,(r.text[:150],f))
def volltext(an,b):
    for m in reversed(mails()):
        if an in str(m["To"]) and b in str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))):
            return "".join(x.get_payload(decode=True).decode("utf8","replace") for x in m.walk() if x.get_content_type()=="text/plain")
    return ""
t=volltext(f"abs{sfx}@k.de","Rechnung"); chk("Rechnung: Signatur Rechnungswesen mit Adresse","Rechnungswesen" in t and "rechnung@markentrix.de" in t and t.count("Markentrix-Team")<=1,t[-300:])
t=volltext(f"abs{sfx}@k.de","Angebot"); chk("Admin-Mail: Signatur Christian Wien mit Adresse","Christian Wien" in t and "Christian.Wien@markentrix.de" in t,t[-300:])
chk("Rechnung: Anzeigename Markentrix Rechnungen","Markentrix Rechnungen" in von(f"abs{sfx}@k.de","Rechnung"))
# Aktion ohne Admin: Passwort-Link
httpx.post(B+"/api/passwort-vergessen",headers=H,json={"email":"chef@test.de"}); time.sleep(1.5)
f=von("chef@test.de","asswort"); chk("Ohne Admin-Aktion: allgemeine Adresse info@",("info@markentrix.de" in f) and "Christian" not in f,f)
# eigene Adressen
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de","absender_admin":"chef2@markentrix.de","absender_rechnung":"buch@markentrix.de"})
a.post("/api/admin/einstellungen/testmail",json={"an":f"u{sfx}@x.de"}); time.sleep(1.5)
chk("Eigene Admin-Adresse wird genutzt","chef2@markentrix.de" in von(f"u{sfx}@x.de","Testnachricht"))
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
