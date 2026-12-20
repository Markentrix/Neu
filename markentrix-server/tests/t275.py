import io
import asyncio, httpx, time, re, email, subprocess, os, sys, json
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
def mail_an(adr, enthaelt=""):
    time.sleep(1.2)
    return [m for m in mails() if adr in str(m["To"]) and enthaelt in str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))) + text(m)]
def token(adr):
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m))
            if g: return g.group(1)
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+276)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"


AXEJS="/var/tmp/axe/node_modules/axe-core/axe.min.js"
if not os.path.exists(AXEJS): print("FAIL axe-core fehlt"); sys.exit(0)
AXE=open(AXEJS).read()
from PIL import Image
def webp(w,h,farbe):
    b=io.BytesIO(); Image.new("RGB",(w,h),farbe).save(b,"WEBP"); return b.getvalue()
subprocess.run(["ffmpeg","-loglevel","error","-y","-f","lavfi","-i","testsrc=duration=2:size=320x240:rate=10","-c:v","libvpx","-b:v","200k","/var/tmp/pt/bvideo.webm"])
VID=open("/var/tmp/pt/bvideo.webm","rb").read()
kA,cA,mA=neuer_kunde("Galbau")
dom=f"galbau{sfx}.de"
sql(f"INSERT INTO websites (kunden_id, domain, art, status) VALUES ('{kA}','{dom}','live','live')")
sql(f"insert into kunden_module (kunden_id,modul_code,aktiv) values ('{kA}','galerie',true) on conflict (kunden_id,modul_code) do update set aktiv=true")
G="/api/kunde/galerie"
raw=lambda p,d,ct: cA.post(G+p,content=d,headers={"Content-Type":ct})
r1=raw("/foto?ml=%d&titel=Eingang&album=Werkstatt"%len(webp(320,240,(1,2,3))),webp(1200,900,(224,122,42))+webp(320,240,(1,2,3)),"image/webp")
r2=raw("/video?titel=Rundgang%20%3Cb%3E&album=Team&w=320&h=240&dauer=2",VID,"video/webm")
raw(f"/eintraege/{r2.json()['id']}/vorschau",webp(320,240,(9,9,9)),"image/webp")
raw("/foto?ml=%d&titel=Hof&album=Werkstatt"%len(webp(320,240,(1,2,3))),webp(1200,900,(10,200,10))+webp(320,240,(1,2,3)),"image/webp")
cA.put(G+"/einstellungen",json={"aktiv":True,"titel":"Unsere Galerie","intro":"Einblicke in den Alltag"})
SEITE="<!doctype html><html lang='de'><head><meta charset='utf-8'><title>Galerie</title><meta name='viewport' content='width=device-width,initial-scale=1'></head><body><main><h1>Test</h1><div id='galerie' data-mk-galerie>Die Galerie wird geladen.</div></main></body></html>"
JS=open(os.environ["MK_REPO"]+"/docs/bausteine/galerie.js").read()
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w in (390,1280):
            ctx=await br.new_context(viewport={"width":w,"height":800},is_mobile=w<700,has_touch=w<700); pg=await ctx.new_page()
            errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
            async def route(rt):
                u=rt.request.url.replace("http://"+dom,"")
                if u=="/" : return await rt.fulfill(status=200,content_type="text/html",body=SEITE)
                if u=="/galerie.js": return await rt.fulfill(status=200,content_type="text/javascript",body=JS)
                hd={"Host":dom,"User-Agent":"Mozilla/5.0 Test"}
                if rt.request.headers.get("range"): hd["Range"]=rt.request.headers["range"]
                r=httpx.get(B+"/siteapi"+u,headers=hd)
                await rt.fulfill(status=r.status_code,headers={k:v for k,v in r.headers.items() if k.lower() in ("content-type","content-range","accept-ranges","etag")},body=r.content)
            await ctx.route("http://"+dom+"/**",route)
            await pg.goto("http://"+dom+"/"); await pg.add_script_tag(url="http://"+dom+"/galerie.js"); await pg.wait_for_selector(".mkg-kachel",timeout=8000); await pg.wait_for_timeout(500)
            chk(f"{w}px: Überschrift, Einleitung und 3 Kacheln",await pg.locator("h2:has-text('Unsere Galerie')").count()==1 and await pg.locator("text=Einblicke in den Alltag").count()==1 and await pg.locator(".mkg-kachel").count()==3)
            chk(f"{w}px: Album-Filter mit Alle, Werkstatt, Team",await pg.locator(".mkg-filter button").all_inner_texts()==["Alle","Werkstatt","Team"])
            chk(f"{w}px: Miniaturen laden",await pg.evaluate("[...document.querySelectorAll('.mkg-kachel img')].every(e=>e.complete&&e.naturalWidth>0)"))
            chk(f"{w}px: Titel nur als Text (kein HTML aus dem Titel)",await pg.locator("b").count()==0 and await pg.locator("text=Rundgang <b>").count()>=1)
            await pg.locator(".mkg-filter button:has-text('Werkstatt')").click(); chk(f"{w}px: Filter Werkstatt zeigt 2",await pg.locator(".mkg-kachel").count()==2)
            await pg.locator(".mkg-filter button:has-text('Alle')").click()
            await pg.locator(".mkg-kachel").first.click(); await pg.wait_for_timeout(300)
            chk(f"{w}px: Großansicht zeigt das Foto",await pg.locator("dialog[open] img").evaluate("e=>e.complete&&e.naturalWidth>0") and await pg.locator("dialog[open] strong:has-text('Eingang')").count()==1)
            await pg.keyboard.press("ArrowRight"); await pg.wait_for_timeout(500)
            chk(f"{w}px: Pfeiltaste zeigt das Video mit Bedienelementen",await pg.locator("dialog[open] video[controls]").count()==1)
            ok=await pg.evaluate("new Promise(r=>{const v=document.querySelector('dialog[open] video'); v.addEventListener('loadedmetadata',()=>r(v.duration>1)); setTimeout(()=>r(false),6000); if(v.readyState>0) r(v.duration>1);})")
            chk(f"{w}px: Video lässt sich laden (Dauer bekannt)",ok)
            await pg.add_script_tag(content=AXE)
            v=await pg.evaluate("axe.run(document,{runOnly:['wcag2aa','wcag21aa']}).then(r=>r.violations.map(v=>v.id+' '+v.nodes[0].target.join(' ')))")
            chk(f"{w}px: Barrierefreiheit der Großansicht",not v,v[:3])
            await pg.keyboard.press("Escape"); await pg.wait_for_timeout(300)
            chk(f"{w}px: Escape schließt die Großansicht",await pg.locator("dialog[open]").count()==0)
            o=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth"); chk(f"{w}px: kein seitliches Überlaufen",o<=0,o)
            v=await pg.evaluate("axe.run(document,{runOnly:['wcag2aa','wcag21aa']}).then(r=>r.violations.map(v=>v.id+' '+v.nodes[0].target.join(' ')))"); chk(f"{w}px: Barrierefreiheit der Seite",not v,v[:3])
            chk(f"{w}px: keine JavaScript-Fehler",not errs,errs[:2])
            await ctx.close()
        # Galerie aus: Hinweistext bleibt
        cA.put(G+"/einstellungen",json={"aktiv":False,"titel":"x","intro":""})
        ctx=await br.new_context(); pg=await ctx.new_page()
        async def route2(rt):
            u=rt.request.url.replace("http://"+dom,"")
            if u=="/": return await rt.fulfill(status=200,content_type="text/html",body=SEITE)
            if u=="/galerie.js": return await rt.fulfill(status=200,content_type="text/javascript",body=JS)
            r=httpx.get(B+"/siteapi"+u,headers={"Host":dom,"User-Agent":"Mozilla/5.0 Test"}); await rt.fulfill(status=r.status_code,body=r.content,content_type="application/json")
        await ctx.route("http://"+dom+"/**",route2); await pg.goto("http://"+dom+"/"); await pg.add_script_tag(url="http://"+dom+"/galerie.js"); await pg.wait_for_timeout(1000)
        chk("Galerie aus: Hinweistext bleibt, keine Kacheln",await pg.locator("text=Die Galerie wird geladen.").count()==1 and await pg.locator(".mkg-kachel").count()==0)
        await br.close()
asyncio.run(main())
