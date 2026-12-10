"""Handy (390 px) im Vertrieb: Tippflächen der Knöpfe, damit Hauptaktionen mit einem Daumen gehen."""
import httpx, time, subprocess, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+5500)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"daumen{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":"Daumen Test","email":adr,"status":"aktiv"}).json()["id"]
sql(f"update vertriebspartner set unterrolle='setter', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"})
c=httpx.Client(base_url=B,headers=H,timeout=90); c.post("/api/login",json={"email":adr,"password":"CloserPasswort2026x"})
lid=a.post("/api/admin/leads",json={"firma":f"Daumen Lead {sfx}","telefon":f"0519{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":pid}).json()["id"]
sql(f"update leads set email='dl{sfx}@kunde.de', wiedervorlage_am=current_date where id='{lid}'")
JS="""()=>{const r=[];document.querySelectorAll('main button, main a.btn, main .btn, .tabbar a, .tabbar button, main select, main input:not([type=hidden]):not([type=checkbox]):not([type=radio])').forEach(e=>{const b=e.getBoundingClientRect(),s=getComputedStyle(e);if(b.width<2||b.height<2||s.visibility==='hidden'||s.display==='none'||e.closest('[hidden],.weg'))return;if(b.height<36)r.push((e.textContent||e.getAttribute('aria-label')||e.name||e.tagName).trim().slice(0,30)+':'+Math.round(b.height))});return r}"""
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True); pg=await ctx.new_page(); fe=[]
        pg.on("pageerror",lambda e: fe.append(str(e)))
        await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        for name,hs in (("Heute","#heute"),("Meine Leads","#leads"),("Lead",f"#lead/{lid}"),("Pipeline","#pipeline")):
            await pg.goto(B+"/vertrieb"+hs); await pg.reload(); await pg.wait_for_timeout(1800)
            klein=await pg.evaluate(JS); print("INFO",name,"kleine Tippflächen (<36 px):",klein[:12])
            chk(f"{name}: höchstens 3 zu kleine Tippflächen",len(klein)<=3,klein)
            chk(f"{name}: kein seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
        chk("Keine JavaScript-Fehler",not fe,fe)
        await br.close()
asyncio.run(ui())
