import asyncio, httpx, time, re, email, subprocess, os, sys, json
from playwright.async_api import async_playwright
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
sfx=str(int(time.time())+277)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"


AXEJS="/var/tmp/axe/node_modules/axe-core/axe.min.js"
AXE=open(AXEJS).read() if os.path.exists(AXEJS) else ""
kA,cA,mA=neuer_kunde("Pfui")
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w,dunkel in ((390,False),(1280,True)):
            ctx=await br.new_context(viewport={"width":w,"height":800},bypass_csp=True,is_mobile=w<700,has_touch=w<700,color_scheme="dark" if dunkel else "light"); pg=await ctx.new_page()
            errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e",mA); await pg.fill("#p","InhaberPasswort1"); await pg.click("#b"); await pg.wait_for_url("**/app*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/app#mailpostfach"); await pg.wait_for_selector("h2:has-text('Postfach verbinden')",timeout=8000); await pg.wait_for_timeout(500)
            n=f"{w}px{' dunkel' if dunkel else ''}"
            chk(f"{n}: Seite zeigt Warnung und einfaches Formular",await pg.locator("text=Ohne Postfach verschicken wir keine Mails").count()==1 and await pg.locator("input[aria-label='Passwort des Postfachs']").count()==1)
            chk(f"{n}: Menüpunkt vorhanden",await pg.locator("a:has-text('E-Mail-Postfach')").count()>=1)
            if w==390:
                await pg.fill("input[type=email]","info@gmail.com"); await pg.locator("input[type=email]").dispatch_event("change"); await pg.wait_for_timeout(900)
                chk("Anbieter wird erkannt (Google Mail) und Server eingetragen",await pg.locator("text=Erkannt: Google Mail").count()==1 and await pg.input_value("input[placeholder='smtp.ihranbieter.de']")=="smtp.gmail.com")
                await pg.fill("input[type=email]","info@pfui.test"); await pg.locator("input[type=email]").dispatch_event("change"); await pg.wait_for_timeout(900)
                # falsches Ziel (nicht erreichbar) gibt eine verständliche Meldung, nichts wird gespeichert
                await pg.fill("input[placeholder='smtp.ihranbieter.de']","127.0.0.1"); await pg.fill("input[type=number]","8025")
                await pg.select_option("select","starttls")
                await pg.fill("input[type=password]","geheim123"); await pg.locator("button:has-text('Verbinden und testen')").click(); await pg.wait_for_timeout(2500)
                chk("Fehlschlag: nichts gespeichert, Meldung sichtbar",sql(f"select count(*) from website_dienste where kunden_id='{kA}' and smtp_enc is not null")=="0" and await pg.locator(".msg").count()>=1)
            if AXE:
                await pg.evaluate(AXE); r=await pg.evaluate("axe.run(document.body,{runOnly:['wcag2a','wcag2aa']}).then(r=>r.violations.map(v=>v.id+':'+v.nodes.length))")
                chk(f"{n}: axe ohne Verstöße",not r,r)
            chk(f"{n}: kein seitliches Überlaufen",await pg.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1"))
            chk(f"{n}: keine JS-Fehler",not errs,errs)
            await ctx.close()
        # Einrichten über die API (Testserver erlaubt unverschlüsselt) und Ansicht „verbunden“
        r=cA.put("/api/kunde/website-dienste/smtp",json={"absender":f"info@pfui{sfx}.test","host":"127.0.0.1","port":8025,"sicherung":"keine","benutzer":"","passwort":"x"}); chk("Einrichten per API",r.status_code==200,r.text)
        ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True,is_mobile=True,has_touch=True); pg=await ctx.new_page()
        await pg.goto(B+"/"); await pg.fill("#e",mA); await pg.fill("#p","InhaberPasswort1"); await pg.click("#b"); await pg.wait_for_url("**/app*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        await pg.goto(B+"/app#mailpostfach"); await pg.wait_for_selector("h2:has-text('Ihr Postfach ist verbunden')",timeout=8000)
        chk("Verbunden-Ansicht mit Testmail-Knopf",await pg.locator("button:has-text('Testmail an mich senden')").count()==1)
        await pg.locator("button:has-text('Testmail an mich senden')").click(); await pg.wait_for_timeout(1800)
        chk("Testmail kam an (Absender = Betriebsadresse)",any(f"info@pfui{sfx}.test" in str(m["From"]) for m in mails()))
        await br.close()
asyncio.run(main())
