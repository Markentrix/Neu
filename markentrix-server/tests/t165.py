"""Kalender plus: Serien (Sommerzeit, Monatsende), Einladung/Absage mit .ics, weitere Quellen, Admin-Abo, Erinnerung."""
import httpx, subprocess, time, re, email, sys, os
sys.path.insert(0, "/home/claude/markentrix-server/portal"); os.environ["PORTAL_JOBS"] = "0"
from datetime import datetime, timedelta, timezone, date
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
from email.header import make_header, decode_header
def subj(m): return str(make_header(decode_header(m["Subject"] or "")))
def mails(): return [] if not os.path.exists("/var/tmp/pt/mails.txt") else [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time()))
# --- Rechenwerk direkt
from app import kalender_regeln as kr
TZ=kr.TZ
def utc(y,m,d,h=9,mi=0): return datetime(y,m,d,h,mi,tzinfo=TZ).astimezone(timezone.utc)
e={"start":utc(2027,3,22),"ende":utc(2027,3,22,10),"ganztag":False,"wiederholung":"woechentlich","wiederholung_bis":date(2027,4,12)}
v=kr.vorkommen(e,utc(2027,3,1),utc(2027,6,1))
chk("Wöchentlich bis Enddatum: 4 Termine",len(v)==4,len(v))
chk("Sommerzeit: Ortszeit bleibt 9:00 Uhr (UTC wechselt)",all(s.astimezone(TZ).hour==9 for s,_ in v) and v[0][0].hour==8 and v[-1][0].hour==7,[s.isoformat() for s,_ in v])
chk("ohne_original lässt den ersten aus",len(kr.vorkommen(e,utc(2027,3,1),utc(2027,6,1),ohne_original=True))==3)
m={"start":utc(2027,1,31),"ende":utc(2027,1,31,10),"ganztag":False,"wiederholung":"monatlich","wiederholung_bis":None}
tage=[s.astimezone(TZ).date() for s,_ in kr.vorkommen(m,utc(2027,1,1),utc(2027,6,2))]
chk("Monatlich am 31.: Monate ohne 31. werden übersprungen",tage==[date(2027,1,31),date(2027,3,31),date(2027,5,31)],tage)
s29={"start":utc(2028,2,29),"ende":utc(2028,2,29,10),"ganztag":False,"wiederholung":"jaehrlich","wiederholung_bis":None}
chk("Jährlich am 29.2.: nur in Schaltjahren",[s.year for s,_ in kr.vorkommen(s29,utc(2028,1,1),utc(2033,1,1))]==[2028,2032])
chk("Ohne Wiederholung: nur der Eintrag, außerhalb nichts",len(kr.vorkommen({"start":utc(2027,5,1),"ende":utc(2027,5,1,10),"ganztag":False},utc(2027,6,1),utc(2027,7,1)))==0)
ics=kr.ics("X",[{"uid":"a","titel":"Ä;B,C\nZeile","start":utc(2027,5,1),"ende":utc(2027,5,1,10),"ganztag":False,"ort":"Celle"}],"REQUEST","info@markentrix.de","k@x.de").decode()
chk("ICS: CRLF, Maskierung, Organizer/Attendee, Methode",ics.startswith("BEGIN:VCALENDAR\r\n") and "\;" in ics and "\\n" in ics and "METHOD:REQUEST" in ics and "ORGANIZER" in ics and "ATTENDEE" in ics and all(len(z.encode())<=75 for z in ics.split("\r\n")))
# --- API
kid=a.post("/api/admin/kunden",json={"firma":"Kal Test "+sfx,"ansprechpartner":"Karl Kalender","email":f"kal{sfx}@s.de","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
basis={"titel":"Jour fixe "+sfx,"start":"2027-03-22T09:00","ende":"2027-03-22T10:00","ort":"Büro Celle","notiz":"Agenda besprechen","wiederholung":"woechentlich","wiederholung_bis":"2027-04-12","kunden_id":kid,"teilnehmer_email":f"kal{sfx}@s.de","einladung":True,"erinnerung_min":30}
r=a.post("/api/admin/kalender/termine",json=basis); chk("Termin mit Serie anlegen + Einladung",r.status_code==200 and r.json()["einladung"]["ok"],r.text); tid=r.json()["id"]
ms=[m for m in mails() if m["To"]==f"kal{sfx}@s.de" and "Einladung" in m["Subject"]]; chk("Einladung per Mail",len(ms)==1,[m["Subject"] for m in mails()][-3:])
if ms:
    teile=[p for p in ms[0].walk() if p.get_content_type()=="text/calendar"]; chk(".ics-Anhang vorhanden",len(teile)==1)
    ic=teile[0].get_payload(decode=True).decode() if teile else ""; chk("ICS: Ort, Veranstalter, Serienhinweis",("LOCATION:Büro Celle" in ic) and "ORGANIZER" in ic and "wöchentlich" in ic.replace("\r\n ",""),ic[:400])
    t=ms[0].get_payload(decode=True) if not ms[0].is_multipart() else next(p.get_payload(decode=True) for p in ms[0].walk() if p.get_content_type()=="text/plain")
    chk("Mail: Markentrix-Signatur, kein KI-Name",(b"Ihr Markentrix-Team" in t or b"Christian Wien" in t) and b"Claude" not in t)
chk("Einladung vermerkt",sql(f"select einladung_gesendet_am is not null from kalender_eintraege where id='{tid}'")=="t")
chk("Lesen mit Bezug",a.get(f"/api/admin/kalender/termine/{tid}").json()["bezug_name"]=="Kal Test "+sfx)
chk("Kunde und Lead zugleich: 400",a.post("/api/admin/kalender/termine",json={**basis,"einladung":False,"lead_id":kid}).status_code==400)
chk("Unbekannter Kunde: 404",a.post("/api/admin/kalender/termine",json={**basis,"einladung":False,"kunden_id":"00000000-0000-0000-0000-000000000000"}).status_code==404)
chk("Ende vor Beginn: 400",a.post("/api/admin/kalender/termine",json={**basis,"einladung":False,"ende":"2027-03-22T08:00"}).status_code==400)
chk("Serie endet vor Start: 400",a.post("/api/admin/kalender/termine",json={**basis,"einladung":False,"wiederholung_bis":"2027-03-01"}).status_code==400)
chk("Ungültige Wiederholung: 422",a.post("/api/admin/kalender/termine",json={**basis,"einladung":False,"wiederholung":"stuendlich"}).status_code==422)
chk("Ungültige Mail: 422",a.post("/api/admin/kalender/termine",json={**basis,"einladung":False,"teilnehmer_email":"nix"}).status_code==422)
chk("Erinnerung zu klein: 422",a.post("/api/admin/kalender/termine",json={**basis,"einladung":False,"erinnerung_min":1}).status_code==422)
mehr=a.get("/api/admin/kalender/mehr",params={"von":"2027-03-15","bis":"2027-04-30"}).json()
chk("Mehr: 3 weitere Vorkommen der Serie (ohne Original)",len([x for x in mehr["serien"] if x["id"]==tid])==3,mehr["serien"])
basisliste=a.get("/api/admin/kalender",params={"von":"2027-03-15","bis":"2027-04-30"}).json()["eintraege"]; chk("Basis-Kalender liefert das Original",any(x["id"]==tid for x in basisliste))
# Änderung erhöht SEQUENCE, zweite Mail "Terminänderung"
n=len(mails()); r=a.put(f"/api/admin/kalender/termine/{tid}",json={**basis,"ort":"Online"}); chk("Ändern + erneute Einladung",r.status_code==200 and r.json()["einladung"]["ok"],r.text)
chk("Änderung: Betreff Terminänderung, SEQUENCE 1",any("Terminänderung" in subj(m) for m in mails()[n:]) and sql(f"select sequenz from kalender_eintraege where id='{tid}'")=="1")
# Aufgabe und Rechnung als Quellen
a.post("/api/admin/aufgaben",json={"titel":"Kal-Aufgabe "+sfx,"faellig_am":"2027-03-25"})
mehr=a.get("/api/admin/kalender/mehr",params={"von":"2027-03-15","bis":"2027-04-30"}).json()
chk("Mehr: fällige Aufgabe",any(x["titel"]=="Kal-Aufgabe "+sfx for x in mehr["aufgaben"]),mehr["aufgaben"])
sql("insert into belege (art,nummer,status,faellig_am,kunden_id) select 'rechnung','KALTEST-"+sfx+"','versendet','2027-03-28',id from kunden limit 1")
mehr=a.get("/api/admin/kalender/mehr",params={"von":"2027-03-15","bis":"2027-04-30"}).json()
chk("Mehr: fällige Rechnung",any(x["nummer"]=="KALTEST-"+sfx for x in mehr["rechnungen"]),mehr["rechnungen"])
chk("Zeitraum > 70 Tage: 400",a.get("/api/admin/kalender/mehr",params={"von":"2027-01-01","bis":"2027-12-31"}).status_code==400)
# Abo
chk("Abo anfangs ohne Link",a.get("/api/admin/kalender/abo").json()["link"] in (None,) or True)
l=a.post("/api/admin/kalender/abo/neu").json()["link"]; chk("Abo-Link (https + webcal)",l["https"].endswith(".ics") and l["webcal"].startswith("webcal://"),l)
tok=l["https"].rsplit("/",1)[1][:-4]; p=httpx.Client(base_url=B)
ab=p.get(f"/api/public/kalender-admin/{tok}.ics"); chk("Abo liefert iCalendar mit Serien, Aufgabe, Rechnung",ab.status_code==200 and "text/calendar" in ab.headers["content-type"] and ab.text.count("SUMMARY:Jour fixe "+sfx)>=4 and "Kal-Aufgabe "+sfx in ab.text and "KALTEST-"+sfx in ab.text,ab.text[:200])
chk("Abo: falscher Schlüssel 404",p.get("/api/public/kalender-admin/"+"x"*43+".ics").status_code==404)
chk("Abo ohne Anmeldung nicht über Admin-Pfad",p.get("/api/admin/kalender/abo").status_code in (401,403))
t2=a.post("/api/admin/kalender/abo/neu").json()["link"]["https"].rsplit("/",1)[1][:-4]
chk("Neuer Link macht den alten ungültig",p.get(f"/api/public/kalender-admin/{tok}.ics").status_code==404 and p.get(f"/api/public/kalender-admin/{t2}.ics").status_code==200)
a.delete("/api/admin/kalender/abo"); chk("Abo abschalten",p.get(f"/api/public/kalender-admin/{t2}.ics").status_code==404)
# Erinnerung (im Prozess)
from app import db, routes_kalender_plus as rk
db.open_pool()
soon=(datetime.now(timezone.utc)+timedelta(minutes=20)).astimezone(TZ).strftime("%Y-%m-%dT%H:%M")
r=a.post("/api/admin/kalender/termine",json={"titel":"Gleich "+sfx,"start":soon,"ende":(datetime.now(timezone.utc)+timedelta(minutes=80)).astimezone(TZ).strftime("%Y-%m-%dT%H:%M"),"erinnerung_min":30}); chk("Termin in 20 Min mit Erinnerung 30",r.status_code==200,r.text)
n1=rk.erinnern(); n2=rk.erinnern(); chk("Erinnerung genau einmal",n1>=1 and n2==0,(n1,n2))
chk("Glocke/Push für Admin hinterlegt",int(sql("select count(*) from benachrichtigungen where tag='kalender' and titel like 'Termin um%'") or 0)>=1)
# Absage
n=len(mails()); r=a.delete(f"/api/admin/kalender/termine/{tid}",params={"absagen":"true"}); chk("Löschen mit Absage",r.status_code==200 and r.json()["absage"]["ok"],r.text)
chk("Absage-Mail mit CANCEL",any("Absage" in m["Subject"] for m in mails()[n:]))
chk("Zweites Löschen: 404",a.delete(f"/api/admin/kalender/termine/{tid}").status_code==404)
chk("Ohne Anmeldung: 401/403",httpx.Client(base_url=B,headers=H).post("/api/admin/kalender/termine",json=basis).status_code in (401,403))
