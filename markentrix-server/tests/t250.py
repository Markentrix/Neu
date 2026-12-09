"""Einführung (Vertrieb): Knopf meldet fehlende Regeln und Fragen verständlich, markiert falsche Fragen, schließt bei richtigen Antworten ab."""
import httpx, time, asyncio, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+5200)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"ei{sfx}@v.de"
pid=a.post("/api/admin/vertrieb/partner",json={"name":f"Ein Test {sfx}","email":adr,"status":"aktiv"}).json()["id"]
tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"EinPasswort2026xx"})
v=httpx.Client(base_url=B,headers=H,timeout=90); assert v.post("/api/login",json={"email":adr,"password":"EinPasswort2026xx"}).status_code==200
sql(f"update vertriebspartner set spielregeln_gelesen_am=now(), eignung_erforderlich=true where id='{pid}'")

v.post('/api/vertrieb/verpflichtung',json={'name':'Test Person','akzeptiert':True})

async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (390,1280):
            ctx=await br.new_context(viewport={"width":w,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]
            pg.on("pageerror",lambda e: fe.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","EinPasswort2026xx"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            sql(f"update vertriebspartner set einfuehrung_am=NULL where id='{pid}'")
            await pg.goto(B+"/vertrieb#einfuehrung"); await pg.reload(); await pg.wait_for_selector("text=Unsere Regeln",timeout=10000)
            K="button:has-text('Einführung abschließen')"
            await pg.click(K); await pg.wait_for_selector("text=Bitte hake alle 5 Regeln an",timeout=5000); chk(f"Ohne Regeln: klare Meldung ({w}px)",True)
            cbs=await pg.locator("input[type=checkbox]").all()
            for c in cbs[:3]: await c.check()
            await pg.click(K); chk(f"3 von 5 angehakt wird genannt ({w}px)",await pg.locator("text=3 von 5 sind angehakt").count()==1)
            for c in cbs[3:]: await c.check()
            await pg.click(K); await pg.wait_for_selector("text=Bitte beantworte noch die Fragen 1 und 2 und 3",timeout=5000); chk(f"Ohne Antworten: Meldung nennt die Fragen ({w}px)",True)
            chk(f"Meldung liegt im sichtbaren Bereich ({w}px)",await pg.evaluate("(()=>{const r=[...document.querySelectorAll('.msg')].pop().getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight})()"))
            await pg.locator("input[name=q_q1]").nth(1).check(); await pg.locator("input[name=q_q2]").first.check(); await pg.locator("input[name=q_q3]").first.check()
            await pg.click(K); await pg.wait_for_selector("text=Frage 1)",timeout=5000); chk(f"Falsche Antwort: Meldung nennt Frage 1 ({w}px)",True)
            chk(f"Falsche Frage ist markiert ({w}px)",await pg.evaluate("[...document.querySelectorAll('.card')].filter(c=>c.style.outline).length")==1)
            await pg.locator("input[name=q_q1]").first.check(); await pg.click(K); await pg.wait_for_function("!location.hash.includes('einfuehrung')",timeout=10000); await pg.wait_for_timeout(1500); chk(f"Mit richtigen Antworten abgeschlossen, weiter zum nächsten Schritt ({w}px)",sql(f"select einfuehrung_am is not null from vertriebspartner where id='{pid}'")=="t")
            chk(f"Keine JavaScript-Fehler ({w}px)",not fe,fe)
            await ctx.close()
        await br.close()
asyncio.run(ui())
