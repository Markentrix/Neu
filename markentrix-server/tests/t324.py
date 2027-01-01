"""B04 (Browser): Änderungen in der Auftragsakte: erfassen -> Dialog schließen -> Entwurf bleibt in der Liste (keine Doppelanlage) -> zur Kundenbestätigung -> Kunde bestätigt -> anwenden. Mobil 390 und Desktop 1280; Emulation, kein echtes Gerät."""
import httpx, time, subprocess, asyncio, json
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+324)
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":PW})
def kunde(n):
    kid=a.post("/api/admin/kunden",json={"firma":f"B324 {n} {sfx}","email":f"b324{n}{sfx}@kunde-extern.de"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
    a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"}); bw=sql(f"select id from buchungen where kunden_id='{kid}'")
    a.post(f"{P}/buchungen/{bw}/umfang/uebernehmen"); a.put(f"{P}/buchungen/{bw}/umfang",json={"umfang":"Onepager","grenzen":"Kein Shop","zuarbeit":"Logo","zusagen":"4 Wochen"}); a.post(f"{P}/buchungen/{bw}/umfang/bestaetigen")
    return kid
CARD=":is(details:has(> summary:has-text('Leistungsumfang und Änderungen')), div.card:has(> h2:has-text('Leistungsumfang und Änderungen')))"
async def oeffnen(pg):
    await pg.wait_for_selector(".kundenreiter",timeout=15000); await pg.wait_for_timeout(1500)
    if await pg.locator("#reiter-leistungen").get_attribute("aria-selected")!="true": await pg.locator("#reiter-leistungen").click()
    d=pg.locator(CARD).first
    try: await d.wait_for(timeout=12000)
    except Exception: print("DEBUG",await pg.evaluate("()=>[...document.querySelectorAll('summary')].map(x=>x.textContent.slice(0,40)+'|'+x.offsetWidth).join(' ; ')"),await pg.evaluate("document.querySelector('.kundenreiter')?.outerHTML.slice(0,600)")); raise
    if await d.evaluate("e=>e.tagName==='DETAILS' && !e.open"): await d.locator("> summary").click()
async def ui():
    async with async_playwright() as p:
        br=await p.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":844}); pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
        await pg.goto(B+"/admin"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_timeout(2000)
        for w,h_ in ((390,844),(1280,900)):
            kid=kunde(str(w)); await pg.set_viewport_size({"width":w,"height":h_})
            await pg.goto(B+"/admin"); await pg.goto(B+f"/admin#kunde/{kid}"); await pg.reload(); 
            await oeffnen(pg)
            try: await pg.wait_for_selector(CARD+" li button:text-is('Änderung')",timeout=20000)
            except Exception: print("DEBUG",await pg.evaluate("()=>{const h=[...document.querySelectorAll('h2')].filter(x=>x.textContent.includes('Leistungsumfang'));return h.map(x=>x.parentElement.className+'|'+x.parentElement.tagName+'|'+x.parentElement.innerText.slice(0,900))}"),errs); raise
            await pg.wait_for_timeout(800)
            chk(f"@{w}: Liste zeigt 'Noch keine Änderungen'",await pg.locator("text=Noch keine Änderungen").count()==1)
            try: await pg.locator(CARD+" li button:text-is('Änderung')").first.click(timeout=6000)
            except Exception: print("DEBUG",await pg.evaluate("()=>[...document.querySelectorAll('div.card')].filter(c=>c.querySelector('h2')&&c.querySelector('h2').textContent.includes('Leistungsumfang')).map(c=>c.outerHTML.slice(0,1800)+' VIS='+c.offsetWidth+'x'+c.offsetHeight)")); raise
            await pg.wait_for_selector(".dlgoverlay textarea",timeout=8000)
            await pg.locator(".dlgoverlay textarea").first.fill("Zusätzliche Unterseite Team"); await pg.locator(".dlgoverlay textarea").nth(1).fill("Onepager plus Teamseite")
            bt=pg.locator(".dlgoverlay button:text-is('Erfassen und Auswirkung zeigen')"); await bt.click(); await pg.wait_for_timeout(900)
            await bt.click(); await pg.wait_for_timeout(600)    # zweiter Klick darf nichts doppelt anlegen
            chk(f"@{w}: genau eine Änderung angelegt (keine Doppelanlage)",sql(f"select count(*) from buchung_aenderungen where kunden_id='{kid}'")=="1")
            await pg.evaluate("document.querySelector('.dlgoverlay')?.remove()")     # Dialog ohne Speichern schließen
            t=await pg.locator("main").inner_text()
            chk(f"@{w}: Entwurf steht nach Schließen des Dialogs in der Liste mit Status und nächster Aktion","Zusatz: Zusätzliche Unterseite Team" in t and "Entwurf" in t and "Nächste Aktion" in t,t[-400:])
            chk(f"@{w}: Aktion 'Zur Kundenbestätigung senden' in der Liste",await pg.locator(CARD+" li button:text-is('Zur Kundenbestätigung senden')").count()==1)
            await pg.locator(CARD+" li button:text-is('Zur Kundenbestätigung senden')").click(); await pg.wait_for_timeout(1200)
            chk(f"@{w}: Status 'zur_bestaetigung' in Datenbank",sql(f"select status from buchung_aenderungen where kunden_id='{kid}'")=="zur_bestaetigung")
            t=await pg.locator("main").inner_text(); chk(f"@{w}: Liste zeigt 'Beim Kunden', noch kein Anwenden","Beim Kunden" in t and await pg.locator(CARD+" li button:text-is('Anwenden')").count()==0,t[-300:])
            fid=sql(f"select freigabe_id from buchung_aenderungen where kunden_id='{kid}'"); sql(f"update kundenfreigaben set status='freigegeben', entschieden_am=now(), entschieden_name='Tina Test' where id='{fid}'")
            await pg.reload(); await oeffnen(pg); await pg.wait_for_selector(CARD+" li button:text-is('Anwenden')",timeout=20000); await pg.wait_for_timeout(500)
            chk(f"@{w}: Nach Kundenentscheidung und Seitenwechsel: Anwenden angeboten",await pg.locator(CARD+" li button:text-is('Anwenden')").count()==1)
            ueber=await pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"); chk(f"@{w}: keine horizontale Überbreite",not ueber)
            klein=await pg.locator(CARD).first.evaluate("e=>[...e.querySelectorAll('li button')].filter(b=>{const r=b.getBoundingClientRect();return r.width&&(r.height<44||r.width<44)}).map(b=>b.textContent+':'+Math.round(b.getBoundingClientRect().width)+'x'+Math.round(b.getBoundingClientRect().height))"); chk(f"@{w}: Schaltflächen in Leistungsumfang/Änderungen mindestens 44x44 px",(w>768 or klein==[]),klein if w<=768 else "Desktop (Zeiger): Flächen unter 44 px nur gemeldet, nicht geprüft: "+str(klein))
            await pg.locator(CARD+" li button:text-is('Anwenden')").click(); await pg.wait_for_timeout(1200)
            chk(f"@{w}: angewendet",sql(f"select status from buchung_aenderungen where kunden_id='{kid}'")=="angewendet" and sql(f"select version from buchung_umfang where kunden_id='{kid}'")=="2")
            t=await pg.locator("main").inner_text(); chk(f"@{w}: Liste zeigt Fortschritt der Folgeschritte oder 'Abgeschlossen'","Angewendet" in t,t[-300:])
            # Entwurf verwerfen
            kid2=kunde(str(w)+"v")
            r=a.post(f"/api/admin/kunden/{kid2}/buchungen/{sql(f'select id from buchungen where kunden_id=\'{kid2}\'')}/aenderungen",json={"art":"zusatz","beschreibung":"Wird verworfen","neue_werte":{"zusagen":"x"}})
            await pg.goto(B+f"/admin#kunde/{kid2}"); await pg.reload(); await oeffnen(pg); await pg.wait_for_selector(CARD+" li button:text-is('Verwerfen')",timeout=15000)
            await pg.locator(CARD+" li button:text-is('Verwerfen')").click(); await pg.wait_for_timeout(1000)
            chk(f"@{w}: Verwerfen aus der Liste",sql(f"select status from buchung_aenderungen where kunden_id='{kid2}'")=="verworfen")
        chk("Kein JavaScript-Fehler",not errs,errs); await br.close()
asyncio.run(ui())
