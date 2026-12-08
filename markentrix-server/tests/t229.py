"""Datenpannen-Register (Uhr, Ampel, Entwürfe, Abschluss, Unveränderlichkeit) und Aufbewahrung/Verfahrensdokumentation; Oberfläche."""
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
sfx=str(int(time.time())+10800)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"
import io, json, os, sys, datetime
from pypdf import PdfReader
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, jobs, berichte
db.open_pool()
import asyncio
from datetime import datetime, timedelta, timezone, date
from playwright.async_api import async_playwright
from pypdf import PdfReader
from app import datenpanne, gobd
PW=open("/var/tmp/pt/adminpw").read().strip()
kA,cA,mA=neuer_kunde("Dp")
def iso(h): return (datetime.now(timezone.utc)-timedelta(hours=h)).isoformat()
def neu(bez,h,rolle="auftragsverarbeiter",**kw): return a.post("/api/admin/datenpannen",json={"bezeichnung":bez,"bekannt_seit":iso(h),"rolle":rolle,**kw})
def holen(pid): return a.get(f"/api/admin/datenpannen/{pid}").json()
chk("Kunde darf das Register nicht sehen",cA.get("/api/admin/datenpannen").status_code==403)
chk("Zukunft abgelehnt",neu("Test Zukunft",-5).status_code==400)
chk("Unbekannter Kunde abgelehnt",neu("Test Kunde",1,kunden_ids=["00000000-0000-0000-0000-000000000000"]).status_code==400 and neu("Test Kunde",1,kunden_ids=["abc"]).status_code==400)
r=neu("Mails an falschen Empfänger",2,"verantwortlicher"); chk("Eigene Daten angelegt",r.status_code==200,r.text); p1=r.json()["id"]
x=holen(p1); chk("72 Stunden, grün, Frist stimmt",x["stunden"]==72 and x["ampel"]=="gruen" and 4000<x["rest_min"]<4400,x)
chk("Zum Abschluss fehlt etwas",a.post(f"/api/admin/datenpannen/{p1}/abschliessen").status_code==400)
chk("Behörden-Entwurf mit Pflichtangaben und Platzhaltern",x["entwurf_behoerde"] and "Art. 33" in x["entwurf_behoerde"] and "[bitte" in x["entwurf_behoerde"] and "Claude" not in x["entwurf_behoerde"] and "KI-Unterstützung" in x["entwurf_behoerde"],x["entwurf_behoerde"])
r=neu("Zugriff auf Kundendaten",20,kunden_ids=[kA],daten_arten="Name, E-Mail",personen_ca=12); chk("Kundendaten angelegt",r.status_code==200,r.text); p2=r.json()["id"]
x=holen(p2); chk("24 Stunden, gelb nach 20 Stunden",x["stunden"]==24 and x["ampel"]=="gelb",x)
chk("Kein Behörden-Entwurf bei Kundendaten, Kunden-Entwurf mit Firma und Signatur",x["entwurf_behoerde"] is None and "Dp" in x["entwuerfe_kunden"][0]["text"] and "Ihr Markentrix-Team" in x["entwuerfe_kunden"][0]["text"] and "Claude" not in x["entwuerfe_kunden"][0]["text"])
r=neu("Alter Vorfall",30,kunden_ids=[kA]); p3=r.json()["id"]; chk("Rot nach 30 Stunden",holen(p3)["ampel"]=="rot")
n=datenpanne.lauf(); chk("Erinnerung für gelb und rot",n>=2,n); chk("Nur einmal",datenpanne.lauf()==0)
chk("Marker gesetzt",sql(f"select (bald_gemeldet_am is not null)::text||(ueberfaellig_gemeldet_am is not null)::text from datenpannen where id='{p2}'")=="truefalse" and sql(f"select (ueberfaellig_gemeldet_am is not null) from datenpannen where id='{p3}'")=="t")
chk("Kunden informiert stoppt die Uhr",a.post(f"/api/admin/datenpannen/{p3}/kunden-informiert").status_code==200 and holen(p3)["ampel"]=="erledigt")
chk("Gestoppte Uhr: keine neue Erinnerung",datenpanne.lauf()==0)
chk("Nicht melden: Begründung zu kurz",a.post(f"/api/admin/datenpannen/{p1}/keine-meldung",json={"begruendung":"kurz"}).status_code==422)
chk("Nicht melden mit Begründung stoppt die Uhr",a.post(f"/api/admin/datenpannen/{p1}/keine-meldung",json={"begruendung":"Mail ging an einen internen Empfänger, keine Daten verlassen das Haus."}).status_code==200 and holen(p1)["ampel"]=="erledigt")
chk("Abschluss weiter blockiert (Maßnahmen, Risiko, Beschreibung fehlen)",a.post(f"/api/admin/datenpannen/{p1}/abschliessen").status_code==400)
body={"bezeichnung":"Mails an falschen Empfänger","bekannt_seit":iso(2),"rolle":"verantwortlicher","beschreibung":"Eine Mail ging an die falsche Adresse.","massnahmen":"Empfänger um Löschung gebeten.","risiko":"gering","kunden_ids":[]}
chk("Ergänzt",a.put(f"/api/admin/datenpannen/{p1}",json=body).status_code==200)
chk("Abgeschlossen",a.post(f"/api/admin/datenpannen/{p1}/abschliessen").status_code==200)
chk("Danach nicht mehr änderbar",a.put(f"/api/admin/datenpannen/{p1}",json=body).status_code==400 and a.post(f"/api/admin/datenpannen/{p1}/behoerde-gemeldet").status_code==400 and a.post(f"/api/admin/datenpannen/{p1}/abschliessen").status_code==400)
chk("Kein Löschen über die API",a.delete(f"/api/admin/datenpannen/{p1}").status_code in (404,405))
try:
    with db.tx("admin") as cur: cur.execute("DELETE FROM datenpannen WHERE id=%s",(p1,))
    chk("Kein Löschen in der Datenbank",False)
