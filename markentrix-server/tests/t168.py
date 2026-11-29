"""Formulare am Handy: Vollseite mit fest sichtbarem Speichern-Knopf, passende Tastatur je Feld; am Computer unverändert."""
import httpx, time, asyncio
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
PW=open("/var/tmp/pt/adminpw").read().strip()
async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,h in ((390,700),(1280,900)):
            ctx=await br.new_context(viewport={"width":w,"height":h},bypass_csp=True,has_touch=w<500,is_mobile=w<500); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e: fehler.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/admin#kalender?a=woche"); await pg.wait_for_selector("button:text-is('+ Termin')"); await pg.click("button:text-is('+ Termin')"); await pg.wait_for_selector(".dlg input[aria-label='Titel']")
            await pg.wait_for_timeout(500)
            info=await pg.evaluate("""()=>{const d=document.querySelector('.dlg'), r=d.getBoundingClientRect(), b=[...d.querySelectorAll('button')].find(x=>x.textContent.trim()==='Speichern'), br=b.getBoundingClientRect();
              const f=(l)=>{const e=d.querySelector(`[aria-label="${l}"]`);return e?{im:e.getAttribute('inputmode'),ek:e.getAttribute('enterkeyhint'),ac:e.getAttribute('autocomplete')}:null};
              return {voll:d.classList.contains('vollseite'),h:r.height,top:r.top,bis:br.bottom,innen:innerHeight,mail:f('E-Mail des Teilnehmers'),ort:f('Ort'),titel:f('Titel')}}""")
            if w==390:
                chk("@390: Termin-Dialog ist Vollseite",info["voll"] and abs(info["h"]-info["innen"])<=2 and info["top"]<=1,info)
                chk("@390: Speichern-Knopf ohne Scrollen sichtbar",info["bis"]<=info["innen"]+1,info)
                chk("@390: E-Mail-Feld mit E-Mail-Tastatur",(info["mail"] or {}).get("im")=="email",info)
                chk("@390: Enter-Taste „Weiter“ bei Titel, kein Autovervollständigen gesetzt",(info["titel"] or {}).get("ek")=="next" and (info["titel"] or {}).get("ac") is None,info)
                # Scrollen im Dialog: Speichern bleibt unten
                await pg.evaluate("document.querySelector('.dlg').scrollTop=0"); await pg.wait_for_timeout(100)
                chk("@390: Speichern bleibt sichtbar, auch ganz oben im Dialog",await pg.evaluate("(()=>{const b=[...document.querySelectorAll('.dlg button')].find(x=>x.textContent.trim()==='Speichern').getBoundingClientRect();return b.bottom<=innerHeight+1&&b.top>0})()"))
            else:
                chk("@1280: Termin-Dialog bleibt ein Fenster (keine Vollseite)",not info["voll"] or info["h"]<info["innen"],info)
            await pg.keyboard.press("Escape")
            chk(f"@{w}: keine JavaScript-Fehler",not fehler,fehler); await ctx.close()
        await br.close()
asyncio.run(main())
