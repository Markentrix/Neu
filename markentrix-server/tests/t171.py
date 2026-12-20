"""App-Gefühl Teil 2: Seitenübergang (vor/zurück), Platzhalter beim ersten Laden, Admin-Aufgabe sofort weg, Startbilder, Face-ID-Angebot."""
import httpx, time, asyncio
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":PW})
sfx=str(int(time.time()))
kid=a.post("/api/admin/kunden",json={"firma":"Uebergang "+sfx,"ansprechpartner":"U U","email":f"u{sfx}@s.de","telefon":"0511 1","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
mail="chef@test.de"
a.post("/api/admin/aufgaben",json={"titel":"Weg-Aufgabe "+sfx,"zustaendig":mail})
for f in ("admin","kunde","vertrieb","login","einladung"):
    t=httpx.get(B+f"/static/{f}.html").text
    chk(f"Startbilder in {f}.html",t.count("apple-touch-startup-image")>=8 and 'viewport-fit=cover' in t)
r=httpx.get(B+"/static/icons/start/1170x2532.png"); chk("Startbild abrufbar",r.status_code==200 and r.headers["content-type"]=="image/png" and len(r.content)>1000)
async def spaet(r): await asyncio.sleep(1.2); await r.continue_()
async def langsam(r): await asyncio.sleep(1.5); await r.continue_()
async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True,has_touch=True,is_mobile=True); pg=await ctx.new_page(); errs=[]
        pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.on("dialog",lambda d: asyncio.ensure_future(d.dismiss()))
        await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        # Platzhalter beim ersten Laden
        await pg.route("**/api/admin/heute",lambda r: asyncio.ensure_future(spaet(r)))
        await pg.goto(B+"/admin#meintag"); await pg.wait_for_timeout(500)
        chk("Erster Aufbau: Platzhalter-Gerüst sichtbar",await pg.locator(".skelett .skel").count()>=3,await pg.evaluate("document.getElementById('app').innerHTML.slice(0,300)"))
        await pg.wait_for_selector(".main",timeout=8000); await pg.unroute("**/api/admin/heute")
        chk("Platzhalter verschwindet, wenn die Seite da ist",await pg.locator(".skelett").count()==0)
        # Seitenübergang
        await pg.evaluate("window.__r=[]; new MutationObserver(()=>{const m=document.querySelector('.main.seiteneu'); if(m) window.__r.push(m.className)}).observe(document.getElementById('app'),{attributes:true,subtree:true,childList:true,attributeFilter:['class']})")
        await pg.evaluate(f"location.hash='#kunde/{kid}'"); await pg.wait_for_timeout(1200)
        rr=await pg.evaluate("window.__r"); chk("Akte öffnen: Seite schiebt von rechts (Klasse vor)",any("vor" in x.split() for x in rr),rr)
        await pg.evaluate("window.__r=[]"); await pg.evaluate("history.back()"); await pg.wait_for_timeout(1200)
        rr=await pg.evaluate("window.__r"); chk("Zurück: Seite schiebt von links (Klasse zurueck)",any("zurueck" in x.split() for x in rr),rr)
        await pg.evaluate("window.__r=[]"); await pg.evaluate("location.hash='#leads'"); await pg.wait_for_timeout(1200)
        rr=await pg.evaluate("window.__r"); chk("Wechsel zwischen Hauptseiten: nur Einblenden",bool(rr) and not any(("vor" in x.split() or "zurueck" in x.split()) for x in rr),rr)
        chk("Übergang ohne seitliches Überlaufen",await pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
        # Aufgabe sofort weg
        await pg.goto(B+"/admin#meintag"); await pg.wait_for_selector("text=Weg-Aufgabe "+sfx,timeout=8000)
        await pg.route("**/api/admin/aufgaben/*",lambda r: asyncio.ensure_future(langsam(r)))
        li=pg.locator("li",has_text="Weg-Aufgabe "+sfx).first
        await li.locator("text=Erledigt").click(); await pg.wait_for_timeout(400)
        chk("Aufgabe verschwindet sofort, noch vor der Server-Antwort",await li.evaluate("e=>e.classList.contains('weg')"))
        await pg.wait_for_timeout(2800); await pg.unroute("**/api/admin/aufgaben/*")
        chk("Aufgabe ist danach wirklich erledigt (nicht mehr in der Liste)",await pg.locator("li",has_text="Weg-Aufgabe "+sfx).count()==0)
        # Fehlerfall: Eintrag kommt zurück
        a.post("/api/admin/aufgaben",json={"titel":"Fehler-Aufgabe "+sfx,"zustaendig":mail})
        await pg.reload(); await pg.wait_for_selector("text=Fehler-Aufgabe "+sfx,timeout=8000)
        await pg.route("**/api/admin/aufgaben/*",lambda r: r.fulfill(status=500,json={"detail":"kaputt"}))
        li=pg.locator("li",has_text="Fehler-Aufgabe "+sfx).first; await li.locator("text=Erledigt").click(); await pg.wait_for_timeout(900)
        chk("Bei Serverfehler kommt die Aufgabe zurück",not await li.evaluate("e=>e.classList.contains('weg')"))
        await pg.unroute("**/api/admin/aufgaben/*")
        # Face-ID-Angebot
        await pg.goto(B+"/admin#meintag"); await pg.wait_for_selector(".main")
        await pg.evaluate("localStorage.removeItem('mk_passkey_angebot')")
        await pg.evaluate("import('/static/js/passkeyangebot.js').then(m=>m.passkeyAngebot({erzwingen:true}))"); await pg.wait_for_selector("#passkeyangebot",timeout=4000)
        chk("Face-ID-Angebot erscheint",True)
        bs=await pg.evaluate("[...document.querySelectorAll('#passkeyangebot button')].map(b=>[b.textContent,Math.round(b.getBoundingClientRect().height)])")
        chk("Face-ID-Angebot: drei Knöpfe, mindestens 44 px",len(bs)==3 and all(x[1]>=44 for x in bs),bs)
        await pg.click("#passkeyangebot >> text=Später"); chk("„Später“ blendet aus und merkt sich den Zeitpunkt",await pg.locator("#passkeyangebot").count()==0 and (await pg.evaluate("localStorage.getItem('mk_passkey_angebot')")).isdigit())
        await pg.evaluate("import('/static/js/passkeyangebot.js').then(m=>m.passkeyAngebot())"); await pg.wait_for_timeout(600)
        chk("Im Browser (nicht installiert) kommt kein Angebot",await pg.locator("#passkeyangebot").count()==0)
        await pg.evaluate("localStorage.removeItem('mk_passkey_angebot')")
        await pg.evaluate("import('/static/js/passkeyangebot.js').then(m=>m.passkeyAngebot({erzwingen:true}))"); await pg.wait_for_selector("#passkeyangebot")
        await pg.click("#passkeyangebot >> text=Nicht mehr fragen"); chk("„Nicht mehr fragen“ wird gemerkt",await pg.evaluate("localStorage.getItem('mk_passkey_angebot')")=="nie")
        chk("keine JS-Fehler",not errs,errs); await br.close()
asyncio.run(main())