except Exception: chk("Kein Löschen in der Datenbank",True)
chk("Liste: offene zuerst",[e["id"] for e in a.get("/api/admin/datenpannen").json()["eintraege"]][-1]==p1)
chk("Protokolliert",int(sql("select count(*) from audit_log where aktion like 'datenpanne_%'"))>=5)
# GoBD
chk("Aufbewahren bis Jahresende + 8",gobd.aufbewahren_bis(date(2026,3,5),8)==date(2034,12,31))
l=gobd.luecken(["RE-2026-0001","RE-2026-0002","RE-2026-0004","RE-2026-0004","RE-2025-0001","komisch"])
j={z["jahr"]:z for z in l["jahre"]}; chk("Lücke und Doppel erkannt, anderes Jahr lückenlos, Fremdformat gemeldet",j[2026]["fehlen"]==[3] and j[2026]["doppelt"]==[4] and not j[2026]["ok"] and j[2025]["ok"] and l["unlesbar"]==["komisch"],l)
u=a.get("/api/admin/aufbewahrung").json(); chk("Übersicht mit Fristen",{x["jahre"] for x in u["aufbewahrung"]}=={6,8,10} and "belege" in u and "rechnung" in u["belege"] and "Steuerberater" in u["hinweis"],u)
chk("Kunde ohne Zugriff",cA.get("/api/admin/aufbewahrung").status_code==403 and cA.get("/api/admin/aufbewahrung/verfahrensdokumentation.pdf").status_code==403)
pd=a.get("/api/admin/aufbewahrung/verfahrensdokumentation.pdf"); tx_=" ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pd.content)).pages).replace("\n"," ")
chk("PDF: Titel, Fristen, Hinweis, ohne KI-Namen",pd.content[:4]==b"%PDF" and "Verfahrensdokumentation" in tx_ and "8 Jahre" in tx_ and "Steuerberater" in tx_ and "KI-Unterstützung" in tx_ and "Claude" not in tx_,tx_[:500])
# Oberfläche
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(8000)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/admin#datenpannen"); await pg.reload(); await pg.wait_for_timeout(1500)
            t=await pg.locator("body").inner_text(); chk(f"[{w}] Register zeigt Einträge","Datenpannen" in t and "Alter Vorfall" in t and "Zugriff auf Kundendaten" in t,t[:400])
            await pg.click("button:has-text('Datenpanne erfassen')"); await pg.fill("input[aria-label='Bezeichnung']",f"UI-Vorfall {w}"); await pg.click("button:has-text('Speichern')"); await pg.wait_for_timeout(1500)
            chk(f"[{w}] Neuer Eintrag erscheint",f"UI-Vorfall {w}" in await pg.locator("body").inner_text())
            await pg.locator(f"tr:has-text('UI-Vorfall {w}') button:has-text('Öffnen'), li:has-text('UI-Vorfall {w}') button:has-text('Öffnen')").first.click(); await pg.wait_for_timeout(1000)
            t=await pg.locator("body").inner_text(); chk(f"[{w}] Detail mit Entwurf und Hinweis","Entwurf: Mitteilung an" in t and "Das Portal verschickt nichts" in t,t[-500:])
            chk(f"[{w}] Dialog ohne seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
            await pg.goto(B+"/admin#aufbewahrung"); await pg.wait_for_timeout(1500); t=await pg.locator("body").inner_text()
            chk(f"[{w}] Aufbewahrung zeigt Fristen und PDF-Knopf","Aufbewahrungsfristen" in t and "Verfahrensdokumentation als PDF" in t and "Prüfung der Belegnummern" in t,t[:400])
            chk(f"[{w}] Kein seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
            chk(f"[{w}] Keine JavaScript-Fehler",not fehler,fehler)
            await ctx.close()
        await br.close()
asyncio.run(ui())
