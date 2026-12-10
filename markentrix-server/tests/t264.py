"""App-Gefühl: weiche Seitenwechsel, Kontaktmenü per Lang-Drücken, Display bleibt im Anruf-Modus an."""
import httpx, time, subprocess, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+6600)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"appg{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":"AppG Test","email":adr,"status":"aktiv"}).json()["id"]
sql(f"update vertriebspartner set unterrolle='setter', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"})
c=httpx.Client(base_url=B,headers=H,timeout=90); c.post("/api/login",json={"email":adr,"password":"CloserPasswort2026x"})
lid=a.post("/api/admin/leads",json={"firma":f"AppG Lead {sfx}","telefon":f"0519{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":pid}).json()["id"]
sql(f"update leads set email='dl{sfx}@kunde.de', wiedervorlage_am=current_date where id='{lid}'")

INIT = """
window.__vt=[]; const o=document.startViewTransition&&document.startViewTransition.bind(document);
if(o){document.startViewTransition=function(cb){window.__vt.push(document.documentElement.dataset.richtung||'?');return o(cb);};}
window.__wl={req:0,rel:0};
Object.defineProperty(navigator,'wakeLock',{value:{request:async()=>{window.__wl.req++;const l=new EventTarget();l.release=async()=>{window.__wl.rel++;l.dispatchEvent(new Event('release'));};return l;}}});
"""
async def login(pw, breite, touch):
    br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":breite,"height":800},bypass_csp=True,has_touch=touch,is_mobile=touch); await ctx.add_init_script(INIT)
    pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
    await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
    await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
    return br,pg,fe
async def ui():
    async with async_playwright() as pw:
        # --- Handy
        br,pg,fe=await login(pw,390,True)
        await pg.goto(B+"/vertrieb#heute"); await pg.wait_for_timeout(1500)
        await pg.evaluate("window.__vt.length=0")
        await pg.evaluate("location.hash='#leads'"); await pg.wait_for_timeout(1200)
        await pg.evaluate(f"location.hash='#lead/{lid}'"); await pg.wait_for_timeout(1200)
        txt=await pg.evaluate("document.querySelector('main').textContent")
        chk("Lead-Seite zeigt nach dem Gleiten den Firmennamen",f"AppG Lead {sfx}" in txt,txt)
        await pg.go_back(); await pg.wait_for_timeout(1200)
        vt=await pg.evaluate("window.__vt"); print("INFO Richtungen",vt)
        chk("Gleiten: Liste→Lead 'vor', zurück 'zurueck'","vor" in vt and "zurueck" in vt,vt)
        chk("Nach Zurück steht die Liste wieder da",await pg.evaluate("location.hash")=="#leads" and await pg.evaluate("!!document.querySelector('main')"))
        chk("Nach dem Gleiten ist nichts hängen geblieben (keine Richtung gesetzt)",await pg.evaluate("document.documentElement.dataset.richtung===undefined"))
        # --- Kontaktmenü per Lang-Drücken
        await pg.evaluate(f"location.hash='#lead/{lid}'"); await pg.wait_for_timeout(1500)
        n=await pg.evaluate("document.querySelectorAll('main a[href^=\"tel:\"]').length"); chk("Lead hat einen Telefon-Link",n>0,n)
        await pg.evaluate("""()=>{const a=document.querySelector('main a[href^="tel:"]');const r=a.getBoundingClientRect();window.__a=a;
          const t=new Touch({identifier:1,target:a,clientX:r.x+5,clientY:r.y+5});
          a.dispatchEvent(new TouchEvent('touchstart',{bubbles:true,cancelable:true,touches:[t],targetTouches:[t],changedTouches:[t]}));}""")
        await pg.wait_for_timeout(900)
        d=await pg.evaluate("[...document.querySelectorAll('.dlg a, .dlg button')].map(x=>x.textContent.trim()+'|'+(x.getAttribute('href')||'')).join(' ; ')")
        chk("Lang drücken auf Telefon: Menü mit Anrufen, WhatsApp, Kopieren","Anrufen" in d and "WhatsApp" in d and "Kopieren" in d,d)
        chk("WhatsApp-Link hat Ländervorwahl 49","wa.me/49" in d,d)
        await pg.evaluate("document.dispatchEvent(new Event('touchend'))")
        await pg.evaluate("document.querySelectorAll('.dlg button[aria-label=Schließen]').forEach(b=>b.click())"); await pg.wait_for_timeout(300)
        await pg.evaluate("window.__a.addEventListener('click',e=>e.preventDefault())")
        await pg.evaluate("window.__a.click()"); await pg.wait_for_timeout(300)
        chk("Normales Tippen öffnet kein Menü",await pg.evaluate("document.querySelectorAll('.dlg').length")==0)
        # --- Display bleibt an
        await pg.evaluate("sessionStorage.setItem('mk-anrufmodus',JSON.stringify({modus:'heiss',erledigt:[],zurueck:[]}))")
        await pg.evaluate("location.hash='#heute'"); await pg.wait_for_timeout(300)
        await pg.evaluate(f"location.hash='#lead/{lid}'"); await pg.wait_for_timeout(800)
        w=await pg.evaluate("window.__wl"); chk("Im Anruf-Modus auf dem Lead: Display-Sperre angefordert",w["req"]>=1,w)
        await pg.evaluate("location.hash='#heute'"); await pg.wait_for_timeout(800)
        w2=await pg.evaluate("window.__wl"); chk("Beim Verlassen des Leads: Sperre wieder frei",w2["rel"]>=1,w2)
        await pg.evaluate("sessionStorage.removeItem('mk-anrufmodus')")
        n0=(await pg.evaluate("window.__wl"))["req"]
        await pg.evaluate(f"location.hash='#lead/{lid}'"); await pg.wait_for_timeout(800)
        chk("Ohne Anruf-Modus keine Sperre",(await pg.evaluate("window.__wl"))["req"]==n0)
        chk("Keine JavaScript-Fehler (Handy)",not fe,fe); await br.close()
        # --- Rechner: kein Gleiten
        br,pg,fe=await login(pw,1280,False)
        await pg.goto(B+"/vertrieb#heute"); await pg.wait_for_timeout(1500); await pg.evaluate("window.__vt.length=0")
        await pg.evaluate("location.hash='#leads'"); await pg.wait_for_timeout(1000)
        chk("Rechner: kein animierter Seitenwechsel",await pg.evaluate("window.__vt.length")==0)
        chk("Rechner: Seite wechselt trotzdem",await pg.evaluate("location.hash")=="#leads" and await pg.evaluate("!!document.querySelector('main h1')"))
        chk("Keine JavaScript-Fehler (Rechner)",not fe,fe); await br.close()
asyncio.run(ui())
