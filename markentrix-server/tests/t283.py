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
sfx=str(int(time.time())+283)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19,"steuernummer":"","ustid":""})
def neuer_kunde(name):  # Rechnungsempfänger
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"


AXEJS="/var/tmp/axe/node_modules/axe-core/axe.min.js"; AXE=open(AXEJS).read()
kA,cA,mA=neuer_kunde("Akte")
ERW={"uebersicht":["Zustand & Verlauf","Onboarding-Checkliste","Go-live und Abnahme"],"zusammenarbeit":["Termine","Nachrichten","Briefing","Monatsberichte"],"leistungen":["Module des Kunden","Websites","Domains","Website-Dienste","Wissensbasis","Leistungen und Preise"],"finanzen":["Auftragsverarbeitungsvertrag","Angebote & Rechnungen","Buchungen","Kosten pro Monat","Wartungsvertrag"],"verlauf":["Zeitleiste","Abläufe","Änderungshistorie"],"verwaltung":["Stammdaten","Vertriebler","Portal-Zugang","Branding","Vertragsende","Daten des Kunden","Aufgabenpaket"]}
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch(); STATE=None
        ctx0=await br.new_context(); pg0=await ctx0.new_page()
        await pg0.goto(B+"/admin"); await pg0.fill("#e","chef@test.de"); await pg0.fill("#p",open("/var/tmp/pt/adminpw").read().strip()); await pg0.click("#b"); await pg0.wait_for_url("**/admin*",timeout=30000); await pg0.wait_for_selector("main",timeout=30000)
        STATE=await ctx0.storage_state(); await ctx0.close()
        for w,hh in ((1280,900),(390,844)):
            ctx=await br.new_context(viewport={"width":w,"height":hh},storage_state=STATE); pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e))); native=[]
            pg.on("dialog",lambda x:(native.append(x.message),asyncio.ensure_future(x.accept())))
            await pg.evaluate("sessionStorage.clear()") if False else None
            await pg.goto(B+f"/admin#kunde/{kA}"); await pg.wait_for_selector(".kundenreiter",timeout=10000)
            await pg.evaluate("sessionStorage.removeItem('mk-kundenreiter')")
            await pg.reload(); await pg.wait_for_selector(".kundenreiter",timeout=10000)
            tabs=[t.strip() for t in await pg.locator(".kundenreiter button").all_inner_texts()]
            chk(f"@{w} sechs Reiter in fester Reihenfolge",tabs==["Übersicht","Zusammenarbeit","Leistungen","Finanzen","Verlauf","Verwaltung"],tabs)
            ids=[("uebersicht","Übersicht"),("zusammenarbeit","Zusammenarbeit"),("leistungen","Leistungen"),("finanzen","Finanzen"),("verlauf","Verlauf"),("verwaltung","Verwaltung")]
            gesehen=[]
            for key,_ in ids:
                await pg.locator(f"#reiter-{key}").click(); await pg.wait_for_selector(f"#reiter-{key}[aria-selected=true]",timeout=20000)
                if ERW[key]: await pg.wait_for_selector(f"main h2:has-text(\"{ERW[key][0]}\")",timeout=20000)     # Zustand statt fester Wartezeit
                hs=" | ".join(x.strip() for x in await pg.locator("main h2").all_inner_texts()); gesehen.append(hs)
                fehlt=[e for e in ERW[key] if e not in hs]
                chk(f"@{w} Reiter {key}: erwartete Karten sind da",not fehlt,[fehlt,hs[:400]])
            # Übersicht enthält nichts Unzugeordnetes
            await pg.locator("#reiter-uebersicht").click(); await pg.wait_for_selector("#reiter-uebersicht[aria-selected=true]",timeout=20000); await pg.wait_for_selector(".hindernisse",timeout=20000)
            n=await pg.evaluate("[...document.querySelectorAll('.kundenreiter ~ .stack > .stack > .card, .kundenreiter ~ .stack > .stack > div')].filter(c=>!c.dataset.reiter).length")
            chk(f"@{w} jede Karte trägt ihren Reiter (keine ungeordneten)",n==0,n)
            # Hindernisse
            txt=await pg.locator(".hindernisse").inner_text()
            chk(f"@{w} Kopfbereich nennt fehlenden AVV","AVV fehlt" in txt and "Hindernisse" in txt,txt)
            await pg.locator(".hindernisse a:has-text('Ansehen')").first.click(); await pg.wait_for_selector("#reiter-finanzen[aria-selected=true]",timeout=20000)
            chk(f"@{w} Klick auf Hindernis springt in den Reiter Finanzen",await pg.locator("#reiter-finanzen").get_attribute("aria-selected")=="true")
            # Kontext erhalten: Stammdaten speichern, kein Neuladen, Reiter bleibt
            await pg.locator("#reiter-verwaltung").click(); await pg.wait_for_selector("#reiter-verwaltung[aria-selected=true]",timeout=20000); await pg.wait_for_selector("main h2:text-is(\"Stammdaten\")",timeout=20000)
            await pg.evaluate("window.__marker=42")
            if not await pg.locator("input[name=branche]").is_visible(): await pg.locator("main h2:text-is('Stammdaten')").first.click(); await pg.wait_for_selector("input[name=branche]",state="visible",timeout=20000)
            await pg.fill("input[name=branche]","Kfz-Werkstatt"); await pg.locator("form:has(input[name=branche]) button[type=submit], form:has(input[name=branche]) button.btn").first.click()
            for _ in range(60):      # auf den Speicherzustand warten (Datenbank), nicht auf eine feste Zeit
                if sql(f"select branche from kunden where id='{kA}'")=="Kfz-Werkstatt": break
                await pg.wait_for_timeout(250)
            chk(f"@{w} nach Speichern: Seite nicht neu geladen und Reiter bleibt",await pg.evaluate("window.__marker")==42 and await pg.locator("#reiter-verwaltung").get_attribute("aria-selected")=="true")
            chk(f"@{w} Speichern wirkt",sql(f"select branche from kunden where id='{kA}'")=="Kfz-Werkstatt")
            # Neu laden der Seite: gemerkter Reiter
            await pg.reload(); await pg.wait_for_selector(".kundenreiter",timeout=10000)
            chk(f"@{w} Reiter bleibt nach echtem Neuladen",await pg.locator("#reiter-verwaltung").get_attribute("aria-selected")=="true")
            chk(f"@{w} Tastatur: Reiter sind Schaltflächen mit Rolle tab",await pg.locator(".kundenreiter button[role=tab]").count()==6)
            chk(f"@{w} kein seitliches Überlaufen",await pg.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1"))
            for _ in range(80):
                if await pg.evaluate("document.getAnimations().filter(a=>a.effect.getComputedTiming().iterations!==Infinity).every(a=>a.playState==='finished')"): break
                await pg.wait_for_timeout(250)     # Übergänge abgeschlossen (sonst misst axe halbtransparente Farben)
            await pg.evaluate(AXE); r=await pg.evaluate("axe.run(document.body,{runOnly:['wcag2a','wcag2aa']}).then(r=>r.violations.map(v=>v.id+':'+v.nodes.length))")
            chk(f"@{w} axe ohne Verstöße",not r,r)
            chk(f"@{w} keine JS-Fehler, keine Browserdialoge",not errs and not native,[errs,native])
            await ctx.close()
        await br.close()
asyncio.run(main())
