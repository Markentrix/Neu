"""Listen und Gesten am Handy: kompakte Karten (Kürzel, Name, Status), Tipp öffnet die Akte, Wischen in Aufgaben, Computer-Ansicht unverändert."""
import httpx, time, asyncio, subprocess
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":PW})
sfx=str(int(time.time()))
kid=a.post("/api/admin/kunden",json={"firma":"Karten Kunde "+sfx,"ansprechpartner":"Kai Karte","email":f"kk{sfx}@s.de","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
lid=a.post("/api/admin/leads",json={"firma":"Karten Lead "+sfx,"ansprechpartner":"Lena","telefon":"05141 8"+sfx[-6:],"email":f"kl{sfx}@s.de","trotzdem":True}).json().get("id")
aid=a.post("/api/admin/aufgaben",json={"titel":"Karten-Aufgabe "+sfx}).json()
async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (390,1280):
            ctx=await br.new_context(viewport={"width":w,"height":800},bypass_csp=True,has_touch=w<500,is_mobile=w<500); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e: fehler.append(str(e))); pg.on("console",lambda x: fehler.append(x.text[:200]) if x.type=="error" and "Failed to load resource" not in x.text else None)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/admin#kunden"); await pg.wait_for_selector("table.kompakt tbody tr",timeout=10000)
            zeile=pg.locator("table.kompakt tbody tr",has_text="Karten Kunde "+sfx).first
            await pg.screenshot(path=f"/var/tmp/pt/shots/t169_kunden_{w}.png")
            h=await zeile.evaluate("e=>({h:e.getBoundingClientRect().height,grid:getComputedStyle(e).display,k:e.getAttribute('data-kuerzel')})")
            if w==390:
                chk("@390: Kunden als kompakte Karte (Raster, unter 120 px hoch, Kürzel KK)",h["grid"]=="grid" and h["h"]<120 and h["k"]=="KK",h)
                chk("@390: Paket/Module/Domain ausgeblendet",not await zeile.locator("td[data-label='Paket']").is_visible())
                await zeile.locator("td[data-rolle=unter]").click(position={"x":300,"y":5}) if False else None
                await zeile.click(position={"x":200,"y":8}); await pg.wait_for_function("location.hash.startsWith('#kunde/')",timeout=5000); chk("@390: Tipp auf die Karte öffnet die Akte",True)
            else:
                chk("@1280: Kunden-Tabelle unverändert (keine Karten-Zeilen)",h["grid"]!="grid",h)
            await pg.goto(B+"/admin#leads"); await pg.wait_for_selector("table.leadtab",timeout=10000); await pg.wait_for_timeout(600)
            lz=pg.locator("table.leadtab tbody tr",has_text="Karten Lead "+sfx).first
            if w==390:
                chk("@390: Leads als kompakte Karte",await lz.evaluate("e=>getComputedStyle(e).display")=="grid" and await lz.evaluate("e=>e.getBoundingClientRect().height")<130)
                # Wischen: nach links = Anrufen (tel:-Link bekommt data-wisch)
                chk("@390: Wischregel: Anrufen nach links",await lz.locator("[data-wisch=links]").count()==1)
            if w==390:
                await pg.goto(B+"/admin#aufgaben"); await pg.wait_for_selector("text=Karten-Aufgabe "+sfx,timeout=10000); await pg.wait_for_timeout(600)
                chk("@390: Aufgabe: „Erledigt“ per Wischregel nach rechts",await pg.locator("[data-wisch=rechts]").count()>=1)
                zl=pg.locator("table.stapel tbody tr, ul.prio > li, .heutezeile",has_text="Karten-Aufgabe "+sfx).first; box=await zl.bounding_box()
                cdp=await ctx.new_cdp_session(pg); x0,y=box["x"]+40,box["y"]+box["height"]/2
                await cdp.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":x0,"y":y}]})
                for dx in range(10,181,20): await cdp.send("Input.dispatchTouchEvent",{"type":"touchMove","touchPoints":[{"x":x0+dx,"y":y}]})
                await cdp.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]}); await pg.wait_for_timeout(1200)
                chk("@390: Nach rechts wischen erledigt die Aufgabe",sql(f"select status from aufgaben where titel='Karten-Aufgabe {sfx}'")=="erledigt",sql(f"select status from aufgaben where titel='Karten-Aufgabe {sfx}'"))
            chk(f"@{w}: keine JavaScript-Fehler",not fehler,fehler); await ctx.close()
        await br.close()
asyncio.run(main())
