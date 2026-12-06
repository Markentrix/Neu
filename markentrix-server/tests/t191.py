"""Browser-Test: Vertriebler entfernen (Karte auf der Vertriebler-Seite, Handy 390 px und Desktop 1280 px), inkl. Barrierefreiheit und JS-Fehler."""
import asyncio, httpx, time, os, sys, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
AXEJS="/var/tmp/axe/node_modules/axe-core/axe.min.js"
if not os.path.exists(AXEJS): print("FAIL axe-core fehlt"); sys.exit(0)
AXE=open(AXEJS).read()
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
sfx=str(int(time.time())+191)

async def lauf(br,w,h):
    ctx=await br.new_context(viewport={"width":w,"height":h},has_touch=w<500,bypass_csp=True); pg=await ctx.new_page(); errs=[]
    pg.on("pageerror",lambda e:errs.append(str(e)))
    await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
    pid=a.post("/api/admin/vertrieb/partner",json={"name":f"Browser Berta {sfx} {w}","email":f"bb{sfx}{w}@v.de","status":"aktiv","einladen":False}).json()["id"]
    await pg.goto(B+"/admin#partner/"+pid); await pg.wait_for_selector("h2:text('Vertriebler entfernen')",timeout=8000)
    chk(f"{w}px: Karte zeigt „Endgültig löschen“",await pg.locator("button:text-is('Endgültig löschen')").count()==1)
    chk(f"{w}px: kein seitliches Überlaufen",await pg.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"))
    await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=8000); await pg.wait_for_timeout(500)
    await pg.add_script_tag(content=AXE)
    r=await pg.evaluate("axe.run(document.querySelector('main')||document.body).then(r=>r.violations.map(v=>v.id+': '+v.nodes.map(n=>n.target.join(' ')).slice(0,2).join(' | ')))")
    chk(f"{w}px: Barrierefreiheit (axe)",not r,r)
    pg.once("dialog",lambda d:asyncio.ensure_future(d.accept()))
    await pg.click("button:text-is('Endgültig löschen')"); await pg.wait_for_function("location.hash==='#vertrieb'",timeout=8000)
    chk(f"{w}px: nach dem Löschen zurück zur Liste, Vertriebler ist weg",sql(f"select count(*) from vertriebspartner where id='{pid}'")=="0")
    chk(f"{w}px: keine JavaScript-Fehler",not errs,errs)
    await ctx.close()

async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w,h in ((390,800),(1280,900)): await lauf(br,w,h)
        await br.close()
asyncio.run(main())
