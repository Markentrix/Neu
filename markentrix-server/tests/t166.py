"""Kalender plus im Browser @390/1280 px: Ansicht mit allen Quellen, Filter, Termin-Dialog mit Serie, Termin in der Kundenakte, Abo-Karte, Barrierefreiheit, ohne Überlaufen."""
import httpx, time, subprocess, asyncio, os
from datetime import date, timedelta
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":PW})
sfx=str(int(time.time()))
kid=a.post("/api/admin/kunden",json={"firma":"Kal Browser "+sfx,"ansprechpartner":"Kai Kal","email":f"kb{sfx}@s.de","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
heute=date.today(); morgen=(heute+timedelta(days=1)).isoformat()
a.post("/api/admin/kalender/termine",json={"titel":"Serie "+sfx,"start":morgen+"T09:00","ende":morgen+"T10:00","wiederholung":"taeglich","wiederholung_bis":(heute+timedelta(days=5)).isoformat()})
a.post("/api/admin/aufgaben",json={"titel":"Kal-Auf "+sfx,"faellig_am":morgen})
AXE=open("/var/tmp/axe/node_modules/axe-core/axe.min.js").read()
async def axe(pg): 
    await pg.add_script_tag(content=AXE)
    return await pg.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa']}).then(r=>r.violations.map(v=>v.id+' '+v.nodes[0].target.join(' ')))")
async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (390,1280):
            ctx=await br.new_context(viewport={"width":w,"height":900},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e: fehler.append(str(e))); pg.on("console",lambda x: x.type=="error" and "favicon" not in x.text and "Failed to load resource" not in x.text and fehler.append(x.text))
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+f"/admin#kalender?a=woche&t={morgen}"); await pg.wait_for_selector("h1:text('Kalender')",timeout=10000); await pg.wait_for_selector(".kalchip",timeout=10000)
            txt=await pg.inner_text("main") if await pg.locator("main").count() else await pg.inner_text("body")
            chk(f"@{w}: Serie, Aufgabe und Filter sichtbar","Serie "+sfx in txt and "Kal-Auf "+sfx in txt and "Aufgaben" in txt,txt[:200])
            await pg.goto(B+"/admin#kalender"); await pg.wait_for_selector("h1",state="attached",timeout=10000); await pg.wait_for_timeout(900)
            if w==390:
                await pg.wait_for_selector(".kalstreifen",timeout=8000)
                ax=await axe(pg); ov=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
                chk("@390: Tagesansicht ist Standard, barrierefrei, ohne Überlaufen",not ax and ov<=0,(ax,ov))
                await pg.locator(".kalstag").nth(6).click(); await pg.wait_for_timeout(400)
                chk("@390: Tag wählbar",await pg.locator(".kalstag.on").count()==1)
                vor=await pg.inner_text(".kaltagliste h2"); await pg.click("button[aria-label='Weiter']"); await pg.wait_for_timeout(500)
                chk("@390: Weiter springt einen Tag",await pg.inner_text(".kaltagliste h2")!=vor)
                chk("@390: doppelte Seitenüberschrift ausgeblendet",await pg.evaluate("(()=>{const r=document.querySelector('.top h1').getBoundingClientRect();return r.width<=1})()"))
            else:
                chk("@1280: Monatsansicht ist Standard",await pg.locator(".kalmonat").count()==1)
            await pg.click("button.kalfchip:text-is('Aufgaben')"); await pg.wait_for_timeout(500)
            chk(f"@{w}: Filter blendet Aufgaben aus","Kal-Auf "+sfx not in (await pg.inner_text("body")))
            await pg.click("button.kalfchip:text-is('Aufgaben')"); await pg.wait_for_timeout(500)
            chk(f"@{w}: Abo-Karte da",await pg.is_visible("text=Kalender auf dem Handy oder in Outlook"))
            ax=await axe(pg); ov=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
            chk(f"@{w}: Kalender ohne Barrierefreiheits-Verstoß und ohne Überlaufen",not ax and ov<=0,(ax,ov))
            await pg.goto(B+f"/admin#kalender?a=woche&t={morgen}"); await pg.wait_for_selector(".kalchip",timeout=10000)
            await pg.click("button:text-is('+ Termin')"); await pg.wait_for_selector("input[aria-label='Titel']")
            await pg.fill("input[aria-label='Titel']","Browser-Termin "+sfx); await pg.fill("input[aria-label='Beginn']",morgen+"T14:00"); await pg.fill("input[aria-label='Ende']",morgen+"T15:00")
            await pg.select_option("select[aria-label='Wiederholung']","woechentlich"); await pg.select_option("select[aria-label='Erinnerung']","30"); await pg.fill("input[aria-label='Ort']","Celle")
            ax=await axe(pg); chk(f"@{w}: Termin-Dialog barrierefrei",not ax,ax)
            await pg.click("button:text-is('Speichern')"); await pg.wait_for_selector("input[aria-label='Titel']",state="detached",timeout=8000)
            await pg.wait_for_selector(f".kalchip:has-text('Browser-Termin {sfx}')",timeout=8000)
            chk(f"@{w}: neuer Termin erscheint im Kalender",True)
            await pg.click(f".kalchip:has-text('Browser-Termin {sfx}') >> nth=0"); await pg.wait_for_selector("input[aria-label='Titel']")
            chk(f"@{w}: Bearbeiten lädt Serie und Ort",await pg.input_value("select[aria-label='Wiederholung']")=="woechentlich" and await pg.input_value("input[aria-label='Ort']")=="Celle")
            pg.once("dialog",lambda d: asyncio.ensure_future(d.dismiss()))
            await pg.click("button:text-is('Löschen')"); await pg.wait_for_selector("input[aria-label='Titel']",state="detached",timeout=8000)
            # Akte
            await pg.goto(B+"/admin#kunde/"+kid); await pg.wait_for_selector(".kundenreiter",timeout=10000); await pg.click("#reiter-zusammenarbeit"); await pg.wait_for_selector("h2:text-is('Termine')",state="attached",timeout=10000)
            if not await pg.is_visible("button:text-is('+ Termin anlegen')"): await pg.click("summary:has(h2:text-is('Termine'))")   # am Handy sind Karten eingeklappt
            await pg.click("button:text-is('+ Termin anlegen')")
            await pg.wait_for_selector(".dlg input[aria-label='Titel']")
            chk(f"@{w}: Termin aus der Kundenakte mit Bezug und Mail-Vorgabe",await pg.is_visible("text=Kal Browser "+sfx) and await pg.input_value(".dlg input[aria-label='E-Mail des Teilnehmers']")==f"kb{sfx}@s.de")
            await pg.fill(".dlg input[aria-label='Titel']","Akte-Termin "+sfx); await pg.click(".dlg button:text-is('Speichern')"); await pg.wait_for_selector(".dlg input[aria-label='Titel']",state="detached",timeout=8000)
            await pg.wait_for_selector(f"button:has-text('Akte-Termin {sfx}')",timeout=8000); chk(f"@{w}: Termin steht in der Akte",True)
            chk(f"@{w}: keine JavaScript-Fehler",not fehler,fehler)
            await ctx.close()
        await br.close()
asyncio.run(main())
