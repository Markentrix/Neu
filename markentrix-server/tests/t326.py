"""Mobil/Desktop-Nachweis (Browser-Emulation in Chromium, KEINE echten Geräte): Rolle Volladmin, Kundenakte Reiter Übersicht + Leistungen, 320/360/390/430/768/1024/1440 px:
seitliches Überlaufen, Touchflächen >= 44x44 (bis 768 px) in den Agentursystem-Karten, 200 % Text, Tastaturbedienung (Enter öffnet Dialog, Fokus im Dialog, Escape schließt)."""
import httpx, time, subprocess, asyncio, os, sys
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+326)
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":PW})
kid=a.post("/api/admin/kunden",json={"firma":f"B326 {sfx}","email":f"b326{sfx}@kunde-extern.de"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"}); bw=sql(f"select id from buchungen where kunden_id='{kid}'")
a.post(f"{P}/buchungen/{bw}/umfang/uebernehmen"); a.put(f"{P}/buchungen/{bw}/umfang",json={"umfang":"Onepager mit einem langen Beschreibungstext, der auf kleinen Bildschirmen umbrechen muss","grenzen":"x","zuarbeit":"y","zusagen":"z"}); a.post(f"{P}/buchungen/{bw}/umfang/bestaetigen")
a.post(f"{P}/buchungen/{bw}/aenderungen",json={"art":"zusatz","beschreibung":"Zusätzliche Unterseite mit sehr langem Titel für den Umbruchtest in der Liste","neue_werte":{"umfang":"plus"}})
a.post(P+"/zugaenge",json={"art":"domain","bezeichnung":"eine-sehr-lange-domain-fuer-den-umbruchtest.beispiel.de","eigentuemer":"markentrix","bei_vertragsende":"uebergeben"})
a.post(P+"/umsetzung/anlegen")
TITEL=["Auftragsakte","Leistungsumfang und Änderungen","Qualitätsprüfung","Zugänge und Eigentum","Umsetzungsübergabe","Vertragsende"]
JS_OEFFNEN="document.querySelectorAll('details').forEach(d=>d.open=true)"
JS_KLEIN="""(titel)=>{const out=[];const karten=[...document.querySelectorAll('details,div.card')].filter(e=>{const h=e.querySelector(':scope > summary, :scope > h2');return h&&titel.some(t=>h.textContent.includes(t))});
 const seen=new Set();for(const k of karten)for(const b of k.querySelectorAll('button,a.btn,input:not([type=hidden]),select,textarea')){if(seen.has(b))continue;seen.add(b);const r=b.getBoundingClientRect();if(r.width&&r.height&&(r.height<44||r.width<44))out.push((b.textContent||b.getAttribute('aria-label')||b.tagName).trim().slice(0,25)+':'+Math.round(r.width)+'x'+Math.round(r.height))}return out}"""
async def ui():
    async with async_playwright() as p:
        br=await p.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":800}); pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
        await pg.goto(B+"/admin"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_timeout(2000)
        for w in (320,360,390,430,768,1024,1440):
            await pg.set_viewport_size({"width":w,"height":900}); await pg.goto(B+"/admin#kunde/"+kid); await pg.reload(); await pg.wait_for_selector(".kundenreiter",timeout=15000); await pg.wait_for_timeout(1200)
            ueber=[]; klein=[]
            for reiter in ("uebersicht","leistungen"):
                await pg.locator(f"#reiter-{reiter}").click(); await pg.wait_for_timeout(500); await pg.evaluate(JS_OEFFNEN); await pg.wait_for_timeout(300)
                ov=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth"); ueber.append((reiter,ov)) if ov>0 else None
                klein+=await pg.evaluate(JS_KLEIN,TITEL)
            chk(f"Volladmin Kundenakte @{w}px: kein seitliches Überlaufen",not ueber,ueber)
            if w<=768: chk(f"Volladmin Kundenakte @{w}px: Bedienelemente der Agentursystem-Karten mindestens 44x44",not klein,klein[:8])
            else: print(f"INFO @{w}px (Zeiger): {len(klein)} Bedienelemente unter 44 px in den Agentursystem-Karten, nicht geprüft")
            await pg.screenshot(path=f"/var/tmp/pt/shots/B326_{w}.png",full_page=True)
        # 200 % Text
        for w in (390,1024):
            await pg.set_viewport_size({"width":w,"height":900}); await pg.goto(B+"/admin#kunde/"+kid); await pg.reload(); await pg.wait_for_selector(".kundenreiter",timeout=15000); await pg.wait_for_timeout(1000)
            await pg.evaluate("document.documentElement.style.fontSize='200%'"); await pg.locator("#reiter-leistungen").click(); await pg.wait_for_timeout(500); await pg.evaluate(JS_OEFFNEN)
            ov=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth"); chk(f"Volladmin @{w}px mit 200 % Text: kein seitliches Überlaufen der Seite",ov<=0,ov)
            await pg.evaluate("document.documentElement.style.fontSize=''")
        # Tastatur
        await pg.set_viewport_size({"width":390,"height":800}); await pg.goto(B+"/admin#kunde/"+kid); await pg.reload(); await pg.wait_for_selector(".kundenreiter",timeout=15000); await pg.wait_for_timeout(1000)
        await pg.locator("#reiter-leistungen").focus(); await pg.keyboard.press("Enter"); await pg.wait_for_timeout(500); await pg.evaluate(JS_OEFFNEN)
        knopf=pg.locator("li button:text-is('Umfang')").first; await knopf.scroll_into_view_if_needed(); await knopf.focus(); await pg.keyboard.press("Enter")
        try: await pg.wait_for_selector(".dlg",timeout=5000); oben=True
        except Exception: oben=False
        chk("Tastatur: Enter auf 'Umfang' öffnet den Dialog",oben)
        if oben:
            await pg.wait_for_timeout(300); inn=await pg.evaluate("!!document.activeElement && !!document.activeElement.closest('.dlg')"); chk("Tastatur: Fokus liegt nach dem Öffnen im Dialog",inn,await pg.evaluate("document.activeElement?.tagName+'.'+document.activeElement?.className"))
            await pg.keyboard.press("Escape"); await pg.wait_for_timeout(400); chk("Tastatur: Escape schließt den Dialog",await pg.locator(".dlg").count()==0)
        chk("Keine JavaScript-Fehler",not errs,errs); await br.close()
asyncio.run(ui())
