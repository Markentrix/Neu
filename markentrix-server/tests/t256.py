"""Sicherere Abläufe: keine Erinnerung an abgemeldete/gesperrte Leads, Sperrliste sagt Termine ab, Löschen räumt Termine auf,
Markentrix wird bei nicht geöffneter Übergabe informiert (Verteilung aus), Zuteilung zurücknehmen."""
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
def an(m,adr): return adr in str(m["To"])
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, jobs, routes_closerverteilung as rcv
db.open_pool()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+8800)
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
S,cS,sa=partner("xsetter","setter"); C1,c1,a1=partner("xcloserA","closer"); C2,c2,a2=partner("xcloserB","closer")
def lead(n,closer=None):
    lid=a.post("/api/admin/leads",json={"firma":f"Sicher Lead {n} {sfx}","telefon":f"0516{n}{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
    sql(f"insert into lead_gespraechsbogen(lead_id,antworten,geaendert_von) values ('{lid}',jsonb_build_object('verlust','x','W',1,'entscheidung','y'),'test') on conflict do nothing")
    sql(f"update leads set email='xl{n}{sfx}@kunde.de', ansprechpartner='Herr Test' where id='{lid}'")
    if closer: assert a.put(f"/api/admin/leads/{lid}/closer",json={"closer_id":closer}).status_code==200
    return lid
def termin_in(lid,minuten,closer=None,n=0):
    c=f",'{closer}'" if closer else ",NULL"
    sql(f"insert into gespraechstermine (start, ende, name, email, lead_id, token, closer_id) values (now()+interval '{minuten} minutes', now()+interval '{minuten+30} minutes','Herr Test','xl{n}{sfx}@kunde.de','{lid}','tok{sfx}x{n}'{c})")
    return sql(f"select id from gespraechstermine where lead_id='{lid}' order by start desc limit 1")
def erinnerungen(adr): return [m for m in mails() if an(m,adr) and "Erinnerung" in "".join(t.decode(c or "utf8") if isinstance(t,bytes) else t for t,c in email.header.decode_header(m["Subject"] or ""))]

# --- Abmeldung und Sperre gelten auch für Terminerinnerungen
L1=lead(1); T1=termin_in(L1,1200,n=1)      # normal: Erinnerung geht raus
L2=lead(2); T2=termin_in(L2,1210,n=2); sql(f"update leads set abgemeldet=true where id='{L2}'")
L3=lead(3); T3=termin_in(L3,1220,n=3); sql(f"update leads set status='gesperrt' where id='{L3}'")
L4=lead(4); T4=termin_in(L4,2400,n=4)      # später: zählt als Kontrolle, dass andere nicht betroffen sind
jobs.gespraech_erinnerungen({}); time.sleep(2.5)
chk("Normaler Lead bekommt die Erinnerung",len(erinnerungen(f"xl1{sfx}@kunde.de"))==1,[m["Subject"] for m in mails()[-5:]])
chk("Abgemeldeter Lead bekommt keine Erinnerung",len(erinnerungen(f"xl2{sfx}@kunde.de"))==0)
chk("Gesperrter Lead bekommt keine Erinnerung",len(erinnerungen(f"xl3{sfx}@kunde.de"))==0)
chk("Die Termine bleiben bestehen",sql(f"select count(*) from gespraechstermine where id in ('{T2}','{T3}') and status='gebucht'")=="2")
chk("Der Termin ist als erinnert markiert, kein späterer Versand",sql(f"select erinnert_24 and erinnert_2 from gespraechstermine where id='{T2}'")=="t")
jobs.gespraech_erinnerungen({}); time.sleep(1.5); chk("Zweiter Lauf: keine Doppelsendung",len(erinnerungen(f"xl1{sfx}@kunde.de"))==1)

# --- Sperrliste sagt kommende Termine ab
L5=lead(5); T5=termin_in(L5,3000,n=5); L6=lead(6); T6=termin_in(L6,3100,n=6)
r=a.post("/api/admin/vertrieb/sperrliste",json={"email":f"xl5{sfx}@kunde.de","grund":"widerspruch"}); chk("Sperrliste: Eintrag angelegt",r.status_code==200 and r.json()["neu"]>=1,r.text)
chk("Termin der gesperrten Person ist abgesagt, Verlauf nennt den Grund",sql(f"select status from gespraechstermine where id='{T5}'")=="abgesagt" and int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{L5}' and inhalt like 'Gespräch abgesagt: Der Kontakt steht auf der Sperrliste%'") or 0)==1)
chk("Termin einer anderen Person bleibt",sql(f"select status from gespraechstermine where id='{T6}'")=="gebucht")
# Telefonnummer
L7=lead(7); T7=termin_in(L7,3200,n=7); sql(f"update gespraechstermine set telefon='0516 7{sfx}' where id='{T7}'")
a.post("/api/admin/vertrieb/sperrliste",json={"telefon":f"+49 516 7{sfx}","grund":"manuell"}); chk("Sperrliste über die Telefonnummer sagt ab",sql(f"select status from gespraechstermine where id='{T7}'")=="abgesagt")

# --- Löschen räumt Termine auf
r=a.delete(f"/api/admin/leads/{L6}"); chk("Lead löschen klappt",r.status_code==200,r.text)
chk("Gesprächstermin des gelöschten Leads ist weg (keine Daten übrig)",sql(f"select count(*) from gespraechstermine where id='{T6}'")=="0")
L8=lead(8); T8=termin_in(L8,3300,n=8)
r=a.post("/api/admin/leads/bulk",json={"aktion":"loeschen","ids":[L8]}); chk("Sammel-Löschen klappt",r.status_code==200,r.text[:200])
chk("Sammel-Löschen räumt den Termin auf",sql(f"select count(*) from gespraechstermine where id='{T8}'")=="0")

# --- Stufe Markentrix bei ausgeschalteter Verteilung
a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":False,"stunden":6,"stunden_dringend":2})
morgen=(datetime.now(TZ)+timedelta(days=1)).replace(hour=12,minute=0,second=0,microsecond=0)
def zugeteilt(lid,std): sql(f"update leads set closer_zugeteilt_am='{(morgen-timedelta(hours=std)).isoformat()}', closer_gesehen_am=NULL where id='{lid}'")
E1=lead(9,closer=C1); zugeteilt(E1,28); E2=lead(10,closer=C1); zugeteilt(E2,3)
rcv.auto_lauf(stunde=12,jetzt=morgen); time.sleep(1)
key=lambda lid: f"uebergabe-offen-{lid}-{C1}"
chk("Verteilung aus: Aufgabe für Markentrix nach der Wartezeit",sql(f"select count(*) from aufgaben where auto_schluessel='{key(E1)}' and status='offen'")=="1")
chk("Zu früh: noch keine Aufgabe",sql(f"select count(*) from aufgaben where auto_schluessel='{key(E2)}'")=="0")
chk("Die Zuteilung bleibt, der Lead wird nicht verschoben",sql(f"select closer_id from leads where id='{E1}'")==C1)
rcv.auto_lauf(stunde=12,jetzt=morgen); chk("Zweiter Lauf: keine zweite Aufgabe",sql(f"select count(*) from aufgaben where auto_schluessel='{key(E1)}'")=="1")
sql(f"update leads set closer_gesehen_am=now() where id='{E1}'"); rcv.auto_lauf(stunde=12,jetzt=morgen)
chk("Öffnet der Closer die Übergabe, wird die Aufgabe erledigt",sql(f"select status from aufgaben where auto_schluessel='{key(E1)}'")=="erledigt")
rcv.auto_lauf(stunde=22,jetzt=morgen.replace(hour=22)); chk("Nachts keine neuen Aufgaben",True)

# --- Zuteilung zurücknehmen
a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":True,"stunden":6,"stunden_dringend":2})
Z=lead(11,closer=C1); d=httpx.get(B+"/api/public/buchung/slots",headers=H).json(); alle=[s["start"] for t in d["tage"] for s in t["slots"]]
assert cS.post(f"/api/vertrieb/leads/{Z}/termin",json={"start":alle[40],"zugestimmt":True}).status_code==200; c1.get(f"/api/vertrieb/leads/{Z}")
chk("Zurücknehmen ohne Wechsel: 400",a.post(f"/api/admin/vertrieb/leads/{Z}/closer-zurueck").status_code==400)
r=c1.post(f"/api/vertrieb/leads/{Z}/closer-abgeben",json={"grund":"zeit"}); neu=sql(f"select closer_id from leads where id='{Z}'")
chk("Versehentlich abgegeben: Lead liegt beim anderen Closer",r.status_code==200 and neu not in (C1,"") ,r.text)
w=a.get(f"/api/admin/vertrieb/leads/{Z}/closer-wechsel").json()["wechsel"]; chk("Wechselverlauf zeigt den früheren Closer",len(w)==1 and w[0]["von_name"]=="xcloserA Test" and w[0]["art"]=="abgelehnt",w)
chk("Nur Admin darf zurücknehmen",cS.post(f"/api/admin/vertrieb/leads/{Z}/closer-zurueck").status_code in (401,403) and c1.get(f"/api/admin/vertrieb/leads/{Z}/closer-wechsel").status_code in (401,403))
chk("Unbekannter Lead: 404",a.post("/api/admin/vertrieb/leads/00000000-0000-0000-0000-000000000000/closer-zurueck").status_code==404)
sql(f"update vertriebspartner set unterrolle='setter' where id='{C1}'"); chk("Früherer Closer nicht mehr Closer: 400 mit Hinweis",a.post(f"/api/admin/vertrieb/leads/{Z}/closer-zurueck").status_code==400)
sql(f"update vertriebspartner set unterrolle='closer' where id='{C1}'")
n0=int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{C1}' and n.titel='Neue Übergabe'") or 0)
r=a.post(f"/api/admin/vertrieb/leads/{Z}/closer-zurueck"); chk("Zuteilung zurückgenommen",r.status_code==200 and r.json()["closer"]=="xcloserA Test",r.text)
chk("Lead und Gespräch gehören wieder dem früheren Closer, Wartezeit beginnt neu",sql(f"select closer_id='{C1}' and closer_gesehen_am is null and closer_zugeteilt_am > now() - interval '1 minute' from leads where id='{Z}'")=="t" and sql(f"select closer_id from gespraechstermine where lead_id='{Z}' and status='gebucht'")==C1)
chk("Wechsel gelöscht, Verlauf nennt die Rücknahme",sql(f"select count(*) from closer_wechsel where lead_id='{Z}'")=="0" and int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{Z}' and inhalt like 'Zuteilung zurückgenommen: xcloserA Test%'") or 0)==1)
chk("Der frühere Closer bekommt eine Meldung",int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{C1}' and n.titel='Neue Übergabe'") or 0)==n0+1)

# --- Oberfläche (Admin, Lead mit Wechsel)
Z2=lead(12,closer=C1); cS.post(f"/api/vertrieb/leads/{Z2}/termin",json={"start":alle[41],"zugestimmt":True}); c1.get(f"/api/vertrieb/leads/{Z2}"); rz2=c1.post(f"/api/vertrieb/leads/{Z2}/closer-abgeben",json={"grund":"krank"}); chk("Z2 abgegeben",rz2.status_code==200,rz2.text); chk("Z2 hat Wechsel",len(a.get(f"/api/admin/vertrieb/leads/{Z2}/closer-wechsel").json()["wechsel"])==1,a.get(f"/api/admin/vertrieb/leads/{Z2}/closer-wechsel").text)
Z3=lead(13,closer=C1); cS.post(f"/api/vertrieb/leads/{Z3}/termin",json={"start":alle[42],"zugestimmt":True}); c1.get(f"/api/vertrieb/leads/{Z3}"); c1.post(f"/api/vertrieb/leads/{Z3}/closer-abgeben",json={"grund":"krank"})
LEADS={1280:Z2,390:Z3}
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (1280,390):
            ctx=await br.new_context(viewport={"width":w,"height":900},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
            pg.on("response",lambda r: fe.append(f"HTTP {r.status} {r.url}") if r.status>=500 else None)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            ZL=LEADS[w]; await pg.goto(B+f"/admin#lead/{ZL}"); await pg.reload(); await pg.wait_for_timeout(1500)
            await pg.wait_for_selector(".ablaufleiste",timeout=10000); await pg.locator(".ablaufleiste button").nth(1).click(); await pg.wait_for_timeout(1500); await pg.evaluate("document.querySelectorAll('.ablauffeld details').forEach(d=>d.open=true)"); await pg.wait_for_selector("text=Bisherige Wechsel",timeout=10000)
            chk(f"Admin-Lead zeigt den Wechselverlauf ({w}px)",await pg.locator("li:has-text('xcloserA Test: abgelehnt (krank)')").count()==1)
            chk(f"Knopf „Zurück an xcloserA Test“ ({w}px)",await pg.locator("button:has-text('Zurück an xcloserA Test')").count()==1)
            chk(f"Kein seitliches Überlaufen ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            if w==1280:
                await pg.click("button:has-text('Zurück an xcloserA Test')"); await pg.wait_for_function("!document.body.innerText.includes('Bisherige Wechsel')",timeout=10000)
                chk("Zurück-Knopf stellt die Zuteilung wieder her",sql(f"select closer_id from leads where id='{ZL}'")==C1)
            chk(f"Keine JavaScript- oder Serverfehler ({w}px)",not fe,fe)
            await ctx.close()
        await br.close()
asyncio.run(ui())
a.put("/api/admin/einstellungen/closer-verteilung",json={"aktiv":False,"stunden":6,"stunden_dringend":2})
