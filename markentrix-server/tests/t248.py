"""Geführter Ablauf am Lead (Vertrieb): Schrittleiste Anrufen, Fragen, Termin, Abschluss; erreicht springt zu den Fragen, Schritt bleibt nach Neuladen, Beiwerk unter Details."""
import httpx, time, asyncio, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+4800)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"ab{sfx}@v.de"
pid=a.post("/api/admin/vertrieb/partner",json={"name":f"Ablauf Test {sfx}","email":adr,"status":"aktiv"}).json()["id"]
tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"AblaufPasswort2026x"})
v=httpx.Client(base_url=B,headers=H,timeout=90); assert v.post("/api/login",json={"email":adr,"password":"AblaufPasswort2026x"}).status_code==200
sql(f"update vertriebspartner set vereinbarung_am=current_date, spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
lid=v.post("/api/vertrieb/leads",json={"firma":f"Ablauf Betrieb {sfx}","telefon":f"+49 5141 {sfx[-6:]}","email":f"i{sfx}@ablauf-test.de","ansprechpartner":"Frau Muster"}).json().get("id")
lid2=v.post("/api/vertrieb/leads",json={"firma":f"Zweiter Betrieb {sfx}","telefon":f"+49 5141 {sfx[-5:]}9","email":f"z{sfx}@ablauf-test.de","ansprechpartner":"Herr Zweit"}).json().get("id")
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (1280,390):
            ctx=await br.new_context(viewport={"width":w,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","AblaufPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/vertrieb#lead/"+lid); await pg.reload(); await pg.wait_for_selector(".ablaufleiste",timeout=10000)
            await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=10000)
            chk(f"Vier Schritte in der Leiste ({w}px)",await pg.locator(".ablaufleiste button").count()==4)
            chk(f"Start bei Schritt 1 Anrufen ({w}px)",await pg.locator(".ablaufleiste button[aria-current=step]").count()==1 and "1" in await pg.locator(".ablaufleiste button[aria-current=step]").inner_text())
            chk(f"Ein Anrufknopf oben und Frage „Wie ging der Anruf?“ ({w}px)",await pg.locator(".leadkopf a.btn[href^='tel:']").count()==1 and await pg.locator(".kontaktkarte h2:has-text('Wie ging der Anruf?')").count()==1)
            chk(f"Zeitleiste und Mails stören vor dem Anruf nicht ({w}px)",await pg.locator("h2:has-text('Zeitleiste'):visible").count()==0 and await pg.locator("h2:has-text('Gesendete E-Mails'):visible").count()==0)
            chk(f"Kein seitliches Überlaufen Schritt 1 ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            await pg.screenshot(path=f"/var/tmp/pt/ablauf1_{w}.png",full_page=True)
            await pg.click(".kontaktkarte button[data-code=anruf_erreicht]"); await pg.click(".kontaktkarte button.btn:text-is('Speichern')")
            await pg.wait_for_selector("h2:has-text('Gesprächsbogen')",timeout=10000)
            await pg.wait_for_timeout(800); await pg.screenshot(path=f"/var/tmp/pt/ablauf2_{w}.png",full_page=True)
            chk(f"Erreicht springt zu den Fragen ({w}px)","2" in await pg.locator(".ablaufleiste button[aria-current=step]").inner_text())
            chk(f"Anruf ist am Lead festgehalten ({w}px)",v.get(f"/api/vertrieb/leads/{lid}").json()["lead"]["status"]=="kontaktiert")
            chk(f"Kein seitliches Überlaufen Schritt 2 ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            await pg.click(".ablaufnav button:has-text('Weiter: Termin')"); await pg.wait_for_selector("h2:has-text('Erstgespräch buchen')",timeout=8000); await pg.wait_for_timeout(1500)
            chk(f"Termin: freie Zeiten laden von allein, kein extra Klick ({w}px)",await pg.locator("button:has-text('Freie Zeiten zeigen'):visible").count()==0 and await pg.locator(".ablauffeld .card:has(h2:has-text('Erstgespräch buchen')) p, .ablauffeld .card:has(h2:has-text('Erstgespräch buchen')) button").count()>0)
            await pg.click(".ablaufnav button:has-text('Weiter: Abschluss')"); await pg.wait_for_selector("button:text-is('Nächster Lead')",timeout=10000)
            chk(f"Abschluss: Zusammenfassung und Nächster Lead ({w}px)",await pg.locator("text=Zusammenfassung Erstgespräch").count()>=1)
            await pg.reload(); await pg.wait_for_selector(".ablaufleiste",timeout=10000)
            chk(f"Schritt bleibt nach Neuladen ({w}px)","4" in await pg.locator(".ablaufleiste button[aria-current=step]").inner_text())
            await pg.goto(B+"/vertrieb#lead/"+lid2); await pg.reload(); await pg.wait_for_selector(".ablaufleiste",timeout=10000)
            chk(f"Anderer Lead beginnt wieder bei Schritt 1 ({w}px)","1" in await pg.locator(".ablaufleiste button[aria-current=step]").inner_text())
            await pg.click("summary:has-text('Details')"); await pg.wait_for_selector("h2:has-text('Zeitleiste')",timeout=8000)
            chk(f"Details: Zeitleiste und Verlauf ({w}px)",await pg.locator("h2:has-text('Verlauf'):visible").count()>=1)
            await pg.click("summary:has-text('Angebot')"); chk(f"Angebot-Reiter unverändert mit „Freie Zeiten zeigen“ ({w}px)",await pg.locator("button:has-text('Freie Zeiten zeigen')").count()==1)
            chk(f"Keine JavaScript-Fehler ({w}px)",not fe,fe)
            await ctx.close()
        await br.close()
asyncio.run(ui())
