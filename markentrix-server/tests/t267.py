import httpx, time, subprocess, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
"""App-Optik am Handy: Kopfzeile mit Titel und Zurück, Symbole statt Zeichen, Startkarte nur auf der Startseite, Lead-Kopf, Offline-Seite."""
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+11000)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"appo{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":"AppO Test","email":adr,"status":"aktiv"}).json()["id"]
sql(f"update vertriebspartner set unterrolle='setter', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"})
lid=a.post("/api/admin/leads",json={"firma":f"AppO Lead {sfx}","telefon":f"0519{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":pid}).json()["id"]
sql(f"update leads set email='dl{sfx}@kunde.de', wiedervorlage_am=current_date where id='{lid}'")

def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":844},bypass_csp=True,has_touch=True,is_mobile=True); pg=await ctx.new_page(); fe=[]
        pg.on("pageerror",lambda e: fe.append(str(e)))
        await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        await pg.goto(B+"/vertrieb#leads"); await pg.reload(); await pg.wait_for_timeout(2000)
        side=await pg.evaluate("(()=>{const s=document.querySelector('.shell.mobilleiste>.side');if(!s)return null;const r=s.getBoundingClientRect();return {h:Math.round(r.height),pos:getComputedStyle(s).position,titel:(s.querySelector('.kopftitel')||{}).textContent,zur:!!s.querySelector('.kopfzurueck'),hilfe:!!s.querySelector('.kopfhilfe')}})()")
        chk("Kopfzeile: schmal (unter 70 px) und angeheftet",side and side["h"]<70 and side["pos"]=="sticky",side)
        chk("Kopfzeile zeigt den Seitentitel, Hilfe-Knopf, kein Zurück auf einer Hauptseite",side and side["titel"]=="Meine Leads" and side["hilfe"] and not side["zur"],side)
        chk("Namenszeile und Hilfesuche sind weg",await pg.evaluate("[...document.querySelectorAll('.main>.top.gerueststop,.main>.hilfesuche')].every(e=>getComputedStyle(e).display==='none'||e.getBoundingClientRect().width<=2)"))
        chk("Startkarte „Dein Start“ steht nicht auf der Leads-Seite",await pg.evaluate("[...document.querySelectorAll('.startkarte')].every(e=>getComputedStyle(e).display==='none')"))
        chk("Seitenüberschrift „Meine Leads“ wird nicht doppelt gezeigt",await pg.evaluate("[...document.querySelectorAll('.main h2')].filter(h=>h.textContent.trim()==='Meine Leads'&&getComputedStyle(h).display!=='none'&&h.getBoundingClientRect().width>2).length===0"))
        tab=await pg.evaluate("[...document.querySelectorAll('.tabbar .ic')].map(e=>({svg:!!e.querySelector('svg'),txt:e.textContent.trim().length}))")
        chk("Tab-Leiste: Linien-Symbole (SVG) statt Textzeichen",len(tab)>=4 and all(t["svg"] and t["txt"]<3 for t in tab),tab)
        svgs=await pg.evaluate("new Set([...document.querySelectorAll('.tabbar svg')].map(s=>s.innerHTML)).size"); chk("Jedes Tab-Symbol ist anders",svgs==await pg.evaluate("document.querySelectorAll('.tabbar svg').length"),svgs)
        await pg.evaluate("location.hash='#heute'"); await pg.wait_for_timeout(1800)
        chk("Auf Heute steht die Startkarte",await pg.evaluate("[...document.querySelectorAll('.startkarte')].some(e=>getComputedStyle(e).display!=='none')"))
        await pg.evaluate(f"location.hash='#lead/{lid}'"); await pg.wait_for_timeout(1800)
        lk=await pg.evaluate("(()=>{const k=document.querySelector('.leadkopf');if(!k)return null;const t=k.querySelector('a[href^=\"tel:\"]').getBoundingClientRect();const w=k.getBoundingClientRect();return {tel:Math.round(t.width),breite:Math.round(w.width),hoch:Math.round(t.height),liste:[...k.querySelectorAll('a')].some(a=>a.textContent.includes('Liste')&&getComputedStyle(a).display!=='none'),zur:!!document.querySelector('.kopfzurueck')}})()")
        chk("Lead: Anruf-Knopf über die ganze Breite und mindestens 48 px hoch",lk and lk["tel"]>=lk["breite"]-4 and lk["hoch"]>=48,lk)
        chk("Lead: „← Liste“ ist am Handy weg, dafür Zurück-Pfeil oben",lk and not lk["liste"] and lk["zur"],lk)
        await pg.click(".kopfzurueck"); await pg.wait_for_timeout(1200)
        chk("Zurück-Pfeil führt zurück",await pg.evaluate("location.hash")!=f"#lead/{lid}",await pg.evaluate("location.hash"))
        chk("Seite läuft nicht seitlich über",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
        # Offline-Seite
        await pg.evaluate("navigator.serviceWorker.ready.then(()=>1)"); await pg.reload(); await pg.wait_for_timeout(1500)
        ctrl=await pg.evaluate("!!navigator.serviceWorker.controller"); print("INFO Service Worker steuert:",ctrl)
        await ctx.set_offline(True)
        try:
            await pg.goto(B+"/vertrieb?offline=1",timeout=8000); txt=await pg.evaluate("document.body.innerText")
        except Exception as e: txt="FEHLER "+str(e)[:120]
        chk("Ohne Netz: eigene Hinweisseite statt Browser-Fehler","Keine Verbindung" in txt,txt[:150])
        await ctx.set_offline(False)
        chk("Keine JavaScript-Fehler",not fe,fe); await br.close()
        # Rechner: keine Handy-Kopfzeile
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":1280,"height":800},bypass_csp=True); pg=await ctx.new_page()
        await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*"); await pg.wait_for_timeout(1500)
        chk("Rechner: keine Handy-Kopfzeile, Seitenleiste wie gehabt",await pg.evaluate("!document.querySelector('.kopftitel')&&getComputedStyle(document.querySelector('.side')).height!=='auto'&&document.querySelector('.side').getBoundingClientRect().width>150"))
        await br.close()
asyncio.run(ui())
