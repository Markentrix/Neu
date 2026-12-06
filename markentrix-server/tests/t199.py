"""Browser-Test: Demo-Konten in den Admin-Einstellungen anlegen, Demo-Kunde und Demo-Vertriebler ansehen (Inhalt sichtbar), entfernen (Handy 390 px und Desktop 1280 px)."""
import asyncio, httpx, os, sys
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
AXEJS="/var/tmp/axe/node_modules/axe-core/axe.min.js"
if not os.path.exists(AXEJS): print("FAIL axe-core fehlt"); sys.exit(0)
AXE=open(AXEJS).read()
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200

async def offen(pg):
    await pg.goto(B+"/admin#einstellungen"); await pg.wait_for_selector("h2:text-is('Demo-Konten')",timeout=10000)
    await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=10000)
    if not await pg.locator("button:has-text('Demo-Daten')").first.is_visible(): await pg.click("h2:text-is('Demo-Konten')")

async def lauf(br,w,h):
    a.delete("/api/admin/demo")
    ctx=await br.new_context(viewport={"width":w,"height":h},has_touch=w<500,bypass_csp=True); pg=await ctx.new_page(); errs=[]
    pg.on("pageerror",lambda e:errs.append(str(e)))
    await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
    await offen(pg)
    await pg.click("button:text-is('Demo-Daten anlegen')"); await pg.wait_for_selector("button:has-text('Demo-Kunde ansehen')",timeout=8000)
    chk(f"{w}px: Demo angelegt, beide Ansehen-Knöpfe da",await pg.locator("button:has-text('Demo-Vertriebler ansehen')").count()==1)
    r=await pg.evaluate("axe.run(Array.from(document.querySelectorAll('h2')).find(x=>x.textContent==='Demo-Konten').parentElement).then(r=>r.violations.map(v=>v.id))") if False else None
    await pg.add_script_tag(content=AXE)
    r=await pg.evaluate("axe.run(Array.from(document.querySelectorAll('h2')).find(x=>x.textContent==='Demo-Konten').parentElement).then(r=>r.violations.map(v=>v.id+': '+v.nodes.map(n=>n.target.join(' ')).slice(0,2).join(' | ')))")
    chk(f"{w}px: Karte barrierefrei (axe)",not r,r)
    await pg.click("button:has-text('Demo-Kunde ansehen')"); await pg.wait_for_url("**/app*",timeout=8000); await pg.wait_for_selector("#ansichtbalken",timeout=8000)
    await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=10000); await pg.wait_for_timeout(800)
    t=await pg.inner_text("body"); chk(f"{w}px: Kundenportal zeigt Demo-Firma und Anfragen","Autohaus Beispiel" in t or "Erika" in t,t[:300])
    chk(f"{w}px: kein seitliches Überlaufen (Kunde)",await pg.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"))
    await pg.click("#ansichtbalken button"); await pg.wait_for_url("**/admin*",timeout=8000)
    await offen(pg)
    await pg.click("button:has-text('Demo-Vertriebler ansehen')"); await pg.wait_for_url("**/vertrieb*",timeout=8000); await pg.wait_for_selector("#ansichtbalken",timeout=8000)
    await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=10000); await pg.wait_for_timeout(800)
    chk(f"{w}px: Vertriebsportal zeigt Inhalt",len((await pg.inner_text("body")).strip())>300)
    chk(f"{w}px: kein seitliches Überlaufen (Vertrieb)",await pg.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"))
    await pg.click("#ansichtbalken button"); await pg.wait_for_url("**/admin*",timeout=8000)
    await offen(pg); pg.once("dialog",lambda d:asyncio.ensure_future(d.accept()))
    await pg.click("button:text-is('Demo-Daten entfernen')"); await pg.wait_for_selector("button:text-is('Demo-Daten anlegen')",timeout=8000)
    chk(f"{w}px: Entfernen räumt auf",a.get("/api/admin/demo").json()["vorhanden"] is False)
    chk(f"{w}px: keine JavaScript-Fehler",not errs,errs)
    await ctx.close()

async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w,h in ((390,800),(1280,900)): await lauf(br,w,h)
        await br.close()
asyncio.run(main())
