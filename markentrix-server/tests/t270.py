import httpx, time, subprocess, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
"""Setter-Ablauf: Terminbuchung ohne [object …], Gesprächsbogen Frage für Frage, Details einklappbar; Handy und Desktop."""
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+13000)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"setab{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":"SetterAb Test","email":adr,"status":"aktiv"}).json()["id"]
sql(f"update vertriebspartner set unterrolle='setter', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"})
lid=a.post("/api/admin/leads",json={"firma":f"SetterAb Lead {sfx}","telefon":f"0519{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":pid}).json()["id"]
sql(f"update leads set email='dl{sfx}@kunde.de', wiedervorlage_am=current_date where id='{lid}'")
sql(f"insert into lead_gespraechsbogen(lead_id,antworten,geaendert_von) values ('{lid}',jsonb_build_object('verlust','x','W',1,'entscheidung','y'),'test') on conflict do nothing")


def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
async def pruefe(pg,name):
    await pg.goto(B+f"/vertrieb#lead/{lid}"); await pg.reload(); await pg.wait_for_selector(".ablaufleiste",timeout=15000); await pg.wait_for_timeout(800)
    await pg.locator(".ablaufleiste button").nth(1).click(); await pg.wait_for_timeout(1500)
    chk(name+": Fragen zeigen nur eine Frage, Vorwissen zugeklappt",await pg.locator(".bogenfragetext").count()==1 and await pg.locator(".ablauffeld details[open]").count()==0)
    await pg.locator(".bogenpunkte button").first.click(); await pg.wait_for_timeout(300)
    h1=await pg.evaluate("document.querySelector('.bogenkarte').getBoundingClientRect().height")
    chk(name+": Bogenkarte kompakt (unter 900 px, Tippflächen jetzt mind. 44 px)",h1<900,h1)
    await pg.locator(".bogenpunkte button").first.click(); await pg.wait_for_timeout(300); await pg.locator(".bogenkarte textarea").first.fill("Antwort eins"); await pg.locator(".bogennav button:has-text('Nächste Frage')").click(); await pg.wait_for_timeout(500)
    chk(name+": Nächste Frage zeigt Frage 2",await pg.locator(".bogenkarte >> text=Frage 2 von 7").count()==1)
    await pg.locator(".ablaufleiste button").nth(2).click(); await pg.wait_for_timeout(2500)
    txt=await pg.locator(".ablauffeld").inner_text()
    chk(name+": Termin ohne [object …]",not "[object" in txt,txt[:200])
    chk(name+": Termin hat Zustimmungszeile",await pg.locator(".zustimmung").count()==1)
    tage=await pg.locator(".tagleiste button").count()
    chk(name+": Tage als Leiste und Uhrzeiten als Raster (oder Hinweis ohne freie Zeiten)",(tage>=1 and await pg.locator(".zeitenraster .zeit").count()>=1) or "keine freien Zeiten" in txt or "nicht eingerichtet" in txt,txt[:200])
    if tage>=2:
        await pg.locator(".tagleiste button").nth(1).click(); await pg.wait_for_timeout(300)
        chk(name+": Tagwechsel markiert den Tag",await pg.locator(".tagleiste button.on").count()==1 and await pg.locator(".tagleiste button").nth(1).get_attribute("aria-pressed")=="true")
    await pg.locator("summary:has-text('Details')").click(); await pg.wait_for_timeout(1200)
    chk(name+": Angebot und Details als zugeklappte Abschnitte, Details offen",await pg.locator("details.leadabschnitt").count()==2 and await pg.locator("details.leadabschnitt[open]").count()==1 and await pg.locator("h2:has-text('Zeitleiste')").is_visible())
    chk(name+": kein seitliches Überlaufen",await pg.evaluate("document.documentElement.scrollWidth-innerWidth")<=1)
    await pg.screenshot(path=f"/tmp/s_{name}.png")
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for name,vp,mob in (("Handy",{"width":390,"height":844},True),("Desktop",{"width":1280,"height":900},False)):
            ctx=await br.new_context(viewport=vp,bypass_csp=True,has_touch=mob,is_mobile=mob); pg=await ctx.new_page(); fe=[]
            pg.on("pageerror",lambda e: fe.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pruefe(pg,name)
            chk(name+": keine JavaScript-Fehler",not fe,fe)
            await ctx.close()
        await br.close()
asyncio.run(ui())
