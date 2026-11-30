"""Mail-Freigabe: Mails aus Hintergrundjobs an Kunden/Leads warten auf Freigabe (ab Werk), Senden/Ändern/Verwerfen, Automatik-Schalter; Team- und zeitkritische Mails laufen weiter."""
import httpx, time, email, os, sys, subprocess
from email.header import decode_header, make_header
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def teil(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode(p.get_content_charset() or "utf8","replace")
def betreff(m): return str(make_header(decode_header(m["Subject"] or "")))
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def an(adr): time.sleep(1.2); return [m for m in mails() if adr in str(m["To"])]
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":PW})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","steuernummer":"12/345/67890","mwst_satz":19,"kleinunternehmer":False})
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, jobs, mailer, angebotserinnerung
db.open_pool()
sfx=str(int(time.time())+1300)
chk("Ab Werk: Automatik aus, nichts wartet",a.get("/api/admin/mail-ausgang").json()["automatik"] is False and a.get("/api/admin/mail-ausgang/anzahl").json()["n"]==0)
pos=[{"text":"Leistung","menge":1,"einheit":"","preis_cent":10000}]
def lead_ang(tag):
    lid=a.post("/api/admin/leads",json={"firma":f"Frei{tag} {sfx}","telefon":f"0511 73{ord(tag)}{sfx[-4:]}","ort":"Celle","plz":"29221","email":f"frei{tag}{sfx}@lead.de","ansprechpartner":"Herr Frei"}).json()["id"]
    bid=a.post(f"/api/admin/leads/{lid}/angebote",json={"betreff":"A","einleitung":"H","schluss":"D","positionen":pos,"leistungen":[]}).json()["id"]
    r=a.post(f"/api/admin/leads/{lid}/angebote/{bid}/senden",json={"gueltig_tage":30}); assert r.status_code==200,r.text
    sql(f"update belege set versendet_am=now()-interval '5 days', erinnert_am=NULL where id='{bid}'"); return lid,bid
a.put("/api/admin/einstellungen/angebote",json={"auto_erinnerung":True})
lid,bid=lead_ang("a"); adr=f"freia{sfx}@lead.de"
def cfg():
    with db.tx("system") as cur: return jobs.einstellungen_lesen(cur)
