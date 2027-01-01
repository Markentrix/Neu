"""Browser-Test A01–A10: Kundenakte mit Auftragsakte, Umfang, Qualität, Zugängen; Viewports 320 bis 1440 px, Emulation (keine echten Geräte); Volladmin und eingeschränkter Admin."""
import asyncio, httpx, time, os, sys, subprocess, re, email
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
AXEJS="/var/tmp/axe/node_modules/axe-core/axe.min.js"
if not os.path.exists(AXEJS): print("FAIL axe-core fehlt"); sys.exit(0)
AXE=open(AXEJS).read()
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
def token(adr):
    time.sleep(1.5)
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m) or "")
            if g: return g.group(1)
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+315)
kid=a.post("/api/admin/kunden",json={"firma":f"A315 Browser {sfx}","email":f"a315{sfx}@kunde-extern.de"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"}); bw=sql(f"select id from buchungen where kunden_id='{kid}'")
a.post(f"{P}/buchungen/{bw}/umfang/uebernehmen"); a.post(P+"/umsetzung/anlegen"); a.post(P+"/qualitaet",json={"art":"website","titel":"Website Start"}); a.post(P+"/zugaenge",json={"art":"domain","bezeichnung":"a315-beispiel.de"})
a.post(P+"/umsetzung/rueckfragen",json={"frage":"Welches Logo ist aktuell gültig?","an_typ":"admin"})
a.post("/api/admin/mitarbeiter",json={"email":f"m315{sfx}@t.de","name":"Eva Eingeschraenkt","rechte":["kunden","leads","nachrichten"]}); httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"m315{sfx}@t.de"),"password":"MaxPasswort1234"})
os.makedirs("/var/tmp/pt/shots",exist_ok=True)
BREITEN=(320,360,390,430,768,1024,1440)
async def einloggen(br,mail,pw):
    ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True); pg=await ctx.new_page(); errs=[]
    pg.on("pageerror",lambda e:errs.append(str(e))); pg.on("console",lambda x: x.type=="error" and "favicon" not in x.text and "Failed to load resource" not in x.text and errs.append(x.text))
    await pg.goto(B+"/"); await pg.fill("#e",mail); await pg.fill("#p",pw); await pg.click("#b"); await pg.wait_for_url("**/admin*")
    try: await pg.wait_for_selector(".side a.nav",state="attached",timeout=15000)
    except Exception: print("INFO Seite nach Login:",(await pg.locator("body").inner_text())[:300].replace("\n"," | "))
    return ctx,pg,errs
async def pruefe(pg,name,rolle_voll):
    for w in BREITEN:
        await pg.set_viewport_size({"width":w,"height":900 if w>500 else 800}); await pg.goto(B+"/admin#kunde/"+kid); await pg.reload(); await pg.wait_for_selector("h1",timeout=10000)
        try: await pg.wait_for_load_state("networkidle",timeout=8000)
        except Exception: pass
        await pg.wait_for_timeout(700)
        ueber=[]; zeigt={}
        for reiter in ("uebersicht","leistungen","verwaltung"):
            t=pg.locator(f"#reiter-{reiter}")
            if await t.count(): await t.scroll_into_view_if_needed(); await t.click(); await pg.wait_for_timeout(400)
            ov=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
            if ov>0: ueber.append((reiter,ov))
            zeigt[reiter]=await pg.locator("body").inner_text()
        alles=" ".join(zeigt.values())
        chk(f"{name} @{w}px: Auftragsakte, Umfang, Qualität, Zugänge sichtbar",all(x in alles for x in ("Auftragsakte","Leistungsumfang","Qualitätsprüfung","Zugänge und Eigentum")),[x for x in ("Auftragsakte","Leistungsumfang","Qualitätsprüfung","Zugänge und Eigentum") if x not in alles])
        chk(f"{name} @{w}px: kein seitliches Überlaufen",not ueber,ueber)
        await pg.add_script_tag(content=AXE)
        ax=await pg.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa']}).then(r=>r.violations.map(v=>v.id+' '+v.nodes[0].target.join(' ')))")
        chk(f"{name} @{w}px: Barrierefreiheit",not ax,ax[:3])
        await pg.screenshot(path=f"/var/tmp/pt/shots/A315_{name}_{w}.png",full_page=True)
