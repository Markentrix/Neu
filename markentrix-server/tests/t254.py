"""Closer-Neuverteilung (Ablehnen, keine Reaktion, Abwesenheit), Termine nach Abwesenheit, Kunde war nicht da, Abschluss melden, Meldung 10 Minuten vorher, Leadliste, Oberfläche."""
import httpx, time, subprocess, asyncio, os, sys, email, email.header
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}; TZ=ZoneInfo("Europe/Berlin")
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def betreff(m): return "".join(t.decode(c or "utf8") if isinstance(t,bytes) else t for t,c in email.header.decode_header(m["Subject"] or ""))
def an(m,adr): return adr in str(m["To"])
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
    return ""
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, closerablauf, routes_closerverteilung as rcv
db.open_pool()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+5600)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
E={"aktiv":True,"dauer":30,"tage":14,"von":"09:00","bis":"17:00","wochentage":[1,2,3,4,5,6,7],"vorlauf_std":0,"ort":"Telefon","erlaubte_seiten":"markentrix.de, www.markentrix.de"}
assert a.put("/api/admin/einstellungen/buchung",json=E).status_code==200
def partner(name,rolle):
    adr=f"{name}{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} Test","email":adr,"status":"aktiv"}).json()["id"]
    sql(f"update vertriebspartner set unterrolle='{rolle}', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
    t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"}); c=httpx.Client(base_url=B,headers=H,timeout=90)
    assert c.post("/api/login",json={"email":adr,"password":"CloserPasswort2026x"}).status_code==200
    return pid,c,adr
S,cS,sa=partner("vsetter","setter"); C1,c1,a1=partner("vcloserA","closer"); C2,c2,a2=partner("vcloserB","closer"); C3,c3,a3=partner("vcloserC","closer")
sql(f"update vertriebspartner set unterrolle='setter' where unterrolle in ('closer','beides') and id not in ('{C1}','{C2}','{C3}')")   # andere Closer aus früheren Tests stören die Auswahl
def lead(n,closer=None,mit_termin=False,mail=True):
    lid=a.post("/api/admin/leads",json={"firma":f"Verteil Lead {n} {sfx}","telefon":f"0514{n}{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
    sql(f"insert into lead_gespraechsbogen(lead_id,antworten,geaendert_von) values ('{lid}',jsonb_build_object('verlust','x','W',1,'entscheidung','y'),'test') on conflict do nothing")
    if mail: sql(f"update leads set email='vl{n}{sfx}@kunde.de', ansprechpartner='Herr Test' where id='{lid}'")
    if closer: assert a.put(f"/api/admin/leads/{lid}/closer",json={"closer_id":closer}).status_code==200
    if mit_termin:
        d=httpx.get(B+"/api/public/buchung/slots",headers=H).json(); alle=[s["start"] for t in d["tage"] for s in t["slots"]]
        r=cS.post(f"/api/vertrieb/leads/{lid}/termin",json={"start":alle[10+n],"zugestimmt":True}); assert r.status_code==200,r.text
    return lid
glocke=lambda p,t: int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{p}' and n.titel='{t}'") or 0)
akt_closer=lambda lid: sql(f"select coalesce(closer_id::text,'-') from leads where id='{lid}'")
termin_closer=lambda lid: sql(f"select coalesce(closer_id::text,'-') from gespraechstermine where lead_id='{lid}' and status='gebucht'")

# --- Einstellung
e=a.get("/api/admin/einstellungen/closer-verteilung").json(); chk("Neuverteilung standardmäßig aus",e["aktiv"] is False and e["stunden"]==6 and e["stunden_dringend"]==2,e)
chk("Ungültige Stunden 422",a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":True,"stunden":0,"stunden_dringend":2}).status_code==422 and a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":True,"stunden":6,"stunden_dringend":99}).status_code==422)
chk("Vertriebler kommt nicht an die Einstellung",cS.get("/api/admin/einstellungen/closer-verteilung").status_code in (401,403))

# --- Ablehnen bei ausgeschalteter Verteilung: Aufgabe statt Automatik
L1=lead(1,closer=C1,mit_termin=True); c1.get(f"/api/vertrieb/leads/{L1}")
chk("Termin gehört C1",termin_closer(L1)==C1)
chk("Ungültiger Grund 400",c1.post(f"/api/vertrieb/leads/{L1}/closer-abgeben",json={"grund":"xyz"}).status_code==400)
chk("Fremder Closer kann nicht abgeben (404)",c2.post(f"/api/vertrieb/leads/{L1}/closer-abgeben",json={"grund":"zeit"}).status_code==404)
chk("Setter kann nicht als Closer abgeben (404)",cS.post(f"/api/vertrieb/leads/{L1}/closer-abgeben",json={"grund":"zeit"}).status_code==404)
r=c1.post(f"/api/vertrieb/leads/{L1}/closer-abgeben",json={"grund":"zeit"}); chk("Abgeben bei ausgeschalteter Verteilung: niemand gewählt",r.status_code==200 and r.json()["neu"] is None,r.text)
chk("Lead und Termin ohne Closer, Aufgabe für Markentrix",akt_closer(L1)=="-" and termin_closer(L1)=="-" and sql(f"select count(*) from aufgaben where auto_schluessel='closer-gesucht-{L1}-{C1}'")=="1")
chk("Verlauf nennt den Vorgang",int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{L1}' and inhalt like 'Kein anderer Closer zugeteilt%'") or 0)==1)

# --- Verteilung an: Ablehnen geht an den nächsten
assert a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":True,"stunden":6,"stunden_dringend":2}).status_code==200
for i in range(3): sql(f"insert into leads (firma, status, closer_id, closer_gesehen_am) values ('Last {i} {sfx}','kontaktiert','{C3}', now())")   # C3 hat 3 offene Leads, C2 keinen
L2=lead(2,closer=C1,mit_termin=True); vor=len(mails())
r=c1.post(f"/api/vertrieb/leads/{L2}/closer-abgeben",json={"grund":"krank"}); chk("Abgeben: nächster Closer wird gewählt",r.status_code==200 and r.json()["neu"]=="vcloserB Test",r.text)
chk("Wenigste offene Leads gewinnt (C2 statt C3)",akt_closer(L2)==C2)
chk("Termin zieht mit um",termin_closer(L2)==C2)
chk("Neuer Closer: nicht gesehen, frisch zugeteilt",sql(f"select closer_gesehen_am is null and uebergabe_erinnert=false and closer_zugeteilt_am > now() - interval '1 minute' from leads where id='{L2}'")=="t")
time.sleep(2.5)
chk("Neuer Closer bekommt Meldung und Mail mit Einladung",glocke(C2,"Neue Übergabe")>=1 and any(an(m,a2) and betreff(m).startswith("Gespräch für dich: Verteil Lead 2") for m in mails()[vor:]))
chk("Setter erfährt den Wechsel",glocke(S,"Closer gewechselt")>=1)
chk("Verlauf und Wechsel-Protokoll",int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{L2}' and inhalt like 'Closer gewechselt: vcloserA Test hat abgelehnt (krank)%'") or 0)==1 and sql(f"select count(*) from closer_wechsel where lead_id='{L2}' and von_closer='{C1}' and art='abgelehnt'")=="1")
chk("C1 hat den Lead nicht mehr",c1.get(f"/api/vertrieb/leads/{L2}").status_code==404)
chk("Kunde ohne vorherige Namensnennung: keine Kunden-Mail",not any(an(m,f"vl2{sfx}@kunde.de") and "führt" in text(m) and "gewechselt" in text(m) for m in mails()[vor:]))
# C2 reicht weiter: C1 darf nicht wieder dran sein, C3 übernimmt
r=c2.post(f"/api/vertrieb/leads/{L2}/closer-abgeben",json={"grund":"zeit"}); chk("Zweite Abgabe: C3 (C1 und C2 sind raus)",r.json()["neu"]=="vcloserC Test" and akt_closer(L2)==C3,r.text)
r=c3.post(f"/api/vertrieb/leads/{L2}/closer-abgeben",json={"grund":"zeit"}); chk("Dritte Abgabe: niemand mehr frei",r.json()["neu"] is None and akt_closer(L2)=="-",r.text)
chk("Aufgabe „Closer gesucht“ für Markentrix",sql(f"select count(*) from aufgaben where auto_schluessel like 'closer-gesucht-{L2}-%'")=="1")

# --- Kunde kannte den Namen: Korrektur-Mail beim Wechsel
L3=lead(3,closer=C1)
a.put(f"/api/admin/leads/{L3}/closer",json={"closer_id":None}); a.put(f"/api/admin/leads/{L3}/closer",json={"closer_id":C1})
d=httpx.get(B+"/api/public/buchung/slots",headers=H).json(); alle=[s["start"] for t in d["tage"] for s in t["slots"]]
r=cS.post(f"/api/vertrieb/leads/{L3}/termin",json={"start":alle[20],"zugestimmt":True}); chk("Buchung mit bekanntem Closer",r.status_code==200 and r.json()["closer"]=="vcloserA Test",r.text)
chk("Verlauf: Kunde kennt den Namen",int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{L3}' and inhalt like 'Mail an den Kunden:%'") or 0)==1)
time.sleep(2.5); vor=len(mails()); c1.post(f"/api/vertrieb/leads/{L3}/closer-abgeben",json={"grund":"zeit"}); time.sleep(2.5)
km=[m for m in mails()[vor:] if an(m,f"vl3{sfx}@kunde.de")]
chk("Kunde bekommt eine Korrektur mit dem neuen Namen",len(km)==1 and "vcloserB Test von Markentrix" in text(km[0]) and "Claude" not in text(km[0]),[text(m)[:100] for m in km])

# --- Abwesenheit
chk("Abwesenheit: nur Beginn 400",c2.put("/api/vertrieb/abwesenheit",json={"von":str(date.today()),"bis":None}).status_code==400)
chk("Abwesenheit: Ende vor Beginn 400",c2.put("/api/vertrieb/abwesenheit",json={"von":str(date.today()+timedelta(days=3)),"bis":str(date.today())}).status_code==400)
r=c2.put("/api/vertrieb/abwesenheit",json={"von":str(date.today()),"bis":str(date.today()+timedelta(days=2))}); chk("Abwesenheit gesetzt",r.status_code==200 and c2.get("/api/vertrieb/abwesenheit").json()["aktiv"] is True)
L4=lead(4,closer=C1,mit_termin=True); r=c1.post(f"/api/vertrieb/leads/{L4}/closer-abgeben",json={"grund":"zeit"})
chk("Abwesender C2 wird übersprungen (C3)",r.json()["neu"]=="vcloserC Test",r.text)
c3.put("/api/vertrieb/abwesenheit",json={"von":str(date.today()),"bis":str(date.today()+timedelta(days=2))})
L5=lead(5,closer=C1); r=c1.post(f"/api/vertrieb/leads/{L5}/closer-abgeben",json={"grund":"zeit"}); chk("Alle anderen abwesend: niemand gewählt",r.json()["neu"] is None,r.text)
chk("Abwesenheit aufheben",c2.put("/api/vertrieb/abwesenheit",json={"von":None,"bis":None}).status_code==200 and c2.get("/api/vertrieb/abwesenheit").json()["aktiv"] is False)
c3.put("/api/vertrieb/abwesenheit",json={"von":None,"bis":None})

# --- Termine nach Abwesenheit des Closers (Setter sieht nur Tage, an denen er da ist)
L6=lead(6,closer=C1); c1.put("/api/vertrieb/abwesenheit",json={"von":str(date.today()),"bis":str(date.today()+timedelta(days=4))})
tage=[t["datum"] for t in cS.get(f"/api/vertrieb/leads/{L6}/slots").json()["tage"]]
sperr={str(date.today()+timedelta(days=i)) for i in range(5)}
chk("Keine Termine an Abwesenheitstagen, spätere Tage da",tage and not (set(tage)&sperr) and any(t not in sperr for t in tage),tage[:6])
pool=httpx.get(B+"/api/public/buchung/slots",headers=H).json(); frueh=[s["start"] for t in pool["tage"] if t["datum"] in sperr for s in t["slots"]]
if frueh: chk("Buchen an Abwesenheitstag: 409",cS.post(f"/api/vertrieb/leads/{L6}/termin",json={"start":frueh[0],"zugestimmt":True}).status_code==409)
else: chk("Buchen an Abwesenheitstag (Pool hat in dem Zeitraum keine freien Zeiten, übersprungen)",True)
c1.put("/api/vertrieb/abwesenheit",json={"von":None,"bis":None})

# --- Job: keine Reaktion
assert a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":True,"stunden":6,"stunden_dringend":2}).status_code==200
morgen=(datetime.now(TZ)+timedelta(days=1)).replace(hour=12,minute=0,second=0,microsecond=0)
def zugeteilt(lid,std_vor): sql(f"update leads set closer_zugeteilt_am='{(morgen-timedelta(hours=std_vor)).isoformat()}', closer_gesehen_am=NULL where id='{lid}'")
J1=lead(7,closer=C1); zugeteilt(J1,3)                 # 3 Arbeitsstunden, kein Termin: Grenze 6, bleibt
J2=lead(8,closer=C1); zugeteilt(J2,3)                 # 3 Arbeitsstunden, Gespräch in 5 Stunden: Grenze 2, geht weiter
sql(f"insert into gespraechstermine (start, ende, name, email, lead_id, token, closer_id) values ('{(morgen+timedelta(hours=5)).isoformat()}','{(morgen+timedelta(hours=5, minutes=30)).isoformat()}','Herr Test','vl8{sfx}@kunde.de','{J2}','tok{sfx}j2','{C1}')")
J3=lead(9,closer=C1); zugeteilt(J3,28)                 # 8 Arbeitsstunden: geht weiter
J4=lead(10,closer=C1); zugeteilt(J4,28); sql(f"update leads set closer_gesehen_am=now() where id='{J4}'")   # gesehen: bleibt
rcv.auto_lauf(stunde=22,jetzt=morgen.replace(hour=22)); chk("Nachts nichts",all(akt_closer(x)==C1 for x in (J1,J2,J3,J4)))
rcv.auto_lauf(stunde=12,jetzt=morgen); time.sleep(1)
chk("Zu kurz gewartet ohne Termin: bleibt",akt_closer(J1)==C1)
chk("Gespräch in unter 24 Stunden: kürzere Frist, geht weiter",akt_closer(J2)!=C1 and akt_closer(J2)!="-",akt_closer(J2))
chk("Lange gewartet: geht weiter, Wechsel „keine Reaktion“ protokolliert",akt_closer(J3)!=C1 and sql(f"select count(*) from closer_wechsel where lead_id='{J3}' and art='keine_reaktion'")=="1")
chk("Gesehene Übergabe bleibt",akt_closer(J4)==C1)
chk("Alter Closer wird informiert",glocke(C1,"Lead weitergegeben")>=2)
sql(f"update leads set closer_zugeteilt_am='{(morgen-timedelta(hours=1)).isoformat()}' where id='{J3}'")   # frisch zugeteilt, unabhängig von der Tageszeit des Testlaufs
rcv.auto_lauf(stunde=12,jetzt=morgen); chk("Zweiter Lauf ändert nichts",sql(f"select count(*) from closer_wechsel where lead_id='{J3}'")=="1")
chk("Arbeitsstunden zählen nachts nicht",rcv._arbeitsstunden(morgen.replace(hour=18),morgen.replace(hour=18)+timedelta(hours=16))==4 and rcv._arbeitsstunden(morgen,morgen+timedelta(hours=3))==3)
J5=lead(11,closer=C1); sql(f"update leads set closer_zugeteilt_am=now(), closer_gesehen_am=NULL where id='{J5}'")
c1.put("/api/vertrieb/abwesenheit",json={"von":str(date.today()),"bis":str(date.today()+timedelta(days=1))}); rcv.auto_lauf(stunde=12); time.sleep(1)
chk("Closer abwesend: Lead geht sofort weiter (Art „abwesend“)",akt_closer(J5)!=C1 and sql(f"select count(*) from closer_wechsel where lead_id='{J5}' and art='abwesend'")=="1")
c1.put("/api/vertrieb/abwesenheit",json={"von":None,"bis":None})
J6=lead(12,closer=C1); zugeteilt(J6,28); a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":False,"stunden":6,"stunden_dringend":2}); rcv.auto_lauf(stunde=12,jetzt=morgen)
chk("Ausgeschaltet: nichts passiert",akt_closer(J6)==C1)

# --- Kunde war nicht da
N1=lead(13,closer=C2,mit_termin=True); vor=len(mails())
r=cS.post(f"/api/vertrieb/leads/{N1}/neu-terminieren"); chk("Neu terminieren klappt",r.status_code==200,r.text)
time.sleep(2.5)
chk("Termin freigegeben, Lead morgen wieder dran",sql(f"select count(*) from gespraechstermine where lead_id='{N1}' and status='gebucht'")=="0" and sql(f"select wiedervorlage_am=current_date+1 from leads where id='{N1}'")=="t")
chk("Kunde bekommt den Buchungslink",any(an(m,f"vl13{sfx}@kunde.de") and "/buchen" in text(m) and "Ihr Markentrix-Team" in text(m) for m in mails()[vor:]))
chk("Zweites Mal: kein Termin mehr (404)",cS.post(f"/api/vertrieb/leads/{N1}/neu-terminieren").status_code==404)
N2=lead(14,mit_termin=True,closer=C2); sql(f"update leads set abgemeldet=true where id='{N2}'")
chk("Abgemeldeter Lead: keine Mail, 400",c2.post(f"/api/vertrieb/leads/{N2}/neu-terminieren").status_code==400)
N3=lead(15,mail=False); chk("Ohne E-Mail: 400",cS.post(f"/api/vertrieb/leads/{N3}/neu-terminieren").status_code==400)
chk("Fremder Vertriebler: 404",c3.post(f"/api/vertrieb/leads/{N1}/neu-terminieren").status_code==404)

# --- Abschluss melden
A1=lead(16,closer=C2); r=c2.post(f"/api/vertrieb/leads/{A1}/abschluss-melden",json={"notiz":"Paket Wachstum"}); chk("Abschluss gemeldet",r.status_code==200,r.text)
c2.post(f"/api/vertrieb/leads/{A1}/abschluss-melden",json={"notiz":"nochmal"})
chk("Genau eine Aufgabe für Markentrix, Status unverändert",sql(f"select count(*) from aufgaben where auto_schluessel='abschluss-{A1}'")=="1" and sql(f"select status from leads where id='{A1}'")!="gewonnen")
chk("Notiz im Verlauf",int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{A1}' and inhalt like 'Abschluss gemeldet%Paket Wachstum%'") or 0)==1)
sql(f"update leads set status='verloren' where id='{A1}'"); chk("Verlorener Lead: 400",c2.post(f"/api/vertrieb/leads/{A1}/abschluss-melden",json={}).status_code==400)
chk("Fremder Vertriebler: 404",c3.post(f"/api/vertrieb/leads/{lead(17,closer=C2)}/abschluss-melden",json={}).status_code==404)

# --- Meldung 10 Minuten vorher
G=lead(18,closer=C2); sql(f"insert into gespraechstermine (start, ende, name, email, lead_id, token, closer_id) values (now()+interval '6 minutes', now()+interval '36 minutes','Herr Test','vl18{sfx}@kunde.de','{G}','tok{sfx}g','{C2}')")
n0=glocke(C2,"Gespräch in 10 Minuten"); closerablauf.gespraech_gleich(); closerablauf.gespraech_gleich()
chk("Zehn Minuten vorher: genau eine Meldung",glocke(C2,"Gespräch in 10 Minuten")==n0+1)
sql(f"insert into gespraechstermine (start, ende, name, email, lead_id, token, closer_id) values (now()+interval '3 hours', now()+interval '3 hours 30 minutes','Herr Test','vl18{sfx}@kunde.de','{G}','tok{sfx}h','{C2}')")
closerablauf.gespraech_gleich(); chk("Gespräch in 3 Stunden: noch keine Meldung",glocke(C2,"Gespräch in 10 Minuten")==n0+1)

# --- Leadliste
V=lead(19,closer=C2,mit_termin=True)
ls=cS.get("/api/vertrieb/leadsuche").json()["leads"]; z=[x for x in ls if x["id"]==V]
chk("Setter sieht Closer und Termin in der Liste",z and z[0]["closer_name"]=="vcloserB Test" and z[0]["termin_am"] and z[0]["als_closer"] is False,z)
lc=c2.get("/api/vertrieb/leadsuche").json(); z=[x for x in lc["leads"] if x["id"]==V]
chk("Closer sieht seine Leads in „Meine Leads“ mit Setter",z and z[0]["als_closer"] is True and z[0]["setter_name"]=="vsetter Test",z)
chk("Zähler des Closers zählt seine Leads",sum(lc["zaehler"].values())>=1)

# --- Oberfläche
U=lead(20,closer=C1,mit_termin=True); sql(f"update leads set email='vl20{sfx}@kunde.de' where id='{U}'")
cS.put(f"/api/vertrieb/leads/{U}/gespraechsbogen",json={"W":"3000","entscheidung":"Chef","verlust":"Anfragen gehen abends unter","A":"5","u_einwaende":"Zu teuer"})
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (1280,390):
            ctx=await br.new_context(viewport={"width":w,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
            pg.on("response",lambda r: fe.append(f"HTTP {r.status} {r.url}") if r.status>=500 else None)
            await pg.goto(B+"/"); await pg.fill("#e",a1); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/vertrieb#heute"); await pg.reload()
            await pg.wait_for_selector("#abwesenheit",timeout=10000)
            chk(f"Heute: Abwesenheitskarte für Closer ({w}px)",await pg.locator("#abwesenheit summary:has-text('Abwesend?')").count()==1)
            chk(f"Kein seitliches Überlaufen Heute ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            await pg.goto(B+f"/vertrieb#lead/{U}"); await pg.reload(); await pg.wait_for_selector("ol.ablaufleiste",timeout=10000)
            await pg.wait_for_selector("text=Was weh tut",timeout=10000)
            chk(f"Kurzkarte: Wer, Was weh tut, Einwand ({w}px)",await pg.locator("text=Anfragen gehen abends unter").count()>=1 and await pg.locator("text=Zu teuer").count()>=1)
            chk(f"Knopf „Kann ich nicht übernehmen“ ({w}px)",await pg.locator("button:has-text('Kann ich nicht übernehmen')").count()==1)
            chk(f"Kein seitliches Überlaufen Kurzkarte ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            await pg.click("ol.ablaufleiste button:has-text('Ergebnis')"); await pg.wait_for_selector(".ergebnisraster",timeout=10000)
            knoepfe=await pg.locator(".ergebnisraster button").all_inner_texts()
            chk(f"Vier große Ergebnis-Knöpfe ({w}px)",len(knoepfe)==4 and any("Angebot" in k for k in knoepfe) and any("Bedenkzeit" in k for k in knoepfe) and any("Kein Interesse" in k for k in knoepfe) and any("sagt Ja" in k for k in knoepfe),knoepfe)
            chk(f"Kein seitliches Überlaufen Ergebnis ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            if w==1280:
                await pg.click(".ergebnisraster button:has-text('sagt Ja')"); await pg.wait_for_selector("button:has-text('Markentrix informieren')",timeout=8000)
                await pg.click("button:has-text('Markentrix informieren')"); await pg.wait_for_selector("ol.ablaufleiste button.on:has-text('Abschluss')",timeout=10000)
                chk("„Kunde sagt Ja“ meldet an Markentrix und springt zum Abschluss",sql(f"select count(*) from aufgaben where auto_schluessel='abschluss-{U}'")=="1")
            else:
                await pg.click("ol.ablaufleiste button:has-text('Übergabe lesen')"); await pg.click("button:has-text('Kann ich nicht übernehmen')"); await pg.wait_for_selector("button:has-text('Abgeben')",timeout=8000)
                await pg.click("button:has-text('Abgeben')")
                await pg.wait_for_function("location.hash==='#heute'",timeout=10000)
                chk("Abgeben im Browser: Lead ist weg, Wechsel protokolliert",akt_closer(U)!=C1 and sql(f"select count(*) from closer_wechsel where lead_id='{U}' and von_closer='{C1}'")=="1")
            chk(f"Keine JavaScript- oder Serverfehler ({w}px)",not fe,fe)
            await ctx.close()
        # Setter: Spalte „Gespräch“
        ctx=await br.new_context(viewport={"width":1280,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
        await pg.goto(B+"/"); await pg.fill("#e",sa); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        await pg.goto(B+"/vertrieb#leads"); await pg.reload(); await pg.wait_for_selector("th:has-text('Gespräch')",timeout=10000)
        chk("Setter-Liste: Spalte „Gespräch“ nennt den Closer",await pg.locator("td:has-text('bei vcloserB Test')").count()>=1)
        chk("Keine JavaScript-Fehler (Setter-Liste)",not fe,fe)
        await br.close()
asyncio.run(ui())
a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":False,"stunden":6,"stunden_dringend":2})