def angebote_erinnern(c): angebotserinnerung.auto_lauf()
n_vorher=len(an(adr))
jobs._lauf(angebote_erinnern,cfg())
chk("Job-Mail an den Lead wird nicht gesendet",len(an(adr))==n_vorher)
d=a.get("/api/admin/mail-ausgang").json(); w=[x for x in d["wartend"] if x["lead_id"]==lid]
chk("… sondern wartet auf Freigabe (mit Quelle, Empfänger, Anhang)",len(w)==1 and w[0]["an"]==adr and w[0]["anhang_name"] and w[0]["quelle_text"]=="Angebot nachfassen",d["wartend"])
mid=w[0]["id"]
chk("Zähler für die Navigation",a.get("/api/admin/mail-ausgang/anzahl").json()["n"]==1)
chk("Zeitleiste zeigt die wartende Mail",any("wartet auf deine Freigabe" in e["titel"] for e in a.get(f"/api/admin/leads/{lid}/zeitleiste").json()["eintraege"]))
chk("Lead-Verlauf sagt „zur Freigabe vorgemerkt“, nicht „gesendet“",int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{lid}' and inhalt like '%zur Freigabe vorgemerkt%'"))>=1 and int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{lid}' and inhalt like '%Erinnerung%per E-Mail gesendet%'"))==0,sql(f"select art||': '||inhalt from lead_aktivitaeten where lead_id='{lid}'"))
jobs._lauf(angebote_erinnern,cfg()); sql(f"update belege set erinnert_am=now()-interval '4 days' where id='{bid}'"); jobs._lauf(angebote_erinnern,cfg())
chk("Gleiche Mail wird nicht doppelt vorgemerkt",len([x for x in a.get("/api/admin/mail-ausgang").json()["wartend"] if x["lead_id"]==lid and x["betreff"]==w[0]["betreff"]])<=1)
# Anhang ansehen, Text ändern, senden
chk("Anhang (PDF) lässt sich ansehen",a.get(f"/api/admin/mail-ausgang/{mid}/anhang").content[:4]==b"%PDF")
chk("Text ändern",a.put(f"/api/admin/mail-ausgang/{mid}",json={"betreff":"Geänderter Betreff","text":"Guten Tag, kurze Nachfrage von mir persönlich."}).status_code==200)
chk("Kunde-ohne-Recht: ohne Anmeldung nicht erreichbar",httpx.get(B+"/api/admin/mail-ausgang",headers=H).status_code in (401,403))
n0=len(an(adr))
r=a.post(f"/api/admin/mail-ausgang/{mid}/senden"); m=an(adr)
chk("Senden: Mail geht raus mit geändertem Text und Betreff",r.status_code==200 and len(m)==n0+1 and betreff(m[-1])=="Geänderter Betreff" and "kurze Nachfrage von mir pers" in teil(m[-1]),(r.text,n0,len(m),[betreff(x) for x in m],teil(m[-1])[:200] if m else ""))
chk("Zweites Senden: 409, keine zweite Mail",a.post(f"/api/admin/mail-ausgang/{mid}/senden").status_code==409 and len(an(adr))==n0+1)
chk("Status gesendet, Entscheider festgehalten",sql(f"select status || '/' || entschieden_von from mail_ausgang where id={mid}")=="gesendet/chef@test.de")
# Verwerfen
lid2,bid2=lead_ang("b"); adr2=f"freib{sfx}@lead.de"; jobs._lauf(angebote_erinnern,cfg())
w2=[x for x in a.get("/api/admin/mail-ausgang").json()["wartend"] if x["lead_id"]==lid2]; n2=len(an(adr2))
chk("Zweite Mail wartet",len(w2)==1)
chk("Verwerfen",a.post(f"/api/admin/mail-ausgang/{w2[0]['id']}/verwerfen").status_code==200 and len(an(adr2))==n2 and sql(f"select status from mail_ausgang where id={w2[0]['id']}")=="verworfen")
chk("Verworfene Mail lässt sich nicht mehr senden",a.post(f"/api/admin/mail-ausgang/{w2[0]['id']}/senden").status_code==409)
# manuell ausgelöst: sofort
lid3,bid3=lead_ang("c"); adr3=f"freic{sfx}@lead.de"; n3=len(an(adr3))
r=a.post(f"/api/admin/angebote-erinnerung/{bid3}",json={}); chk("Von Hand ausgelöste Erinnerung geht sofort raus",r.status_code==200 and len(an(adr3))==n3+1,r.text)
# Team-Adresse und zeitkritische Jobs laufen weiter
def team_job(c): mailer.senden("chef@test.de","Team-Mail aus Job","Intern.")
def anfragen_mails(c): mailer.senden(f"frei-anfrage{sfx}@kunde.de","Neue Anfrage","Sofort.",kunden_id=None)
def fremd_job(c): mailer.senden(f"frei-fremd{sfx}@kunde.de","Fremd aus Job","Wartet.")
jobs._lauf(team_job,cfg()); jobs._lauf(anfragen_mails,cfg()); jobs._lauf(fremd_job,cfg())
chk("Mail ans eigene Team aus einem Job geht sofort raus",len(an("chef@test.de"))>=1 and any(betreff(x)=="Team-Mail aus Job" for x in an("chef@test.de")))
chk("Neue-Anfrage-Mail (zeitkritisch) geht sofort raus",len(an(f"frei-anfrage{sfx}@kunde.de"))==1)
chk("Andere Job-Mail an Fremde wartet",len(an(f"frei-fremd{sfx}@kunde.de"))==0 and int(sql(f"select count(*) from mail_ausgang where an='frei-fremd{sfx}@kunde.de' and status='wartet'"))==1)
# Automatik einschalten: alles geht sofort
r=a.put("/api/admin/mail-ausgang/modus",json={"automatik":True}); chk("Automatik einschalten (protokolliert)",r.status_code==200 and int(sql("select count(*) from audit_log where aktion='mailfreigabe_modus'"))==1)
def fremd2(c): mailer.senden(f"frei-auto{sfx}@kunde.de","Auto","Geht sofort.")
jobs._lauf(fremd2,cfg()); chk("Mit Automatik: Job-Mail geht sofort raus",len(an(f"frei-auto{sfx}@kunde.de"))==1)
a.put("/api/admin/mail-ausgang/modus",json={"automatik":False}); chk("Automatik wieder aus",a.get("/api/admin/mail-ausgang").json()["automatik"] is False)
# Browser
import asyncio
async def ui():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (390,1280):
            ctx=await br.new_context(viewport={"width":w,"height":800},bypass_csp=True); pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e))); pg.on("dialog",lambda d: asyncio.ensure_future(d.accept()))
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/admin#mailfreigabe"); await pg.wait_for_selector("h1:has-text('Mail-Freigabe')",timeout=8000); await pg.wait_for_timeout(700)
            chk(f"{w}px: Seite zeigt Automatik AUS und die wartende Mail",await pg.locator("text=Automatischer Versand").count()==1 and (w==1280 or await pg.locator(f"article:has-text('frei-fremd{sfx}@kunde.de')").count()==1))
            o=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth"); chk(f"{w}px: kein seitliches Überlaufen",o<=0,o)
            AXE=open("/var/tmp/axe/node_modules/axe-core/axe.min.js").read(); await pg.add_script_tag(content=AXE)
            await pg.evaluate("Promise.all(document.getAnimations().filter(a=>a.effect.getComputedTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>0)))")
            v=await pg.evaluate("axe.run(document,{runOnly:['wcag2aa','wcag21aa']}).then(r=>r.violations.map(v=>v.id+' '+v.nodes[0].target.join(' ')))"); chk(f"{w}px: Barrierefreiheit",not v,v[:3])
            if w==390:
                await pg.locator(f"article:has-text('frei-fremd{sfx}@kunde.de') >> button:text-is('Senden')").click(); await pg.wait_for_timeout(1500)
                chk("Senden per Oberfläche: Mail geht raus",len(an(f"frei-fremd{sfx}@kunde.de"))==1)
            chk(f"{w}px: keine JavaScript-Fehler",not errs,errs); await ctx.close()
        await br.close()
asyncio.run(ui())
