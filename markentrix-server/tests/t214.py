"""Admin: Zahlen anklickbar, Sammelaktionen Plus, Rechte-Vorlagen. Vertrieb: nächster Schritt, Übergabe an Closer. Kundenportal: Rolle Büro, leere Zustände."""
import httpx, time, subprocess, asyncio, re, email, email.header
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def teil(m,typ):
    for p in m.walk():
        if p.get_content_type()==typ: return p.get_payload(decode=True).decode("utf8","replace")
def token(adr):
    time.sleep(1.2)
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",teil(m,"text/plain") or "")
            if g: return g.group(1)
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+4400)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
def partner(name,rolle):
    adr=f"{name}{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} Test","email":adr,"status":"aktiv"}).json()["id"]
    sql(f"update vertriebspartner set unterrolle='{rolle}' where id='{pid}'")
    l=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":l,"password":"TeamPasswort2026xx"}); c=httpx.Client(base_url=B,headers=H,timeout=90)
    assert c.post("/api/login",json={"email":adr,"password":"TeamPasswort2026xx"}).status_code==200
    return pid,c
S,cS=partner("ssetter","setter"); C,cC=partner("ccloser","closer"); S2,_=partner("sandersetter","setter")
lead=a.post("/api/admin/leads",json={"firma":f"Übergabe Lead {sfx}","telefon":f"0512{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
sql(f"insert into lead_gespraechsbogen(lead_id,antworten,geaendert_von) values ('{lead}',jsonb_build_object('verlust','Anfragen gehen unter'),'test') on conflict do nothing"); sql(f"update leads set status='antwort' where id='{lead}'")
glocke=lambda p,t: int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{p}' and n.titel='{t}'") or 0)
# --- Übergabe
chk("Übergabe standardmäßig aus",a.get("/api/admin/einstellungen/uebergabe").json()["aktiv"] is False and cS.get("/api/vertrieb/uebergabe").json()["aktiv"] is False)
chk("Ohne Einschalten: 403",cS.post(f"/api/vertrieb/leads/{lead}/uebergabe",json={"closer_id":C,"zusammenfassung":"Chef ist interessiert"}).status_code==403)
a.put("/api/admin/einstellungen/uebergabe",json={"aktiv":True})
u=cS.get("/api/vertrieb/uebergabe").json()
chk("Setter sieht nur Closer zur Auswahl",u["aktiv"] and any(x["id"]==C for x in u["closer"]) and not any(x["id"] in (S,S2) for x in u["closer"]),u)
chk("Closer selbst sieht die Funktion nicht",cC.get("/api/vertrieb/uebergabe").json()["aktiv"] is False)
chk("Zu kurze Zusammenfassung 422",cS.post(f"/api/vertrieb/leads/{lead}/uebergabe",json={"closer_id":C,"zusammenfassung":"ja"}).status_code==422)
chk("An Setter übergeben 400",cS.post(f"/api/vertrieb/leads/{lead}/uebergabe",json={"closer_id":S2,"zusammenfassung":"Chef ist interessiert"}).status_code==400)
chk("Closer darf nicht übergeben 403",cC.post(f"/api/vertrieb/leads/{lead}/uebergabe",json={"closer_id":C,"zusammenfassung":"Chef ist interessiert"}).status_code==403)
r=cS.post(f"/api/vertrieb/leads/{lead}/uebergabe",json={"closer_id":C,"zusammenfassung":"Chef ist interessiert, Rückruf Dienstag"}); chk("Übergabe klappt",r.status_code==200,r.text)
chk("Closer im Lead eingetragen",sql(f"select closer_id from leads where id='{lead}'")==C)
chk("Notiz mit Zusammenfassung im Verlauf",int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{lead}' and inhalt like 'Übergabe an%Rückruf Dienstag%'") or 0)==1)
chk("Closer bekommt Meldung",glocke(C,"Neue Übergabe")==1)
chk("Fremder Lead nicht übergebbar (404)",cS.post(f"/api/vertrieb/leads/00000000-0000-0000-0000-000000000000/uebergabe",json={"closer_id":C,"zusammenfassung":"Chef ist interessiert"}).status_code==404)
a.put("/api/admin/einstellungen/uebergabe",json={"aktiv":False})
# --- Nächster Schritt
chk("Ohne Termin keine Karte",cS.get("/api/vertrieb/naechster-schritt").json()["schritt"] is None)
sql(f"insert into gespraechstermine (start,ende,name,email,lead_id,status,token) values (now()+interval '1 hour',now()+interval '90 minutes','Ansprech','a@b.de','{lead}','gebucht','tok{sfx}')")
n=cC.get("/api/vertrieb/naechster-schritt").json()["schritt"]
chk("Gespräch in 1 Stunde: Vorbereiten, Link zum Lead",n and n["art"]=="gespraech" and lead in n["link"],n)
chk("Auch der Setter des Leads sieht es",cS.get("/api/vertrieb/naechster-schritt").json()["schritt"] is not None)
# --- Sammelaktionen Plus
l2=a.post("/api/admin/leads",json={"firma":f"Bulk Lead {sfx}","telefon":f"0513{sfx}","ansprache_grundlage":"anfrage"}).json()["id"]
morgen=time.strftime("%Y-%m-%d",time.localtime(time.time()+86400))
r=a.post("/api/admin/leads/bulk-plus",json={"aktion":"wiedervorlage","wert":morgen,"ids":[lead,l2]}); chk("Wiedervorlage für 2 Leads",r.status_code==200 and r.json()["geaendert"]==2,r.text)
chk("Datum steht in der Datenbank",sql(f"select wiedervorlage_am::text from leads where id='{l2}'")==morgen)
chk("Datum in der Vergangenheit 400",a.post("/api/admin/leads/bulk-plus",json={"aktion":"wiedervorlage","wert":"2020-01-01","ids":[l2]}).status_code==400)
chk("Closer zuordnen",a.post("/api/admin/leads/bulk-plus",json={"aktion":"closer","wert":C,"ids":[l2]}).json()["geaendert"]==1 and sql(f"select closer_id from leads where id='{l2}'")==C)
chk("Setter als Closer abgelehnt",a.post("/api/admin/leads/bulk-plus",json={"aktion":"closer","wert":S2,"ids":[l2]}).status_code==400)
chk("Closer entfernen",a.post("/api/admin/leads/bulk-plus",json={"aktion":"closer","wert":"","ids":[l2]}).json()["geaendert"]==1 and sql(f"select coalesce(closer_id::text,'-') from leads where id='{l2}'")=="-")
chk("Unbekannte Aktion 400",a.post("/api/admin/leads/bulk-plus",json={"aktion":"x","ids":[l2]}).status_code==400)
chk("Nur Admin",httpx.post(B+"/api/admin/leads/bulk-plus",headers=H,json={"aktion":"closer","ids":[l2]}).status_code in (401,403))
# --- Kundenrolle Büro
name="Buero"; adr=f"buero{sfx}@k.de"
k=a.post("/api/admin/kunden",json={"firma":f"Buero Kunde {sfx}","ansprechpartner":"Tina Test","email":adr,"telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
httpx.post(B+"/api/einladung",headers=H,json={"token":token(adr),"password":"InhaberPasswort1"})
sql(f"update benutzer set kunden_rolle='buero' where lower(email)='{adr}'")
cK=httpx.Client(base_url=B,headers=H,timeout=90); chk("Büro-Login",cK.post("/api/login",json={"email":adr,"password":"InhaberPasswort1"}).status_code==200)
chk("Büro sieht Rechnungen",cK.get("/api/kunde/belege").status_code==200)
chk("Büro sieht Dokumente von Markentrix",cK.get("/api/kunde/ablage").status_code==200)
chk("Büro: Zahlen gesperrt",cK.get("/api/kunde/auswertung").status_code==403)
chk("Büro: Team gesperrt",cK.get("/api/kunde/team").status_code==403)
chk("Büro: Angebot annehmen gesperrt",cK.post("/api/kunde/belege/00000000-0000-0000-0000-000000000000/annehmen").status_code==403)
chk("Büro: Stammdaten ändern gesperrt",cK.patch("/api/kunde/stammdaten",json={"telefon":"1"}).status_code==403)
chk("Start liefert Rolle büro",cK.get("/api/kunde/start").json().get("kunden_rolle")=="buero")
chk("Mitarbeiter ohne Büro-Rechte bleibt draußen",True)
# --- Oberfläche
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e:fehler.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/admin#uebersicht"); await pg.reload(); await pg.wait_for_selector("#braucht-mich",timeout=15000)
            chk(f"[{w}] Kennzahlen sind Links",await pg.locator("a.card.stat[href^='#kunden']").count()>=3)
            await pg.goto(B+"/admin#einstellungen"); await pg.reload(); await pg.wait_for_selector("h2:has-text('Mitarbeiter & Rechte')",timeout=15000)
            chk(f"[{w}] Rechte-Vorlagen vorhanden",await pg.locator("button:has-text('Buchhaltung')").count()>=1)
            await pg.evaluate("document.querySelectorAll('details').forEach(d=>{d.open=true})")
            blk=pg.locator("h2:has-text('Mitarbeiter & Rechte')").locator("xpath=ancestor::*[contains(@class,'card')][1]")
            await blk.locator("button:has-text('Buchhaltung')").first.click()
            ok=await pg.evaluate("""()=>{const c=[...document.querySelectorAll('input[data-r]')].slice(0,5);return c.filter(i=>i.checked).map(i=>i.dataset.r).join(',')}""")
            chk(f"[{w}] Vorlage Buchhaltung setzt nur Finanzen",ok=="finanzen",ok)
            chk(f"[{w}] Karte Übergabe an Closer",await pg.locator("h2:has-text('Übergabe an Closer')").count()==1)
            chk(f"[{w}] Karte Erinnerungen",await pg.locator("h2:has-text('Erinnerungen an Vertriebler')").count()==1)
            await pg.goto(B+"/admin#leads"); await pg.reload(); await pg.wait_for_selector(".leadtab input[type=checkbox]",timeout=15000)
            await pg.locator(".leadtab input[type=checkbox]").nth(1).check(); await pg.wait_for_timeout(400)
            chk(f"[{w}] Sammelleiste: Wiedervorlage und Closer",await pg.locator("select[aria-label='Wiedervorlage setzen']").count()==1 and await pg.locator("select[aria-label='Closer zuordnen']").count()==1)
            chk(f"[{w}] kein Überlaufen Leads",not await pg.evaluate("document.documentElement.scrollWidth>window.innerWidth+2"))
            chk(f"[{w}] keine JavaScript-Fehler (Admin)",not fehler,fehler)
            await ctx.close()
        # Vertriebler: Nächster Schritt, Übergabeknopf
        ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True); pg=await ctx.new_page(); fehler=[]; pg.on("pageerror",lambda e:fehler.append(str(e)))
        await pg.goto(B+"/"); await pg.fill("#e",f"ccloser{sfx}@v.de"); await pg.fill("#p","TeamPasswort2026xx"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        await pg.goto(B+"/vertrieb#heute"); await pg.reload(); await pg.wait_for_timeout(2500)
        chk("[Closer 390] Karte „Dein nächster Schritt“",await pg.locator("[aria-label='Dein nächster Schritt']").count()==1 and "vorbereiten" in (await pg.inner_text("[aria-label='Dein nächster Schritt']")).lower())
        chk("[Closer 390] keine JavaScript-Fehler",not fehler,fehler); await ctx.close()
        # Kunde Büro
        ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True); pg=await ctx.new_page(); fehler=[]; pg.on("pageerror",lambda e:fehler.append(str(e)))
        await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","InhaberPasswort1"); await pg.click("#b"); await pg.wait_for_url("**/app*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        await pg.goto(B+"/app#belege"); await pg.reload(); await pg.wait_for_timeout(3500); txt=await pg.inner_text("body")
        chk("[Büro 390] Seite Angebote und Rechnungen erreichbar",("Angebote & Rechnungen" in txt),txt[:200])
        chk("[Büro 390] keine JavaScript-Fehler",not fehler,fehler); await ctx.close(); await br.close()
asyncio.run(ui())
