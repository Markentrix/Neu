"""Go-live-Checkliste und Abnahme: Ablauf, Schutz nach der Abnahme, Hinweise des Kunden, Trennung der Kunden, Protokoll-PDF, Oberfläche."""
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
PW=open("/var/tmp/pt/adminpw").read().strip()
from playwright.async_api import async_playwright
from pypdf import PdfReader
kA,cA,mA=neuer_kunde("Aa"); kB,cB,mB=neuer_kunde("Ab"); sql(f"update kunden set status='aktiv' where id in ('{kA}','{kB}')")
ab=a.post(f"/api/admin/kunden/{kA}/abnahmen",json={"titel":"Website Relaunch","projektart":"website"}); chk("Abnahme angelegt",ab.status_code==200,ab.text); aid=ab.json()["id"]
d=a.get(f"/api/admin/abnahmen/{aid}").json(); chk("Checkliste aus der Vorlage, alles offen",len(d["punkte"])>=8 and all(p["status"]=="offen" for p in d["punkte"]) and d["status"]=="entwurf",d)
r=a.post(f"/api/admin/abnahmen/{aid}/zur-abnahme"); chk("Mit offenen Punkten nicht möglich",r.status_code==400 and "offen" in r.text,r.text)
chk("Entwurf für den Kunden unsichtbar",cA.get("/api/kunde/abnahmen").json()==[])
pk=[{**p,"status":"erledigt"} for p in d["punkte"]]; pk[3]["status"]="entfaellt"; pk[3]["notiz"]="Kein Formular"
r=a.put(f"/api/admin/abnahmen/{aid}",json={"punkte":pk+[{"text":"Eigener Punkt","status":"erledigt"}]}); chk("Punkte gespeichert (mit eigenem Punkt)",r.status_code==200 and r.json()["offen"]==0,r.text)
chk("Leere Checkliste abgelehnt",a.put(f"/api/admin/abnahmen/{aid}",json={"punkte":[]}).status_code==400)
chk("Ungültiger Status abgelehnt",a.put(f"/api/admin/abnahmen/{aid}",json={"punkte":[{"text":"x","status":"fertig"}]}).status_code==400)
r=a.post(f"/api/admin/abnahmen/{aid}/zur-abnahme"); chk("Dem Kunden zur Abnahme gegeben",r.status_code==200,r.text)
chk("Mail an den Kunden",len(mail_an(mA,"Abnahme"))>=1)
chk("Jetzt keine Änderung mehr",a.put(f"/api/admin/abnahmen/{aid}",json={"punkte":pk}).status_code==400)
l=cA.get("/api/kunde/abnahmen").json(); chk("Kunde sieht die Abnahme",len(l)==1 and l[0]["status"]=="zur_abnahme" and len(l[0]["punkte"])>=9,l)
chk("Anderer Kunde sieht nichts",cB.get("/api/kunde/abnahmen").json()==[])
chk("Anderer Kunde: Bestätigen 404",cB.post(f"/api/kunde/abnahmen/{aid}/bestaetigen",json={"name":"Fremd Person","akzeptiert":True}).status_code==404)
chk("Anderer Kunde: PDF 404",cB.get(f"/api/kunde/abnahmen/{aid}/pdf").status_code==404)
chk("Ohne Häkchen abgelehnt",cA.post(f"/api/kunde/abnahmen/{aid}/bestaetigen",json={"name":"Tina Test","akzeptiert":False}).status_code==400)
chk("Name zu kurz abgelehnt",cA.post(f"/api/kunde/abnahmen/{aid}/bestaetigen",json={"name":"T","akzeptiert":True}).status_code==422)
chk("Kunde ruft Admin-Seite nicht auf",cA.get(f"/api/admin/abnahmen/{aid}").status_code==403 and cA.post(f"/api/admin/abnahmen/{aid}/zur-abnahme").status_code==403)
r=cA.post(f"/api/kunde/abnahmen/{aid}/bestaetigen",json={"name":"Tina Test","akzeptiert":True,"maengel":"Logo bitte noch größer","mit_vorbehalt":True}); chk("Abnahme bestätigt (mit Anmerkung)",r.status_code==200,r.text)
x=a.get(f"/api/admin/abnahmen/{aid}").json(); chk("Status abgenommen, Name, Zeit, IP gespeichert",x["status"]=="abgenommen" and x["abgenommen_von"]=="Tina Test" and x["abgenommen_am"] and sql(f"select abgenommen_ip is not null from abnahmen where id='{aid}'")=="t",x)
chk("Aufgabe für die Schlussrechnung",int(sql(f"select count(*) from aufgaben where kunden_id='{kA}' and titel like 'Abnahme erhalten%'"))==1)
chk("Zweite Bestätigung nicht möglich",cA.post(f"/api/kunde/abnahmen/{aid}/bestaetigen",json={"name":"Tina Test","akzeptiert":True}).status_code==400)
chk("Nach Abnahme nicht änderbar und nicht zurücknehmbar",a.put(f"/api/admin/abnahmen/{aid}",json={"punkte":pk}).status_code==400 and a.post(f"/api/admin/abnahmen/{aid}/zuruecknehmen").status_code==400)
pdf=cA.get(f"/api/kunde/abnahmen/{aid}/pdf"); tx_=" ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf.content)).pages).replace("\n"," ")
chk("Protokoll-PDF: Titel, Name, Vorbehalt, Punkte",pdf.content[:4]==b"%PDF" and "Abnahmeprotokoll" in tx_ and "Tina Test" in tx_ and "Logo bitte noch größer" in tx_ and "Eigener Punkt" in tx_ and "Kein Formular" in tx_,tx_[:600])
# Kunde gibt mit Hinweisen zurück
a2=a.post(f"/api/admin/kunden/{kA}/abnahmen",json={"titel":"Telefonassistent","projektart":"ki"}).json()["id"]
d2=a.get(f"/api/admin/abnahmen/{a2}").json(); a.put(f"/api/admin/abnahmen/{a2}",json={"punkte":[{**p,"status":"erledigt"} for p in d2["punkte"]]}); a.post(f"/api/admin/abnahmen/{a2}/zur-abnahme")
chk("Hinweise ohne Text abgelehnt",cA.post(f"/api/kunde/abnahmen/{a2}/maengel",json={"maengel":""}).status_code==422)
r=cA.post(f"/api/kunde/abnahmen/{a2}/maengel",json={"maengel":"Begrüßung klingt zu lang"}); chk("Mit Hinweisen zurückgegeben",r.status_code==200,r.text)
x=a.get(f"/api/admin/abnahmen/{a2}").json(); chk("Status mit_maengeln, Hinweis gespeichert",x["status"]=="mit_maengeln" and x["maengel"]=="Begrüßung klingt zu lang",x)
chk("Aufgabe: Hinweise klären",int(sql(f"select count(*) from aufgaben where kunden_id='{kA}' and titel like 'Abnahme zurückgegeben%'"))==1)
chk("Wieder bearbeitbar und erneut einstellbar",a.put(f"/api/admin/abnahmen/{a2}",json={"punkte":[{**p,"status":"erledigt"} for p in d2["punkte"]]}).status_code==200 and a.post(f"/api/admin/abnahmen/{a2}/zur-abnahme").status_code==200)
chk("Ungültige ID: 404",cA.get("/api/kunde/abnahmen/xyz/pdf").status_code==404 and a.get("/api/admin/abnahmen/xyz").status_code==404)
li=a.get(f"/api/admin/kunden/{kA}/abnahmen").json(); chk("Admin-Liste: 2 Abnahmen",len(li)==2 and {x["status"] for x in li}=={"abgenommen","zur_abnahme"},li)
# Oberfläche
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            kid,cl,em=neuer_kunde("Ui"+str(w)); sql(f"update kunden set status='aktiv' where id='{kid}'")
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(8000)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+f"/admin#kunde/{kid}"); await pg.reload(); await pg.wait_for_timeout(1800)
            chk(f"[{w}] Karte Go-live und Abnahme am Kunden","Go-live und Abnahme" in await pg.locator("body").inner_text())
            if w<=700 and await pg.locator("summary:has-text('Go-live und Abnahme')").count(): await pg.click("summary:has-text('Go-live und Abnahme')")
            await pg.click("button:has-text('Neue Abnahme anlegen')"); await pg.wait_for_timeout(1200)
            t=await pg.locator("body").inner_text(); chk(f"[{w}] Editor mit Checkliste","Impressum vorhanden" in t and "In Vorbereitung" in t,t[-400:])
            chk(f"[{w}] Kein seitliches Überlaufen im Dialog",not await pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
            # per API fertig machen und beim Kunden bestätigen
            lid=a.get(f"/api/admin/kunden/{kid}/abnahmen").json()[0]["id"]; dd=a.get(f"/api/admin/abnahmen/{lid}").json()
            a.put(f"/api/admin/abnahmen/{lid}",json={"punkte":[{**p,"status":"erledigt"} for p in dd["punkte"]]}); a.post(f"/api/admin/abnahmen/{lid}/zur-abnahme")
            ctx2=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); kp=await ctx2.new_page(); f2=[]
            kp.on("pageerror",lambda e:f2.append(str(e))); kp.set_default_timeout(8000)
            await kp.goto(B+"/"); await kp.fill("#e",em); await kp.fill("#p","InhaberPasswort1"); await kp.click("#b"); await kp.wait_for_url("**/app*"); await kp.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})"); await kp.goto(B+"/app#heute"); await kp.reload(); await kp.wait_for_timeout(2000)
            try: await kp.wait_for_selector("text=Bitte Abnahme bestätigen",timeout=8000)
            except Exception: pass
            t=await kp.locator("body").inner_text(); chk(f"[{w}] Kunde sieht die Abnahme-Karte","Bitte Abnahme bestätigen" in t and "Impressum vorhanden" in t,kp.url+" "+t[:1500])
            await kp.fill("input[aria-label='Ihr Name']","Uwe Inhaber"); await kp.check("input[type=checkbox] >> nth=0"); await kp.click("button:has-text('Abnahme bestätigen')"); await kp.wait_for_timeout(2000)
            chk(f"[{w}] Bestätigt: Protokoll sichtbar","Abnahmeprotokolle (1)" in await kp.locator("body").inner_text() and a.get(f"/api/admin/abnahmen/{lid}").json()["status"]=="abgenommen")
            chk(f"[{w}] Kunde: kein seitliches Überlaufen",not await kp.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
            chk(f"[{w}] Keine JavaScript-Fehler",not fehler and not f2,(fehler,f2))
            await ctx.close(); await ctx2.close()
        await br.close()
asyncio.run(ui())
