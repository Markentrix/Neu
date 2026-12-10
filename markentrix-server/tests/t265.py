"""App-Gefühl: weiche Seitenwechsel, Kontaktmenü per Lang-Drücken, Display bleibt im Anruf-Modus an."""
import httpx, time, subprocess, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+7700)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"gest{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":"Gest Test","email":adr,"status":"aktiv"}).json()["id"]
sql(f"update vertriebspartner set unterrolle='setter', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"})
c=httpx.Client(base_url=B,headers=H,timeout=90); c.post("/api/login",json={"email":adr,"password":"CloserPasswort2026x"})
lid=a.post("/api/admin/leads",json={"firma":f"Gest Lead {sfx}","telefon":f"0519{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":pid}).json()["id"]
sql(f"update leads set email='dl{sfx}@kunde.de', wiedervorlage_am=current_date where id='{lid}'")


async def login(pw, auto):
    br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True,has_touch=True,is_mobile=True)
    if auto: await ctx.add_init_script("try{localStorage.setItem('mk-gesten-auto','1')}catch(e){}")
    pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
    await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
    await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
    return br,pg,fe
async def ui():
    async with async_playwright() as pw:
        br,pg,fe=await login(pw,False)
        await pg.goto(B+"/vertrieb#heute"); await pg.wait_for_timeout(8500)
        chk("Automatisierter Browser: Gesten-Fenster öffnet sich nicht von selbst",await pg.evaluate("document.querySelectorAll('.gestenliste').length")==0)
        await pg.click(".tabbar >> text=Menü"); await pg.wait_for_timeout(400)
        chk("Menü hat den Knopf „Gesten“",await pg.evaluate("[...document.querySelectorAll('.dlg button')].some(b=>b.textContent.trim()==='Gesten')"))
        await pg.click(".dlg button:text-is('Gesten')"); await pg.wait_for_timeout(400)
        t=await pg.evaluate("document.querySelector('.gestenliste')?.textContent||''")
        chk("Übersicht nennt Runterziehen, Lang drücken, Wischen, Telefonnummer","Runterziehen" in t and "lang drücken" in t and "Telefonnummer" in t and "wischen" in t,t[:200])
        chk("Kein seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
        chk("Merker gesetzt",await pg.evaluate("localStorage.getItem('mk-gesten')")=="1")
        chk("Keine JavaScript-Fehler (Menü)",not fe,fe); await br.close()
        # automatisch (Test ausdrücklich eingeschaltet): einmal, danach nie wieder
        br,pg,fe=await login(pw,True)
        await pg.goto(B+"/vertrieb#heute"); await pg.wait_for_timeout(9500)
        chk("Von selbst geöffnet (einmal)",await pg.evaluate("document.querySelectorAll('.gestenliste').length")==1)
        await pg.click(".gestenliste >> text=Verstanden"); await pg.wait_for_timeout(300)
        chk("„Verstanden“ schließt das Fenster",await pg.evaluate("document.querySelectorAll('.gestenliste').length")==0)
        await pg.reload(); await pg.wait_for_timeout(9500)
        chk("Nach Neuladen kommt es nicht noch einmal",await pg.evaluate("document.querySelectorAll('.gestenliste').length")==0)
        chk("Keine JavaScript-Fehler (automatisch)",not fe,fe); await br.close()
asyncio.run(ui())
