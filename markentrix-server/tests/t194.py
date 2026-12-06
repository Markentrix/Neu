"""Browser-Test: „Ansehen als“ aus dem Admin heraus (Kunde und Vertriebler), Balken, nur lesen, Beenden bringt zurück (Handy 390 px und Desktop 1280 px)."""
import asyncio, httpx, time, os, sys
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
AXEJS="/var/tmp/axe/node_modules/axe-core/axe.min.js"
if not os.path.exists(AXEJS): print("FAIL axe-core fehlt"); sys.exit(0)
AXE=open(AXEJS).read()
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
sfx=str(int(time.time())+194)

async def lauf(br,w,h):
    k=a.post("/api/admin/kunden",json={"firma":f"Browser Ansicht {sfx} {w}","ansprechpartner":"Bea Browser","email":f"ba{sfx}{w}@k.de","telefon":"0511 5","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()["id"]
    p=a.post("/api/admin/vertrieb/partner",json={"name":f"Vera Browser {sfx} {w}","email":f"vb{sfx}{w}@v.de","status":"aktiv","einladen":True}).json()["id"]
    ctx=await br.new_context(viewport={"width":w,"height":h},has_touch=w<500,bypass_csp=True); pg=await ctx.new_page(); errs=[]; gesperrt=[]
    pg.on("pageerror",lambda e:errs.append(str(e)))
    async def antwort(r):
        if r.status==403 and "/api/" in r.url:
            try:
                if "Ansichtsmodus" in await r.text(): gesperrt.append(r.request.method+" "+r.url)
            except Exception: pass
    pg.on("response",lambda r:asyncio.ensure_future(antwort(r)))
    await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
    for art,hash_,knopf,pfad,wort in (("Kunde","#kunde/"+k,"Ansehen als Kunde","/app","Kunde"),("Vertriebler","#partner/"+p,"Ansehen als Vertriebler","/vertrieb","Vertriebler")):
        await pg.goto(B+"/admin"+hash_); await pg.wait_for_selector(f"button:has-text('{knopf}')",timeout=8000)
        chk(f"{w}px {art}: Knopf „{knopf}“ im Admin",True)
        await pg.click(f"button:has-text('{knopf}')"); await pg.wait_for_url(f"**{pfad}*",timeout=8000)
        await pg.wait_for_selector("#ansichtbalken",timeout=8000)
        t=await pg.inner_text("#ansichtbalken")
        chk(f"{w}px {art}: Balken nennt Rolle und „nur Ansehen“",wort in t and "nur Ansehen" in t and "Ansicht beenden" in t,t)
        await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=10000); await pg.wait_for_timeout(600)
        chk(f"{w}px {art}: Seite zeigt Inhalt (kein leerer Bildschirm)",len((await pg.inner_text("body")).strip())>200)
        chk(f"{w}px {art}: kein seitliches Überlaufen",await pg.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"))
        await pg.add_script_tag(content=AXE)
        r=await pg.evaluate("axe.run(document.querySelector('#ansichtbalken')).then(r=>r.violations.map(v=>v.id+': '+v.nodes.map(n=>n.target.join(' ')).slice(0,2).join(' | ')))")
        chk(f"{w}px {art}: Balken barrierefrei (axe)",not r,r)
        await pg.click("#ansichtbalken button"); await pg.wait_for_url("**/admin*",timeout=8000)
        chk(f"{w}px {art}: Beenden bringt zurück in den Admin",await pg.locator("#ansichtbalken").count()==0)
    chk(f"{w}px: keine JavaScript-Fehler",not errs,errs)
    echt=[g for g in set(gesperrt) if not g.endswith("/api/me/nutzung")]   # Nutzungszähler bleibt bewusst gesperrt: Ansehen zählt nicht als Kundennutzung
    chk(f"{w}px: außer dem Nutzungszähler wird beim bloßen Ansehen nichts Gesperrtes angefragt",not echt,sorted(echt))
    await ctx.close()

async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w,h in ((390,800),(1280,900)): await lauf(br,w,h)
        await br.close()
asyncio.run(main())
