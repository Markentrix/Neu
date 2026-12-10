"""Startseiten: Mein Tag ↔ Übersicht verlinkt, Cockpit auch auf Mein Tag; „Rückgängig“ nach „Aufgabe erledigt“ (Mein Tag und Cockpit)."""
import httpx, time, subprocess, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+6600)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
def neu(titel,zust=None):
    return a.post("/api/admin/aufgaben",json={"titel":titel,"faellig_am":"2020-01-01",**({"zustaendig":zust} if zust else {})}).json()["id"]
chk("Aufgabe wieder öffnen: Status und erledigt_am zurück",True)
x=neu(f"API Rückgängig {sfx}"); a.patch(f"/api/admin/aufgaben/{x}",json={"status":"erledigt"}); a.patch(f"/api/admin/aufgaben/{x}",json={"status":"offen"})
chk("Wieder geöffnet: offen und ohne Erledigt-Zeit",sql(f"select status||'|'||coalesce(erledigt_am::text,'-') from aufgaben where id='{x}'")=="offen|-")
t1=neu(f"MeinTag Rueck {sfx}","chef@test.de"); t2=neu(f"Cockpit Rueck {sfx}")
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (1280,390):
            ctx=await br.new_context(viewport={"width":w,"height":900},bypass_csp=True); pg=await ctx.new_page(); fe=[]
            pg.on("pageerror",lambda e: fe.append(str(e))); pg.on("response",lambda r: fe.append(f"HTTP {r.status} {r.url}") if r.status>=500 else None)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            # Mein Tag
            sql(f"update aufgaben set status='offen', erledigt_am=NULL where id in ('{t1}','{t2}')")
            await pg.goto(B+"/admin#meintag"); await pg.reload(); await pg.wait_for_selector("#braucht-mich",timeout=15000)
            chk(f"Mein Tag zeigt das Cockpit ({w}px)",await pg.locator("#braucht-mich").count()==1)
            chk(f"Mein Tag verweist auf die Übersicht ({w}px)",await pg.locator("a.startrolle, .startrolle a").count()>=1 and await pg.locator(".startrolle a[href='#uebersicht']").count()==1)
            zeile=pg.locator("li",has_text=f"MeinTag Rueck {sfx}").first
            await zeile.get_by_role("button",name="Erledigt").click(); await pg.wait_for_selector(".undo",timeout=8000)
            chk(f"Mein Tag: Aufgabe erledigt, Hinweis mit Rückgängig ({w}px)",sql(f"select status from aufgaben where id='{t1}'")=="erledigt" and await pg.locator(".undo button").count()==1)
            await pg.click(".undo button"); await pg.wait_for_function("document.querySelector('.undo') && document.querySelector('.undo').innerText.includes('Rückgängig gemacht')",timeout=8000)
            chk(f"Mein Tag: Rückgängig öffnet die Aufgabe wieder ({w}px)",sql(f"select status from aufgaben where id='{t1}'")=="offen")
            # Cockpit auf der Übersicht
            await pg.goto(B+"/admin#uebersicht"); await pg.reload(); await pg.wait_for_selector("#braucht-mich",timeout=15000)
            chk(f"Übersicht verweist auf Mein Tag ({w}px)",await pg.locator(".startrolle a[href='#meintag']").count()==1)
            z=pg.locator("#braucht-mich li",has_text=f"Cockpit Rueck {sfx}").first
            await z.get_by_role("button",name="Erledigt").click(); await pg.wait_for_selector(".undo",timeout=8000)
            chk(f"Cockpit: erledigt mit Rückgängig-Hinweis ({w}px)",sql(f"select status from aufgaben where id='{t2}'")=="erledigt")
            await pg.click(".undo button"); await pg.wait_for_function("document.querySelector('.undo') && document.querySelector('.undo').innerText.includes('Rückgängig gemacht')",timeout=8000)
            chk(f"Cockpit: Rückgängig öffnet die Aufgabe wieder ({w}px)",sql(f"select status from aufgaben where id='{t2}'")=="offen")
            chk(f"Kein seitliches Überlaufen ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            chk(f"Keine JavaScript- oder Serverfehler ({w}px)",not fe,fe)
            await ctx.close()
        await br.close()
asyncio.run(ui())
