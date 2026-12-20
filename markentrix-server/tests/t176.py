"""Handy (390 px): Zeitleiste kompakt (8 Einträge, „Weitere anzeigen“), Hinweisfenster über der Tab-Leiste, Tippen geht durch den Text, Knopf treffbar."""
import httpx, asyncio, time
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
async def kgoto(pg,B,kid,k):
    """Öffnet die Kundenseite im Admin im gewünschten Reiter (uebersicht, einrichtung, abrechnung, verlauf)."""
    await pg.goto(B+f"/admin#kunde/{kid}"); await pg.evaluate("([a,b])=>sessionStorage.setItem('mk-kundenreiter',JSON.stringify({kid:a,k:b}))",[str(kid),k]); await pg.reload(); await pg.wait_for_timeout(600)
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":PW})
sfx=str(int(time.time()))
kid=a.post("/api/admin/kunden",json={"firma":f"Zeit {sfx} GmbH","ansprechpartner":"Frau Zeit","email":f"zeit{sfx}@k.de"}).json()["id"]
for i in range(14): a.post("/api/admin/aufgaben",json={"kunden_id":kid,"titel":f"Aufgabe Nummer {i} mit einem etwas längeren Titel für das Handy"})
n=len(a.get(f"/api/admin/kunden/{kid}/zeitleiste").json()["eintraege"])
chk("Testdaten: mehr als 8 Einträge",n>8,n)
tit=[e["titel"] for e in a.get(f"/api/admin/kunden/{kid}/zeitleiste").json()["eintraege"]]
chk("Aktionen haben lesbare deutsche Titel",any(t=="Aufgabe erstellt" for t in tit) and not any("_" in t or t=="Aufgabe erstellt " for t in tit),tit[:4])
import sys; sys.path.insert(0,"/home/claude/markentrix-server/portal")
from app.routes_zeitleiste import _lesbar, AUDIT_TEXT
chk("Rückfall wandelt Codes lesbar um",_lesbar("kunde_inhalte_geloescht")=="Kunde inhalte gelöscht" and AUDIT_TEXT["agb_bestaetigt"]=="AGB bestätigt",_lesbar("kunde_inhalte_geloescht"))
async def ui():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":780},is_mobile=True,has_touch=True,bypass_csp=True); pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
        await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        await kgoto(pg,B,kid,"verlauf"); await pg.wait_for_selector(".zl li",timeout=10000)
        z=await pg.locator(".zl li").count(); chk("Zeitleiste zeigt zuerst nur 5 Einträge",z==5,z)
        await pg.locator(".zlmehr button").click(); z2=await pg.locator(".zl li").count(); chk("„Weitere anzeigen“ lädt mehr nach",z2>5,z2)
        o=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth"); chk("Zeitleiste: kein seitliches Überlaufen",o<=0,o)
        h=await pg.evaluate("[...document.querySelectorAll('.zl li')].slice(0,5).reduce((s,l)=>s+l.getBoundingClientRect().height,0)"); chk("Fünf Einträge brauchen weniger als zwei Bildschirmhöhen",h<780*1.6,h)
        await pg.evaluate("document.querySelector('.zldetail')&&document.querySelector('.zldetail').click()")
        await pg.evaluate("import('/static/js/common.js').then(m=>m.toast('„Wiederherstellungstest fehlgeschlagen: Tabelle einstellungen fehlt in 2026-11-29_0315“ für 7 Tage ausgeblendet.','ok',{text:'Rückgängig',fn:()=>{window.__rueck=1}}))"); await pg.wait_for_selector(".toast")
        r=await pg.evaluate("(()=>{const t=document.querySelector('.toast').getBoundingClientRect(),n=document.querySelector('.tabbar').getBoundingClientRect(),b=document.querySelector('.toastaktion').getBoundingClientRect();return {tb:t.bottom,nt:n.top,w:t.width,bw:b.width,bh:b.height,tt:t.top}})()")
        chk("Hinweisfenster liegt über der Tab-Leiste",r["tb"]<=r["nt"]+1,r)
        chk("Hinweisfenster: Knopf mindestens 44 px hoch und nichts ragt heraus",r["bh"]>=44 and r["w"]<=390,r)
        chk("Hinweisfenster ist nicht höher als ein Fünftel des Bildschirms",r["tb"]-r["tt"]<=780*0.2,r)
        # Tippen auf den Text lässt den Inhalt dahinter bedienen
        durch=await pg.evaluate("(()=>{const t=document.querySelector('.toasttext').getBoundingClientRect();return document.elementFromPoint(t.left+10,t.top+10).closest('.toast')===null})()"); chk("Antippen des Textes trifft den Inhalt dahinter",durch)
        await pg.locator(".toastaktion").click(); chk("Rückgängig-Knopf funktioniert",await pg.evaluate("window.__rueck===1") and await pg.locator(".toast").count()==0)
        AXE=open("/var/tmp/axe/node_modules/axe-core/axe.min.js").read(); await pg.add_script_tag(content=AXE)
        await pg.evaluate("Promise.all(document.getAnimations().filter(a=>a.effect.getComputedTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>0)))"); await pg.wait_for_timeout(500)
        v=await pg.evaluate("axe.run(document,{runOnly:['wcag2aa','wcag21aa']}).then(r=>r.violations.map(v=>v.id+' '+v.nodes[0].target.join(' ')))"); chk("Barrierefreiheit",not v,v[:3])
        chk("Keine JavaScript-Fehler",not errs,errs); await br.close()
asyncio.run(ui())
