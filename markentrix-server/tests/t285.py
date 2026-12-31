"""Closer erstellt und sendet Angebote selbst aus dem Katalog: Schalter, Berechtigung, Preise nur vom Server, Entwurf, Senden, Oberfläche."""
import httpx, time, subprocess, asyncio, os, sys, email, email.header
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def betreff(m): return "".join(t.decode(c or "utf8") if isinstance(t,bytes) else t for t,c in email.header.decode_header(m["Subject"] or ""))
def an(m,adr): return adr in str(m["To"])
def ics_dran(m): return any(p.get_content_type()=="text/calendar" or (p.get_filename() or "").endswith(".ics") for p in m.walk())
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
    return ""
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, closerablauf
db.open_pool()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+8500)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
E={"aktiv":True,"dauer":30,"tage":14,"von":"09:00","bis":"17:00","wochentage":[1,2,3,4,5,6,7],"vorlauf_std":0,"ort":"Telefon","erlaubte_seiten":"markentrix.de, www.markentrix.de"}
assert a.put("/api/admin/einstellungen/buchung",json=E).status_code==200
a.put("/api/admin/einstellungen/uebergabe",json={"aktiv":True})
def partner(name,rolle):
    adr=f"{name}{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} Test","email":adr,"status":"aktiv"}).json()["id"]
    sql(f"update vertriebspartner set unterrolle='{rolle}', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
    t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"}); c=httpx.Client(base_url=B,headers=H,timeout=90)
    assert c.post("/api/login",json={"email":adr,"password":"CloserPasswort2026x"}).status_code==200
    return pid,c,adr
S,cS,sa=partner("csetter","setter"); C,cC,ca=partner("ccloser","closer")
def neuer_lead(n):
    lid=a.post("/api/admin/leads",json={"firma":f"Closer Lead {n} {sfx}","telefon":f"0513{n}{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
    sql(f"insert into lead_gespraechsbogen(lead_id,antworten,geaendert_von) values ('{lid}',jsonb_build_object('verlust','x','W',1,'entscheidung','y'),'test') on conflict do nothing")
    sql(f"update leads set email='cl{n}{sfx}@kunde.de', ansprechpartner='Frau Muster', status='antwort' where id='{lid}'"); return lid
def slot(i):
    d=httpx.get(B+"/api/public/buchung/slots",headers=H).json(); alle=[s["start"] for t in d["tage"] for s in t["slots"]]; return alle[i]

def lead(n,**kw):
    lid=a.post("/api/admin/leads",json={"firma":f"Autohaus Beispiel {n} {sfx}","telefon":f"0514{n}{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
    return lid
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","steuernummer":"12/345/67890","iban":"DE89370400440532013000","bic":"COBADEFFXXX","bank":"Testbank","zahlungsziel_tage":14,"mwst_satz":19,"kleinunternehmer":False})
def lead(n):
    lid=a.post("/api/admin/leads",json={"firma":f"Katalog Lead {n} {sfx}","telefon":f"0516{n}{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
    sql(f"update leads set email='kat{n}{sfx}@kunde.de', ansprechpartner='Herr Katalog', status='antwort', closer_id='{C}' where id='{lid}'"); return lid
L=lead(1)
chk("Standard: Funktion ist aus",a.get("/api/admin/einstellungen/closer-angebote").json()["aktiv"] is False)
chk("Aus: Katalog meldet aktiv=false",cC.get(f"/api/vertrieb/leads/{L}/angebot-katalog").json()=={"aktiv":False})
chk("Aus: Erstellen verweigert (403)",cC.post(f"/api/vertrieb/leads/{L}/angebot-erstellen",json={"paket_codes":["X"]}).status_code==403)
chk("Admin schaltet ein",a.put("/api/admin/einstellungen/closer-angebote",json={"aktiv":True}).status_code==200)
k=cC.get(f"/api/vertrieb/leads/{L}/angebot-katalog").json()
chk("Katalog: nur Pakete mit festem Preis",k["aktiv"] and k["pakete"] and all((p["einrichtung_cent"] or p["monatlich_cent"] or p["projekt_cent"]) for p in k["pakete"]),k.get("pakete"))
codes=[p["code"] for p in k["pakete"]]
nur=sql("select string_agg(code,',') from v_preise_aktuell where nur_auf_anfrage or ab_preis") or ""
chk("Pakete „ab“ oder nur auf Anfrage fehlen im Katalog",not (set(nur.split(","))&set(codes)),nur)
chk("Setter (nicht Closer) bekommt 404",cS.get(f"/api/vertrieb/leads/{L}/angebot-katalog").status_code==404)
chk("Unbekanntes Paket abgelehnt",cC.post(f"/api/vertrieb/leads/{L}/angebot-erstellen",json={"paket_codes":["GIBTS_NICHT"]}).status_code==400)
chk("Leere Auswahl abgelehnt",cC.post(f"/api/vertrieb/leads/{L}/angebot-erstellen",json={"paket_codes":[]}).status_code==422)
r=cC.post(f"/api/vertrieb/leads/{L}/angebot-erstellen",json={"paket_codes":[codes[0]],"preis_cent":1}); chk("Entwurf erstellt (ein mitgeschickter Preis wird ignoriert)",r.status_code==200,r.text); j=r.json()
p0=k["pakete"][0]; erwartet=sum(x for x in (p0["einrichtung_cent"] or 0,p0["projekt_cent"] or 0))
chk("Preise kommen aus dem Katalog",all(x["preis_cent"] in (p0["einrichtung_cent"],p0["projekt_cent"],p0["monatlich_cent"]) for x in j["positionen"]) and j["netto_cent"]==erwartet,j)
r=cC.post(f"/api/vertrieb/leads/{L}/angebot-erstellen",json={"paket_codes":[codes[-1]]}); chk("Neuer Entwurf ersetzt den offenen",r.status_code==200 and sql(f"select count(*) from belege where lead_id='{L}' and art='angebot' and status='entwurf'")=="1",r.text); bid=r.json()["id"]
chk("Fremder Closer: kein Zugriff",cS.post(f"/api/vertrieb/leads/{L}/angebot-senden",json={"beleg_id":bid}).status_code==404)
r=cC.post(f"/api/vertrieb/leads/{L}/angebot-senden",json={"beleg_id":bid,"nur_link":True}); chk("Senden (nur Link): Nummer und Link",r.status_code==200 and r.json()["nummer"] and "/angebot?t=" in r.json()["link"],r.text)
chk("Lead steht auf Angebot, Verlauf und Protokoll vorhanden",sql(f"select status from leads where id='{L}'")=="angebot" and int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{L}' and inhalt like 'Angebotsentwurf aus dem Katalog%'"))>=1 and int(sql("select count(*) from audit_log where aktion in ('closer_angebot_entwurf','lead_angebot_gesendet')"))>=2)
L2=lead(2); sql(f"update leads set status='gesperrt' where id='{L2}'")
chk("Gesperrter Lead: kein Angebot",cC.post(f"/api/vertrieb/leads/{L2}/angebot-erstellen",json={"paket_codes":[codes[0]]}).status_code==400)
chk("Ausgeschaltet: wieder 403",a.put("/api/admin/einstellungen/closer-angebote",json={"aktiv":False}).status_code==200 and cC.post(f"/api/vertrieb/leads/{lead(3)}/angebot-erstellen",json={"paket_codes":[codes[0]]}).status_code==403)
a.put("/api/admin/einstellungen/closer-angebote",json={"aktiv":True})
L4=lead(4)
async def ui():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            ctx=await br.new_context(viewport={"width":w,"height":hh}); pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda e: errs.append(str(e))); await pg.route("**/api/vertrieb/einarbeitung",lambda r:r.fulfill(json={"fertig":True,"punkte":[]}))
            await pg.goto(B+"/vertrieb"); await pg.fill("#e",ca); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_timeout(1800)
            await pg.goto(B+"/vertrieb#rolle"); await pg.wait_for_selector("[data-rolle]",timeout=15000); await pg.goto(B+f"/vertrieb#lead/{L4}"); await pg.wait_for_selector(".ablaufleiste",timeout=15000); await pg.wait_for_timeout(800)
            await pg.locator(".ablaufleiste button").nth(2).click(); await pg.wait_for_timeout(2500); await pg.wait_for_selector("[data-angebot-katalog]",timeout=15000)
            await pg.locator("[data-paket]").first.check(); await pg.click("[data-angebot-erstellen]"); await pg.wait_for_selector("[data-angebot-entwurf]",timeout=15000)
            chk(f"{w}px: Entwurf mit Positionen und Senden-Knopf",await pg.locator("[data-angebot-entwurf] li").count()>=1 and await pg.locator("[data-angebot-senden]").count()==1)
            chk(f"{w}px: kein seitliches Überlaufen",await pg.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"))
            await pg.click("[data-angebot-senden]"); await pg.wait_for_selector(".dlg [data-bestaetigen=ja]",timeout=5000)
            chk(f"{w}px: Rückfrage vor dem Senden nennt Empfänger",f"kat4{sfx}@kunde.de" in await pg.locator(".dlg").inner_text())
            await ctx.close(); chk(f"{w}px: keine JavaScript-Fehler",not errs,errs)
        await br.close()
asyncio.run(ui())
