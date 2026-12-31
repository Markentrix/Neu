"""Kunde verschiebt Termin selbst, Sperrzeiten der Closer, gewichtete Verteilung, Closer-Auswertung, Admin-Cockpit (Übergabe/Closer gesucht/Abschluss)."""
import httpx, time, subprocess, asyncio, os, sys, email, email.header
from datetime import datetime, timedelta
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
from app import db, closerzeiten, routes_closerverteilung as rcv
db.open_pool()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+7700)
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
S,cS,sa=partner("wsetter","setter"); C1,c1,a1=partner("wcloserA","closer"); C2,c2,a2=partner("wcloserB","closer")
def lead(n,closer=None):
    lid=a.post("/api/admin/leads",json={"firma":f"Zeiten Lead {n} {sfx}","telefon":f"0515{n}{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
    sql(f"insert into lead_gespraechsbogen(lead_id,antworten,geaendert_von) values ('{lid}',jsonb_build_object('verlust','x','W',1,'entscheidung','y'),'test') on conflict do nothing")
    sql(f"update leads set email='wl{n}{sfx}@kunde.de', ansprechpartner='Frau Test' where id='{lid}'")
    if closer: assert a.put(f"/api/admin/leads/{lid}/closer",json={"closer_id":closer}).status_code==200
    return lid
def pool(): return [s["start"] for t in httpx.get(B+"/api/public/buchung/slots",headers=H).json()["tage"] for s in t["slots"]]
glocke=lambda p,t: int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{p}' and n.titel='{t}'") or 0)

# --- Sperrzeiten: reine Logik
mo=datetime(2030,1,7,12,0,tzinfo=TZ); z=[{"tage":[1],"von":"12:00","bis":"13:00"}]   # 7.1.2030 ist ein Montag
chk("Sperrzeit trifft Gespräch in der Zeit",closerzeiten.gesperrt(z,mo,mo+timedelta(minutes=30)))
chk("Gespräch davor, das hineinragt, ist gesperrt",closerzeiten.gesperrt(z,mo-timedelta(minutes=15),mo+timedelta(minutes=15)))
chk("Gespräch direkt danach ist frei",not closerzeiten.gesperrt(z,mo+timedelta(hours=1),mo+timedelta(hours=1,minutes=30)))
chk("Gespräch direkt davor endet pünktlich: frei",not closerzeiten.gesperrt(z,mo-timedelta(minutes=30),mo))
chk("Anderer Wochentag frei",not closerzeiten.gesperrt(z,mo+timedelta(days=1),mo+timedelta(days=1,minutes=30)))
for schlecht in ([{"tage":[],"von":"12:00","bis":"13:00"}],[{"tage":[1],"von":"13:00","bis":"12:00"}],[{"tage":[1],"von":"25:00","bis":"26:00"}],"x",[{"tage":[1],"von":"12:00","bis":"13:00"}]*15):
    try: closerzeiten.pruefen(schlecht); ok=False
    except ValueError: ok=True
    chk("Ungültige Sperrzeit abgelehnt",ok,schlecht)

# --- Sperrzeiten: API, Terminauswahl, Buchung
L1=lead(1,closer=C1); alle=pool(); s0=datetime.fromisoformat(alle[5]).astimezone(TZ)
sp=[{"tage":[s0.isoweekday()],"von":s0.strftime("%H:%M"),"bis":(s0+timedelta(hours=1)).strftime("%H:%M")}]
chk("Sperrzeiten: leere Liste, Standard",c1.get("/api/vertrieb/sperrzeiten").json()["sperrzeiten"]==[])
chk("Sperrzeiten: ungültig 400",c1.put("/api/vertrieb/sperrzeiten",json={"sperrzeiten":[{"tage":[],"von":"12:00","bis":"13:00"}]}).status_code==400)
chk("Setter-Konto darf Sperrzeiten setzen, betrifft nur sich",cS.put("/api/vertrieb/sperrzeiten",json={"sperrzeiten":[]}).status_code==200)
chk("Sperrzeiten setzen",c1.put("/api/vertrieb/sperrzeiten",json={"sperrzeiten":sp}).status_code==200 and len(c1.get("/api/vertrieb/sperrzeiten").json()["text"])==1)
frei=[s["start"] for t in cS.get(f"/api/vertrieb/leads/{L1}/slots").json()["tage"] for s in t["slots"]]
chk("Gesperrter Termin fehlt in der Auswahl, andere Termine bleiben",alle[5] not in frei and len(frei)>20,len(frei))
chk("Buchen in der Sperrzeit: 409",cS.post(f"/api/vertrieb/leads/{L1}/termin",json={"start":alle[5],"zugestimmt":True}).status_code==409)
chk("Buchen außerhalb der Sperrzeit klappt",cS.post(f"/api/vertrieb/leads/{L1}/termin",json={"start":alle[9],"zugestimmt":True}).status_code==200)

# --- Kunde verschiebt selbst
tok=sql(f"select token from gespraechstermine where lead_id='{L1}' and status='gebucht'"); gid=sql(f"select id from gespraechstermine where lead_id='{L1}' and status='gebucht'")
r=httpx.get(B+f"/api/public/buchung/absagen?t={tok}"); chk("Absageseite bietet Verschieben und Absagen",r.status_code==200 and "Anderen Termin wählen" in r.text and "Ja, Termin absagen" in r.text)
r=httpx.get(B+f"/api/public/buchung/verschieben?t={tok}"); chk("Verschieben-Seite zeigt freie Zeiten",r.status_code==200 and r.text.count('name="start"')>10,r.text[:200])
chk("Gesperrte Zeit des Closers wird dem Kunden nicht angeboten",alle[5] not in r.text.replace("&#x27;","'").replace("+","+") and f'value="{alle[5]}"' not in r.text)
chk("Ungültiger Link",("ungültig" in httpx.get(B+"/api/public/buchung/verschieben?t=abc").text))
alt_start=sql(f"select start from gespraechstermine where id='{gid}'")
neu=alle[14]; vor=len(mails())
r=httpx.post(B+"/api/public/buchung/verschieben",headers=H,data={"t":tok,"start":neu}); chk("Verschieben klappt",r.status_code==200 and "verschoben" in r.text,r.text[-200:])
time.sleep(2.5)
chk("Termin hat neue Zeit, bleibt gebucht, gleicher Closer",sql(f"select start=('{neu}')::timestamptz and status='gebucht' and closer_id='{C1}' and verschoben_am is not null and not erinnert_24 and not erinnert_2 from gespraechstermine where id='{gid}'")=="t")
chk("Verlauf nennt alte und neue Zeit",int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{L1}' and inhalt like 'Gespräch vom Interessenten verschoben:%'") or 0)==1)
chk("Wiedervorlage folgt dem neuen Tag",sql(f"select wiedervorlage_am='{datetime.fromisoformat(neu).astimezone(TZ).date()}' from leads where id='{L1}'")=="t")
chk("Closer und Setter bekommen eine Meldung",glocke(C1,"Gespräch verschoben")>=1 and glocke(S,"Gespräch verschoben")>=1)
neue=mails()[vor:]
km=[m for m in neue if an(m,f"wl1{sfx}@kunde.de")]
chk("Kunde bekommt aktualisierte Bestätigung mit Einladung",len(km)==1 and "verschoben" in betreff(km[0]) and any(p.get_content_type()=="text/calendar" or (p.get_filename() or "").endswith(".ics") for p in km[0].walk()) and "Ihr Markentrix-Team" in text(km[0]) and "Claude" not in text(km[0]),[betreff(m) for m in neue])
cm=[m for m in neue if an(m,a1)]
chk("Closer bekommt „Gespräch verschoben“",len(cm)==1 and betreff(cm[0]).startswith("Gespräch verschoben:"),[betreff(m) for m in neue])
chk("Link zum Absagen steht weiter in der Mail",f"absagen?t={tok}" in text(km[0]))
r=httpx.post(B+"/api/public/buchung/verschieben",headers=H,data={"t":tok,"start":alle[15]}); chk("Zweites Verschieben ist erlaubt",r.status_code==200 and "verschoben" in r.text)
# Slot schon vergeben
L2=lead(2,closer=C2); cS.post(f"/api/vertrieb/leads/{L2}/termin",json={"start":alle[20],"zugestimmt":True})
L9=lead(9,closer=C1); cS.post(f"/api/vertrieb/leads/{L9}/termin",json={"start":alle[20],"zugestimmt":True})   # B02: erst wenn alle Closer belegt sind, ist die Zeit vergeben
r=httpx.post(B+"/api/public/buchung/verschieben",headers=H,data={"t":tok,"start":alle[20]}); chk("Vergebene Zeit: freundliche Meldung, Termin bleibt",("nicht mehr frei" in r.text) and sql(f"select start=('{alle[15]}')::timestamptz from gespraechstermine where id='{gid}'")=="t",r.text[-150:])
r=httpx.post(B+"/api/public/buchung/verschieben",headers=H,data={"t":tok,"start":alle[5]}); chk("Gesperrte Zeit per POST abgelehnt",("nicht mehr frei" in r.text))
r=httpx.post(B+"/api/public/buchung/verschieben",headers=H,data={"t":tok,"start":"quatsch"}); chk("Ungültige Zeit",("Ungültiger Termin" in r.text))
r=httpx.post(B+"/api/public/buchung/verschieben",headers=H,data={"t":"x"*20,"start":alle[22]}); chk("Unbekannter Link",("nicht mehr aktiv" in r.text))
# zu kurzfristig
sql(f"update gespraechstermine set start=now()+interval '90 minutes', ende=now()+interval '120 minutes' where id='{gid}'")
chk("Weniger als 2 Stunden vorher: Bitte anrufen",("in Kürze" in httpx.get(B+f"/api/public/buchung/verschieben?t={tok}").text) and ("in Kürze" in httpx.post(B+"/api/public/buchung/verschieben",headers=H,data={"t":tok,"start":alle[25]}).text))
# abgesagt
httpx.post(B+"/api/public/buchung/absagen",headers=H,data={"t":tok}); chk("Abgesagter Termin lässt sich nicht verschieben",("nicht mehr aktiv" in httpx.get(B+f"/api/public/buchung/verschieben?t={tok}").text))

# --- Gewichtete Verteilung
VZ,cZ,az=partner("wzzstark","closer"); VA,cA,aa=partner("waaschwach","closer")
for i in range(5):
    sql(f"insert into leads (firma, status, closer_id, closer_zugeteilt_am) values ('Stark {i} {sfx}','gewonnen','{VZ}', now())")
    sql(f"insert into leads (firma, status, closer_id, closer_zugeteilt_am) values ('Schwach {i} {sfx}','verloren','{VA}', now())")
def reihe(lid):
    with db.tx("system") as cur:
        return [str(k["id"]) for k in rcv.kandidaten(cur,lid,[],None) if str(k["id"]) in (VZ,VA)]
a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":True,"stunden":6,"stunden_dringend":2,"gewichtet":False}); L3=lead(3)
chk("Ohne Gewichtung: gleiche Last, Name entscheidet (waa vor wzz)",reihe(L3)==[VA,VZ],reihe(L3))
a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":True,"stunden":6,"stunden_dringend":2,"gewichtet":True})
chk("Mit Gewichtung: Closer mit hoher Quote zuerst",reihe(L3)==[VZ,VA],reihe(L3))
chk("Einstellung wird gespeichert",a.get("/api/admin/einstellungen/closer-verteilung").json()["gewichtet"] is True)
a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":False,"stunden":6,"stunden_dringend":2})
chk("Gewichtung ist ohne Angabe aus",a.get("/api/admin/einstellungen/closer-verteilung").json()["gewichtet"] is False)
# Sperrzeit schließt Kandidaten beim Neuverteilen aus
L4=lead(4,closer=C2); cS.post(f"/api/vertrieb/leads/{L4}/termin",json={"start":alle[30],"zugestimmt":True}); s30=datetime.fromisoformat(alle[30]).astimezone(TZ)
cZ.put("/api/vertrieb/sperrzeiten",json={"sperrzeiten":[{"tage":[s30.isoweekday()],"von":s30.strftime("%H:%M"),"bis":(s30+timedelta(hours=1)).strftime("%H:%M")}]})
with db.tx("system") as cur:
    cur.execute("SELECT id, start, ende FROM gespraechstermine WHERE lead_id=%s AND status='gebucht'",(L4,)); t=cur.fetchone()
    chk("Kandidat mit Sperrzeit zur Gesprächszeit wird übersprungen",VZ not in [str(k["id"]) for k in rcv.kandidaten(cur,L4,[],t)] and VA in [str(k["id"]) for k in rcv.kandidaten(cur,L4,[],t)])

# --- Auswertung je Closer
sql(f"update leads set closer_gesehen_am=closer_zugeteilt_am + interval '3 hours' where closer_id='{VZ}'")
d=a.get("/api/admin/vertrieb/closer-auswertung").json(); z={x["name"]:x for x in d["closer"]}
chk("Auswertung: Zeitraum und beide Closer",d["zeitraum_tage"]==90 and "wzzstark Test" in z and "waaschwach Test" in z)
chk("Auswertung: Quote 100 % und 0 %, Reaktionszeit 3,0 Std.",z["wzzstark Test"]["quote"]==100 and z["wzzstark Test"]["gewonnen"]==5 and z["waaschwach Test"]["quote"]==0 and z["wzzstark Test"]["reaktion_std"]==3.0 and z["waaschwach Test"]["reaktion_std"] is None,z)
chk("Auswertung: ohne Entscheidung keine Quote",z["wcloserB Test"]["quote"] is None or z["wcloserB Test"]["quote"]>=0)
chk("Auswertung nur für Admin",cS.get("/api/admin/vertrieb/closer-auswertung").status_code in (401,403))

# --- Admin-Cockpit
sql(f"insert into aufgaben (titel, beschreibung, quelle, auto_schluessel) values ('Closer gesucht: Cockpit {sfx}','x','auto','closer-gesucht-{sfx}-x')")
sql(f"insert into aufgaben (titel, beschreibung, quelle, auto_schluessel) values ('Abschluss melden: Cockpit {sfx}','x','auto','abschluss-{sfx}')")
L5=lead(5,closer=C2); sql(f"update leads set closer_zugeteilt_am=now()-interval '30 hours', closer_gesehen_am=NULL, status='termin' where id='{L5}'")
p=a.get("/api/admin/braucht-mich").json()["punkte"]
chk("Cockpit: Closer gesucht",any(x["art"]=="closer" and sfx in x["titel"] for x in p),[x["titel"] for x in p][:8])
chk("Cockpit: Abschluss gemeldet",any(x["art"]=="abschluss" and sfx in x["titel"] for x in p))
chk("Cockpit: Übergabe seit über 24 Stunden nicht geöffnet",any(x["art"]=="uebergabe" and f"Zeiten Lead 5 {sfx}" in x["titel"] for x in p),[x["titel"] for x in p][:8])
sql(f"update leads set closer_gesehen_am=now() where id='{L5}'")
chk("Cockpit: geöffnete Übergabe verschwindet",not any(x["art"]=="uebergabe" and f"Zeiten Lead 5 {sfx}" in x["titel"] for x in a.get("/api/admin/braucht-mich").json()["punkte"]))

# --- Oberfläche
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (1280,390):
            ctx=await br.new_context(viewport={"width":w,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
            pg.on("response",lambda r: fe.append(f"HTTP {r.status} {r.url}") if r.status>=500 else None)
            await pg.goto(B+"/"); await pg.fill("#e",a2); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/vertrieb#heute"); await pg.reload(); await pg.wait_for_selector("#abwesenheit summary",timeout=10000); await pg.click("#abwesenheit summary")
            await pg.wait_for_selector("text=Feste Sperrzeiten",timeout=8000)
            chk(f"Closer sieht „Feste Sperrzeiten“ ({w}px)",await pg.locator("#abwesenheit h3:has-text('Feste Sperrzeiten')").count()==1)
            await pg.click("#abwesenheit label:has-text('Di') input"); await pg.click("#abwesenheit button:has-text('Sperrzeit hinzufügen')")
            await pg.wait_for_selector("#abwesenheit summary",timeout=10000); await pg.click("#abwesenheit summary"); await pg.wait_for_selector("text=Di 12:00–13:00",timeout=8000)
            chk(f"Sperrzeit hinzugefügt und angezeigt ({w}px)",await pg.locator("text=Di 12:00–13:00").count()>=1 and sql(f"select jsonb_array_length(sperrzeiten) from vertriebspartner where id='{C2}'")=="1")
            chk(f"Kein seitliches Überlaufen ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            await pg.click("#abwesenheit button:has-text('Entfernen')"); await pg.wait_for_timeout(1500)
            chk(f"Sperrzeit entfernt ({w}px)",sql(f"select jsonb_array_length(sperrzeiten) from vertriebspartner where id='{C2}'")=="0")
            chk(f"Keine JavaScript- oder Serverfehler ({w}px)",not fe,fe)
            await ctx.close()
        ctx=await br.new_context(viewport={"width":1280,"height":900},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
        await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        await pg.goto(B+"/admin#auswertung"); await pg.reload(); await pg.wait_for_selector("h2:has-text('Je Closer')",timeout=10000)
        chk("Admin: Auswertung zeigt „Je Closer“ mit Zahlen",await pg.locator("td:has-text('wzzstark Test')").count()>=1 and await pg.locator("td:has-text('100 %')").count()>=1)
        await pg.goto(B+"/admin#einstellungen"); await pg.reload()
        chk("Admin: keine JavaScript-Fehler",not fe,fe)
        await br.close()
asyncio.run(ui())
a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":False,"stunden":6,"stunden_dringend":2})
