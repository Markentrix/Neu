"""Oberfläche: Anzahlung/Teilrechnung aus dem Angebot, Zahlungen zur Rechnung, Laufzeit und Preisänderung am Wartungsplan (Handy 390 px und Desktop 1280 px)."""
import httpx, time, asyncio, subprocess
from datetime import date
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:700])
async def kgoto(pg,B,kid,k):
    """Öffnet die Kundenseite im Admin im gewünschten Reiter."""
    await pg.goto(B+f"/admin#kunde/{kid}"); await pg.evaluate("([a,b])=>sessionStorage.setItem('mk-kundenreiter',JSON.stringify({kid:a,k:b}))",[str(kid),k]); await pg.reload(); await pg.wait_for_timeout(600)
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+9400)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","steuernummer":"12/345/67890","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","kleinunternehmer":False,"mwst_satz":19})
def neu(tag):
    k=a.post("/api/admin/kunden",json={"firma":f"TeilUI{tag} {sfx}","ansprechpartner":"Tina Teil","email":f"tu{tag}{sfx}@k.de","telefon":"0511 1","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json(); kid=k["id"]
    sql(f"update kunden set status='aktiv' where id='{kid}'")
    ang=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"angebot","betreff":"Webprojekt","positionen":[{"text":"Website","menge":1,"einheit":"","preis_cent":100000}]}).json()["id"]
    a.post(f"/api/admin/belege/{ang}/ausstellen",json={}); a.post(f"/api/admin/belege/{ang}/angebot-status",json={"status":"angenommen"})
    return kid,ang
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            kid,ang=neu(str(w))
            an=a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"anzahlung","prozent":50}).json()["id"]; a.post(f"/api/admin/belege/{an}/ausstellen",json={})
            pl=a.post(f"/api/admin/kunden/{kid}/abrechnungsplaene",json={"titel":"Wartung","intervall_monate":1,"aus_buchungen":False,"positionen":[{"text":"Wartung","menge":1,"einheit":"","preis_cent":5000}],"naechste_am":date.today().isoformat()}).json()["id"]
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(8000)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            # Angebot -> Teilrechnung
            await pg.goto(B+f"/admin#beleg/{ang}"); await pg.reload(); await pg.wait_for_timeout(1500)
            await pg.click("button:has-text('Anzahlung / Teilrechnung')"); await pg.wait_for_timeout(800)
            t=await pg.locator("body").inner_text()
            chk(f"[{w}] Dialog zeigt Stand und die Anzahlung",("noch offen" in t) and ("Anzahlungsrechnung" in t),t[-500:])
            await pg.fill("input[aria-label='Prozent vom Angebot']","20"); await pg.click("button:has-text('Entwurf anlegen')"); await pg.wait_for_timeout(1500)
            chk(f"[{w}] Entwurf geöffnet","#beleg/" in await pg.evaluate("location.hash") and ang not in await pg.evaluate("location.hash"))
            chk(f"[{w}] Titel nennt die Art",await pg.locator("h1,h2").first.inner_text()!="" and "Anzahlungsrechnung" in await pg.locator("body").inner_text())
            chk(f"[{w}] 20 % = 200 EUR netto im Beleg",sql(f"select netto_cent from belege where angebot_id='{ang}' and status='entwurf'")=="20000")
            # Rechnung: Zahlungen
            await pg.goto(B+f"/admin#beleg/{an}"); await pg.reload(); await pg.wait_for_timeout(1500)
            await pg.click("button:has-text('Zahlungen')"); await pg.wait_for_timeout(800)
            chk(f"[{w}] Zahlungs-Dialog: offen",("offen" in await pg.locator("body").inner_text()))
            await pg.fill("input[aria-label='Betrag in Euro']","100,00"); await pg.click("button:has-text('Eintragen')"); await pg.wait_for_timeout(1000)
            t=await pg.locator("body").inner_text(); chk(f"[{w}] Teilzahlung erscheint in der Liste",("100,00" in t) and ("Entfernen" in t),t[-400:])
            chk(f"[{w}] Rechnung bleibt offen",sql(f"select status from belege where id='{an}'") in ("gestellt","versendet"))
            await pg.goto(B+f"/admin#beleg/{an}"); await pg.reload(); await pg.wait_for_timeout(1500)
            chk(f"[{w}] Hinweis Teilzahlung erhalten",await pg.locator("text=Teilzahlung erhalten").count()>=1)
            # Plan: Laufzeit und Preisänderung
            await kgoto(pg,B,kid,"abrechnung"); await pg.wait_for_timeout(1500)
            det=pg.locator("details:has(h2:has-text('Wartungsvertrag'))").first
            if await det.count() and not await det.evaluate("d=>d.open"): await det.locator("summary").first.click(); await pg.wait_for_timeout(500)
            await pg.locator("button:has-text('Laufzeit')").first.scroll_into_view_if_needed(); await pg.click("button:has-text('Laufzeit')"); await pg.wait_for_timeout(600)
            await pg.fill("input[aria-label='Laufzeit in Monaten']","12"); await pg.click(".dlgoverlay button:has-text('Speichern')"); await pg.wait_for_timeout(1200)
            chk(f"[{w}] Laufzeit gespeichert",sql(f"select laufzeit_monate from abrechnungsplaene where id='{pl}'")=="12")
            await pg.wait_for_timeout(500); t=await pg.locator("body").inner_text(); chk(f"[{w}] Tabelle zeigt Vertrag",("12 Monate" in t),t[-300:])
            await pg.click("button:has-text('Preisänderung')"); await pg.wait_for_timeout(600)
            await pg.fill("input[aria-label='Gilt ab']",date.fromordinal(date.today().toordinal()+60).isoformat()); await pg.fill("input[aria-label='Änderung in Prozent']","3")
            await pg.click("button:has-text('Vormerken')"); await pg.wait_for_timeout(1200)
            chk(f"[{w}] Preisänderung vorgemerkt, nicht freigegeben",sql(f"select preis_prozent||'|'||coalesce(preis_freigegeben_am::text,'-') from abrechnungsplaene where id='{pl}'")=="3.00|-")
            t=await pg.locator("body").inner_text(); chk(f"[{w}] Tabelle: wartet auf Freigabe","wartet auf Freigabe" in t)
            ueber=await pg.evaluate("document.documentElement.scrollWidth-window.innerWidth")
            chk(f"[{w}] Kein seitliches Überlaufen",ueber<=1,ueber)
            chk(f"[{w}] Keine JavaScript-Fehler",not fehler,fehler)
            await ctx.close()
        await br.close()
asyncio.run(ui())
