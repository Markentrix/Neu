"""Browser-Test: Gesprächsleitfaden (KI-Entwurf) im Lead zeigt Einwände mit Antwort und Rückfrage, kein „[object …]“, auch für alte gespeicherte Entwürfe (Handy 390 px und Desktop 1280 px)."""
import asyncio, httpx, time, os, sys, subprocess, json
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
AXEJS="/var/tmp/axe/node_modules/axe-core/axe.min.js"
if not os.path.exists(AXEJS): print("FAIL axe-core fehlt"); sys.exit(0)
AXE=open(AXEJS).read()
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
sfx=str(int(time.time())+192)
NEU={"aufhaenger":"Gut bewertet, aber kaum Online-Anfragen","einstieg":"Guten Tag, [Ihr Name] von Markentrix.","fragen":[{"frage":"Wie kommen Anfragen rein?","warum":"Ist-Stand"}],"nutzen":"Anfragen automatisch beantworten.",
     "einwaende":[{"einwand":"Wir haben schon eine Website","antwort":"Dann schaue ich nur, was fehlt.","rueckfrage":"Wer pflegt sie?"}],"abschluss":"Passt Dienstag?","wenn_nein":"Alles klar, danke.","nicht_sagen":["Keine Preise nennen"]}
ALT={"einstieg":"Alter Einstieg","fragen":["Alte Frage"],"nutzen":"Alter Nutzen","einwaende":[{"einwand":"Keine Zeit","antwort":"Kurz."}],"abschluss":"Alter Abschluss"}

async def lauf(br,w,h):
    ctx=await br.new_context(viewport={"width":w,"height":h},has_touch=w<500,bypass_csp=True); pg=await ctx.new_page(); errs=[]
    pg.on("pageerror",lambda e:errs.append(str(e)))
    await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
    for art,skript in (("neu",NEU),("alt",ALT)):
        lid=a.post("/api/admin/leads",json={"firma":f"Leitfaden {art} {sfx} {w}","telefon":f"0511 9{abs(hash((sfx,w,art)))%10**9}","ort":"Celle","plz":"29221","email":f"lf{art}{sfx}{w}@lead.de","ansprechpartner":"Herr Test"}).json()["id"]
        open("/tmp/t192.sql","w").write("update leads set skript=$j$"+json.dumps(skript,ensure_ascii=False)+"$j$::jsonb, skript_am=now() where id='"+lid+"';")
        subprocess.run(["chmod","644","/tmp/t192.sql"]); subprocess.run(["su","postgres","-c","psql -q -h /var/tmp/pgtest -p 54329 markentrix -f /tmp/t192.sql"],capture_output=True,text=True)
        chk(f"{w}px {art}: Entwurf gespeichert",sql(f"select skript is not null from leads where id='{lid}'")=="t")
        await pg.goto(B+"/admin#lead/"+lid); await pg.wait_for_selector(".ablaufleiste",timeout=8000); await pg.locator(".ablaufleiste button").nth(1).click(); await pg.wait_for_timeout(1500); await pg.evaluate("document.querySelectorAll('.ablauffeld details').forEach(d=>d.open=true)"); await pg.wait_for_selector("h2:text('Gesprächsleitfaden (KI-Entwurf)')",timeout=8000)
        await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=8000); await pg.wait_for_timeout(600)
        t=await pg.inner_text("main")
        chk(f"{w}px {art}: kein „[object“ im Text","[object" not in t,t[:300])
        fehlt=[x for x in (("Keine Zeit","Kurz.") if art=="alt" else ("Wir haben schon eine Website","Dann schaue ich nur","Wer pflegt sie?","Alles klar, danke.","Keine Preise nennen")) if x not in t]
        chk(f"{w}px {art}: Einwand und Antwort sichtbar",not fehlt,fehlt)
        chk(f"{w}px {art}: kein seitliches Überlaufen",await pg.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"))
        await pg.add_script_tag(content=AXE)
        r=await pg.evaluate("axe.run(document.querySelector('main')||document.body).then(r=>r.violations.map(v=>v.id+': '+v.nodes.map(n=>n.target.join(' ')).slice(0,2).join(' | ')))")
        chk(f"{w}px {art}: Barrierefreiheit (axe)",not r,r)
    chk(f"{w}px: keine JavaScript-Fehler",not errs,errs)
    await ctx.close()

async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w,h in ((390,800),(1280,900)): await lauf(br,w,h)
        await br.close()
asyncio.run(main())