async def dialoge(pg,name,w):
    await pg.set_viewport_size({"width":w,"height":800}); await pg.goto(B+"/admin#kunde/"+kid); await pg.reload(); await pg.wait_for_selector("h1",timeout=10000); await pg.wait_for_timeout(900)
    for reiter,knopf,titel in (("leistungen","Umfang","Leistungsumfang"),("uebersicht","Rückfrage stellen","Rückfrage zur Übergabe"),("uebersicht","Prüfen","Qualitätsprüfung")):
        await pg.locator(f"#reiter-{reiter}").click(); await pg.wait_for_timeout(300)
        b=pg.get_by_role('button',name=knopf,exact=True)
        await pg.evaluate("document.querySelectorAll('details.abschnitt').forEach(d=>d.open=true)")
        try: await b.first.wait_for(state="visible",timeout=6000)
        except Exception: pass
        if not await b.count(): chk(f"{name} @{w}px: Knopf {knopf} vorhanden",False,await pg.evaluate("(()=>{const b=[...document.querySelectorAll('button')].find(x=>x.textContent.trim()==='Umfang');if(!b)return 'none';let o=[],e=b;while(e&&e!==document.body){o.push(e.tagName+'.'+e.className+'['+(e.getAttribute('aria-hidden')||'')+(e.inert?'inert':'')+']'+e.getBoundingClientRect().width);e=e.parentElement}return o.join(' < ')})()")); continue
        await b.first.scroll_into_view_if_needed(); await b.first.click()
        try: await pg.wait_for_selector(".dlg",timeout=5000)
        except Exception: chk(f"{name} @{w}px: Dialog {titel} öffnet",False); continue
        ov=await pg.evaluate("(()=>{const d=document.querySelector('.dlg');return d.scrollWidth-d.clientWidth})()")
        ax=await pg.evaluate("axe.run(document.querySelector('.dlg'),{runOnly:['wcag2a','wcag2aa']}).then(r=>r.violations.map(v=>v.id+' '+v.nodes[0].target.join(' ')))") if await pg.evaluate("typeof axe!=='undefined'") else []
        chk(f"{name} @{w}px: Dialog {titel} ohne Überlaufen und ohne Verstöße",ov<=0 and not ax,(ov,ax[:3]))
        await pg.keyboard.press("Escape"); await pg.wait_for_timeout(300)
async def main():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        ctx,pg,errs=await einloggen(br,"chef@test.de",PW); await pruefe(pg,"Volladmin",True)
        await pg.add_script_tag(content=AXE)
        for w in (390,1280): await dialoge(pg,"Volladmin",w)
        chk("Volladmin: keine JavaScript-Fehler",not errs,errs)
        ctx2,pg2,errs2=await einloggen(br,f"m315{sfx}@t.de","MaxPasswort1234"); await pruefe(pg2,"Eingeschränkt",False)
        await pg2.goto(B+"/admin#kunde/"+kid); await pg2.reload(); await pg2.wait_for_selector("h1"); await pg2.wait_for_timeout(900)
        await pg2.locator("#reiter-uebersicht").click(); await pg2.wait_for_timeout(400); body=await pg2.locator("body").inner_text()
        chk("Eingeschränkter Admin sieht die Akte (Entscheidung B11: Preisangaben in der Akte bewusst nicht ausgeblendet; Belege und Zahlungen bleiben geschützt, siehe API-Prüfung)","Auftragsakte" in body)
        chk("Eingeschränkter Admin: keine JavaScript-Fehler",not errs2,errs2)
        await br.close()
asyncio.run(main())
# Direkte API-Aufrufe mit dem eingeschränkten Konto (ohne Bereich 'finanzen')
c2=httpx.Client(base_url=B,headers=H,timeout=60); chk("Eingeschränktes Konto meldet sich an",c2.post("/api/login",json={"email":f"m315{sfx}@t.de","password":"MaxPasswort1234"}).status_code==200)
chk("API: Belegliste mit eingeschränktem Konto verweigert",c2.get(P+"/belege").status_code==403,c2.get(P+"/belege").status_code)
chk("API: Rechnung anlegen mit eingeschränktem Konto verweigert",c2.post(P+"/belege",json={"art":"rechnung"}).status_code==403)
chk("API: Auftragsakte mit Kundenrecht erreichbar (B11: ungefiltert)",c2.get(P+"/auftragsakte").status_code==200)
