"""Übersicht: einfaches Menü (Admin, Kunde) und Schritt-für-Schritt-Assistent „Neuer Kunde“ (Handy 390 px und Desktop 1280 px)."""
import httpx, time, asyncio, re, email, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:700])
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+5500)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(8000)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/admin#uebersicht"); await pg.reload(); await pg.wait_for_timeout(1500)
            if w==1280:
                n1=await pg.locator(".side a.nav").count()
                chk("[1280] Einfaches Menü: Umschalter vorhanden",await pg.locator("a.menueschalter").count()==1)
                chk("[1280] Einfaches Menü: wenige Punkte",n1<=16,n1)
                await pg.click("a.menueschalter"); await pg.wait_for_timeout(800)
                n2=await pg.locator(".side a.nav").count()
                chk("[1280] Alle Bereiche anzeigen: mehr Punkte",n2>n1+8,(n1,n2))
                chk("[1280] Aktuelle Seite markiert",await pg.locator(".side a.nav.on").count()>=1)
                await pg.click("a.menueschalter"); await pg.wait_for_timeout(800)
                chk("[1280] Wieder einfach",await pg.locator(".side a.nav").count()==n1)
            # Assistent Neuer Kunde
            await pg.goto(B+"/admin#neu"); await pg.wait_for_timeout(1500)
            chk(f"[{w}] Assistent: Schritt 1 von 4",await pg.locator(".assistentkopf").inner_text()=="Schritt 1 von 4")
            await pg.click("form button:has-text('Weiter')"); await pg.wait_for_timeout(300)
            chk(f"[{w}] Pflichtfeld Firma hält an",await pg.locator(".assistentkopf").inner_text()=="Schritt 1 von 4")
            await pg.fill("input[name=firma]",f"Assistent GmbH {sfx}"); await pg.click("form button:has-text('Weiter')"); await pg.wait_for_timeout(300)
            chk(f"[{w}] Schritt 2",await pg.locator(".assistentkopf").inner_text()=="Schritt 2 von 4")
            await pg.fill("input[name=email]",f"as{w}{sfx}@k.de"); await pg.fill("input[name=ansprechpartner]","Anna Test")
            await pg.press("input[name=ansprechpartner]","Enter"); await pg.wait_for_timeout(300)
            chk(f"[{w}] Enter geht weiter statt abzusenden",await pg.locator(".assistentkopf").inner_text()=="Schritt 3 von 4")
            await pg.click("form button:has-text('Zurück')"); await pg.wait_for_timeout(200)
            chk(f"[{w}] Zurück behält Werte",await pg.input_value("input[name=ansprechpartner]")=="Anna Test")
            await pg.click("form button:has-text('Weiter')"); await pg.click("form button:has-text('Weiter')"); await pg.wait_for_timeout(300)
            chk(f"[{w}] Schritt 4 Zusammenfassung",await pg.locator(".assistentkopf").inner_text()=="Schritt 4 von 4" and f"Assistent GmbH {sfx}" in await pg.locator(".assistentende").inner_text())
            chk(f"[{w}] kein Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>window.innerWidth+2"))
            await pg.click("form button:has-text('Kunde anlegen')"); await pg.wait_for_timeout(2500)
            chk(f"[{w}] Kunde angelegt",await pg.locator("text=angelegt").count()>=1)
            chk(f"[{w}] keine JavaScript-Fehler",not fehler,fehler)
            await ctx.close()
try: asyncio.run(ui())
except Exception as ex: chk("UI-Ablauf",False,str(ex).replace("\n"," | ")[:480])
chk("Kunde in Datenbank",any(k["firma"]==f"Assistent GmbH {sfx}" for k in a.get("/api/admin/kunden").json()))
