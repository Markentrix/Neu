"""Fragebogen v2 in der Oberfläche: Rollen erklärt, 3 Teile, Fortschritt, Abschicken; Admin sieht Sicherheit und Begründung."""
import httpx, time, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+4000)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"fb{sfx}@v.de"
pid=a.post("/api/admin/vertrieb/partner",json={"name":f"Frage Test {sfx}","email":adr,"status":"aktiv"}).json()["id"]
tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"FragePasswort2026xx"})
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (1280,390):
            ctx=await br.new_context(viewport={"width":w,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
            if w==390:
                a.post(f"/api/admin/vertrieb/partner/{pid}/eignung/zuruecksetzen")
            await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","FragePasswort2026xx"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.evaluate("fetch('/api/vertrieb/verpflichtung',{method:'POST',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({name:'Test Person',akzeptiert:true})})"); await pg.wait_for_timeout(800); await pg.goto(B+"/vertrieb#eignung"); await pg.reload(); await pg.wait_for_selector("h1:has-text('Kurzer Fragebogen')",timeout=10000)
            await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=10000)
            t=await pg.locator("main").inner_text()
            chk(f"Beide Aufgaben werden erklärt ({w}px)","Setter:" in t and "Closer:" in t)
            chk(f"Drei Teile sichtbar ({w}px)","Teil 1 von 3" in t and "Teil 2 von 3" in t and "Teil 3 von 3" in t)
            chk(f"21 Fragen ({w}px)",await pg.locator("input[type=radio]").evaluate_all("els=>new Set(els.map(e=>e.name)).size")==21)
            chk(f"Kein seitliches Überlaufen ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            await pg.click("button:has-text('Fragebogen abschicken')"); await pg.wait_for_timeout(500)
            chk(f"Unvollständig: klare Meldung mit Zahl ({w}px)","Es fehlen noch 21" in await pg.locator("main").inner_text())
            for n in await pg.locator("input[type=radio]").evaluate_all("els=>[...new Set(els.map(e=>e.name))]"):
                await pg.locator(f"input[name='{n}']").first.check()
            chk(f"Fortschritt zählt mit ({w}px)","21 von 21 beantwortet" in await pg.locator("main").inner_text())
            await pg.click("button:has-text('Fragebogen abschicken')"); await pg.wait_for_url("**#einfuehrung",timeout=8000)
            d=a.get(f"/api/admin/vertrieb/partner/{pid}/eignung").json()
            chk(f"Abgegeben: Admin sieht Sicherheit und Begründung ({w}px)",d["abgegeben"] and d["sicherheit"] in ("eindeutig","knapp") and "Setter" in d["begruendung"] and d["version"]==2,d)
            chk(f"Keine JavaScript-Fehler ({w}px)",not fe,fe)
            await ctx.close()
        await br.close()
asyncio.run(ui())
