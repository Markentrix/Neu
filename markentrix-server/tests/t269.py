import httpx, time, subprocess, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
"""Admin am Handy: Lead mit Ablauf 1 Anrufen, 2 Fragen, 3 Termin, 4 Abschluss; Kunde mit Übersichtskarte."""
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+12000)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
lid=a.post("/api/admin/leads",json={"firma":f"Ablauf Lead {sfx}","telefon":f"0518{sfx}","ansprache_grundlage":"anfrage","ort":"Celle","branche":"Tiefbau"}).json()["id"]
kid=a.post("/api/admin/kunden",json={"firma":f"Ueb Kunde {sfx}","ansprechpartner":"Max Muster","email":f"u{sfx}@kunde.de","telefon":f"0517{sfx}"}).json().get("id")
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":844},bypass_csp=True,has_touch=True,is_mobile=True); pg=await ctx.new_page(); fe=[]
        pg.on("pageerror",lambda e: fe.append(str(e)))
        await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
        await pg.evaluate("sessionStorage.clear()")
        await pg.goto(B+f"/admin#lead/{lid}"); await pg.reload(); await pg.wait_for_selector(".ablaufleiste",timeout=15000); await pg.wait_for_timeout(800)
        r=await pg.evaluate("""(()=>{const l=[...document.querySelectorAll('.ablaufleiste button')];return {n:l.length,on:l.findIndex(b=>b.classList.contains('on')),
          tabs:[...document.querySelectorAll('.tabs button')].map(b=>b.textContent.trim()),ueber:document.documentElement.scrollWidth-innerWidth,
          gross:!!document.querySelector('.leadkopf a.btn[href^="tel:"]'),ft:document.querySelector('.leadfakten')?.textContent||''}})()""")
        chk("Admin-Lead: vier Schritte 1 bis 4, Schritt 1 aktiv",r["n"]==4 and r["on"]==0,r)
        chk("Admin-Lead: keine Reiter mehr, Angebot und Details als zugeklappte Abschnitte",len(r["tabs"])==0 and await pg.locator("details.leadabschnitt").count()==2,r)
        chk("Admin-Lead: großer Anruf-Knopf im Schritt 1 und Faktenzeile",r["gross"] and "Celle" in r["ft"] and "Tiefbau" in r["ft"],r)
        chk("Admin-Lead: kein seitliches Überlaufen",r["ueber"]<=1,r)
        chk("Admin-Lead: Firmenname sichtbar, Status und Temperatur nur unter Mehr",await pg.evaluate("(()=>{const h1=document.querySelector(\".leadkopf>h1\");return !!h1&&h1.getBoundingClientRect().height>10&&document.querySelectorAll(\".leadkopf>select\").length===0&&document.querySelectorAll(\".leadkopf .mehr-liste select\").length>=2})()"))
        chk("Admin-Lead: Frage „Wie ging der Anruf?“ im Schritt 1",await pg.locator("h2:has-text('Wie ging der Anruf?')").count()==1)
        chk("Daten als Zeilen (Label links, Wert rechts)",await pg.evaluate("(()=>{const d=document.querySelector('.leaddaten>div');return !!d&&getComputedStyle(d).display==='grid'})()"))
        await pg.locator(".ablaufleiste button").nth(1).click(); await pg.wait_for_timeout(1500)
        chk("Schritt 2 Fragen zeigt Gesprächsbogen",await pg.locator("text=Gesprächsbogen").count()>=1)
        chk("Bogen: eine Frage pro Bildschirm, kurze Seite",await pg.locator(".bogenfragetext").count()==1 and await pg.evaluate("document.querySelector('.bogenkarte').getBoundingClientRect().height")<900)
        await pg.locator(".bogenkarte textarea").first.fill("Test Antwort"); await pg.wait_for_timeout(300)
        await pg.locator(".bogennav button:has-text('Nächste Frage')").click(); await pg.wait_for_timeout(600)
        chk("Bogen: Weiter zeigt Frage 2, Punkt 1 als beantwortet",await pg.locator(".bogenkarte >> text=Frage 2 von 6").count()==1 and await pg.locator(".bogenpunkte button.ok").count()==1)
        await pg.locator(".bogenpunkte button").nth(6).click(); await pg.wait_for_timeout(500)
        chk("Bogen: letzter Punkt C zeigt die Übergabe an den Closer",await pg.locator(".bogenkarte >> text=Übergabe an den Closer").count()>=1)
        await pg.locator(".ablaufleiste button").nth(2).click(); await pg.wait_for_timeout(1500)
        chk("Schritt 3 Termin zeigt Termin-Karte",await pg.locator(".ablauffeld .card").count()>=1)
        chk("Termin: kein [object …] im Text",await pg.locator(".ablauffeld .card").count()>=1 and "[object" not in await pg.locator(".ablauffeld").inner_text())
        await pg.locator(".ablaufleiste button").nth(3).click(); await pg.wait_for_timeout(1500)
        chk("Schritt 4 Abschluss mit Knopf Zur Lead-Liste",await pg.locator("button:has-text('Zur Lead-Liste'), button:has-text('Nächster Lead')").count()==1)
        await pg.locator("summary:has-text('Details')").click(); await pg.wait_for_timeout(1200)
        await pg.wait_for_timeout(300)
        chk("Details: Verlauf vorhanden",await pg.locator("h2:text-is('Verlauf')").count()==1)
        # Kunde
        await pg.goto(B+f"/admin#kunde/{kid}"); await pg.reload(); await pg.wait_for_selector(".kundenuebersicht",timeout=15000); await pg.wait_for_timeout(800)
        r=await pg.evaluate("""(()=>{const c=document.querySelector('.kundenuebersicht');return {txt:c.textContent,tel:!!c.querySelector('a[href^="tel:"]'),mail:!!c.querySelector('a[href^="mailto:"]'),
          ueber:document.documentElement.scrollWidth-innerWidth,erst:document.querySelector('.main .stack').children[1]===c||!!c.previousElementSibling}})()""")
        chk("Kunde: Übersichtskarte mit Ansprechpartner, Anrufen und E-Mail",("Max Muster" in r["txt"]) and r["tel"] and r["mail"],r)
        chk("Kunde: Übersicht nennt Paket, Module, Buchungen, Zugänge",all(x in r["txt"] for x in ["Paket","Module","Buchungen","Zugänge"]),r)
        chk("Kunde: kein seitliches Überlaufen",r["ueber"]<=1,r)
        chk("Kunde: Firmenname sichtbar, vier Reiter in einer Zeile",await pg.evaluate("(()=>{const h1=document.querySelector(\".kundenkopf>h1\");const s=document.querySelector(\".main .tabs\");return !!h1&&h1.getBoundingClientRect().height>10&&!!s&&s.querySelectorAll(\"button\").length===4&&s.getBoundingClientRect().height<70})()"))
        await pg.screenshot(path="/tmp/k269.png")
        chk("Keine JavaScript-Fehler",not fe,fe)
        await br.close()
asyncio.run(ui())
