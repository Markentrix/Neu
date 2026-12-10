"""Admin: Sammelseite „Datenschutz & Recht“ (Reiter statt fünf Menüpunkte), alte Adressen funktionieren weiter."""
import asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
PW=open("/var/tmp/pt/adminpw").read().strip()
async def main():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (1280,390):
            ctx=await br.new_context(viewport={"width":w,"height":900},bypass_csp=True); pg=await ctx.new_page(); fe=[]
            pg.on("pageerror",lambda e: fe.append(str(e))); pg.on("response",lambda r: fe.append(f"HTTP {r.status} {r.url}") if r.status>=500 else None)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/admin#datenschutz"); await pg.reload(); await pg.wait_for_selector("nav.tabs a.tab",timeout=10000)
            tabs=await pg.locator("nav.tabs a.tab").all_inner_texts()
            chk(f"Fünf Reiter ({w}px)",tabs==["Prüfungen","Anfragen","Datenpannen","Aufbewahrung","Verzeichnis"],tabs)
            chk(f"Erster Reiter aktiv und Überschrift vorhanden ({w}px)",await pg.locator("nav.tabs a.tab.on").inner_text()=="Prüfungen" and await pg.locator("h1").count()>=1)
            await pg.click("nav.tabs a.tab:has-text('Datenpannen')"); await pg.wait_for_selector("h1:has-text('Datenpannen')",timeout=10000)
            chk(f"Reiter Datenpannen: Adresse und Aktiv-Markierung ({w}px)","#datenschutz/datenpannen" in pg.url and await pg.locator("nav.tabs a.tab.on").inner_text()=="Datenpannen",pg.url)
            for alt,erw in (("dsgvo","Anfragen"),("verzeichnis","Verzeichnis")):
                await pg.goto(B+f"/admin#{alt}"); await pg.reload(); await pg.wait_for_selector("h1",timeout=10000)
                chk(f"Alte Adresse #{alt} geht weiter ({w}px)",await pg.locator("h1").count()>=1 and not await pg.locator("text=Seite nicht gefunden").count())
            if w==1280:
                await pg.goto(B+"/admin#dsgvo"); await pg.reload(); await pg.wait_for_selector("h1",timeout=10000)
                an=await pg.locator(".side a.nav.on").all_inner_texts(); chk("Menü markiert bei alter Adresse „Datenschutz & Recht“",any("Datenschutz & Recht" in x for x in an),an)
                alle=await pg.locator(".side a.nav").evaluate_all("e=>e.map(x=>x.textContent)")
                chk("Menü hat nur noch einen Eintrag für Datenschutz (keine Einzelpunkte Datenpannen/Verzeichnis/Aufbewahrung)",any("Datenschutz & Recht" in x for x in alle) and not any(("Datenpannen" in x or "Verarbeitungsverzeichnis" in x or "Aufbewahrung" in x) for x in alle),alle)
            chk(f"Kein seitliches Überlaufen ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            chk(f"Keine JavaScript- oder Serverfehler ({w}px)",not fe,fe)
            await ctx.close()
        await br.close()
asyncio.run(main())
