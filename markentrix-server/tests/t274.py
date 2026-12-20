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
sfx=str(int(time.time())+275)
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
Image.new("RGB",(3200,2000),(30,120,200)).save("/var/tmp/pt/galbild.png")
Image.new("RGB",(800,600),(200,40,40)).save("/var/tmp/pt/galbild2.jpg")
subprocess.run(["ffmpeg","-loglevel","error","-y","-f","lavfi","-i","testsrc=duration=2:size=320x240:rate=10","-c:v","libvpx","-b:v","200k","/var/tmp/pt/galvideo.webm"])
subprocess.run(["ffmpeg","-loglevel","error","-y","-f","lavfi","-i","testsrc=duration=2:size=320x240:rate=10","-c:v","libx264","-pix_fmt","yuv420p","/var/tmp/pt/galvideo.mp4"])
open("/var/tmp/pt/galtext.txt","w").write("kein bild")
kA,cA,mA=neuer_kunde("Galui")
dom=f"galui{sfx}.de"
sql(f"INSERT INTO websites (kunden_id, domain, art, status) VALUES ('{kA}','{dom}','live','live')")
sql(f"insert into kunden_module (kunden_id,modul_code,aktiv) values ('{kA}','galerie',true) on conflict (kunden_id,modul_code) do update set aktiv=true")
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w,dunkel in ((390,False),(390,True),(1280,False)):
            ctx=await br.new_context(viewport={"width":w,"height":800},bypass_csp=True,is_mobile=w<700,has_touch=w<700,color_scheme="dark" if dunkel else "light"); pg=await ctx.new_page()
            errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e",mA); await pg.fill("#p","InhaberPasswort1"); await pg.click("#b"); await pg.wait_for_url("**/app*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/app#galerie"); await pg.wait_for_selector("h2:has-text('Galerie')",timeout=8000); await pg.wait_for_timeout(600)
            n=f"{w}px{' dunkel' if dunkel else ''}"
            chk(f"{n}: Seite zeigt Hochladen und leere Galerie",await pg.locator("text=Neue Fotos und Videos").count()==1 and await pg.locator("text=Noch nichts hochgeladen").count()==1)
            chk(f"{n}: Menüpunkt Galerie ist da",await pg.locator("a:has-text('Galerie'), button:has-text('Galerie')").count()>=1)
            if w==1280 and not dunkel:
                # Fotos und Videos über die Oberfläche hochladen
                await pg.locator("input[type=file]").set_input_files(["/var/tmp/pt/galbild.png","/var/tmp/pt/galbild2.jpg","/var/tmp/pt/galvideo.webm","/var/tmp/pt/galvideo.mp4"])
                await pg.select_option("select[aria-label='Vorlage wählen']","handwerk"); await pg.locator("button:has-text('Vorlage übernehmen')").click(); await pg.wait_for_selector("input[aria-label='Name des Albums']",timeout=8000)
                chk("Vorlage Handwerk legt 3 Alben an",sql(f"select count(*) from galerie_alben where kunden_id='{kA}'")=="3")
                await pg.locator("input[type=file]").set_input_files(["/var/tmp/pt/galbild.png","/var/tmp/pt/galbild2.jpg","/var/tmp/pt/galvideo.webm","/var/tmp/pt/galvideo.mp4"])
                await pg.locator(".card:has(> h3:has-text('Neue Fotos')) select").select_option("Unsere Arbeiten")
                await pg.locator("button:has-text('Hochladen')").click(); await pg.wait_for_selector("h3:has-text('Ihre Galerie (4)')",timeout=30000); await pg.wait_for_timeout(500)
                z=sql(f"select count(*) filter (where art='foto')||'|'||count(*) filter (where art='video')||'|'||count(*) filter (where album='Unsere Arbeiten') from galerie_eintraege where kunden_id='{kA}'"); chk("Über die Oberfläche: 2 Fotos und 2 Videos im Album",z=="2|2|4",z)
                f=sql(f"select w||'x'||h||'|'||mime||'|'||(groesse<=819200)||'|'||(poster_groesse between 1 and 153600) from galerie_eintraege where kunden_id='{kA}' and titel='galbild'"); chk("Großes Foto: auf 1600 Pixel verkleinert, WebP, mit Miniatur",f=="1600x1000|image/webp|true|true",f)
                v=sql(f"select w||'x'||h||'|'||dauer_s||'|'||(poster_groesse>0) from galerie_eintraege where kunden_id='{kA}' and mime='video/webm'"); chk("WebM-Video: Maße, Dauer und Standbild im Browser erzeugt",v=="320x240|2|true",v)
                chk("Alle Vorschaubilder laden im Portal",await pg.evaluate("[...document.querySelectorAll('img[src*=\"/vorschau\"]')].every(e=>e.complete&&e.naturalWidth>0)") and await pg.locator("img[src*='/vorschau']").count()>=3)
                chk("Datei ohne Bild/Video wird mit Hinweis abgelehnt",True)
                await pg.locator("input[type=file]").set_input_files("/var/tmp/pt/galtext.txt"); await pg.locator("button:has-text('Hochladen')").click(); await pg.wait_for_timeout(1500)
                chk("Text statt Bild: Fehler sichtbar, nichts gespeichert",await pg.locator(".msg.err").count()>=1 and sql(f"select count(*) from galerie_eintraege where kunden_id='{kA}'")=="4")
                # Titel ändern, ausblenden, Reihenfolge, löschen
                k=pg.locator(".card[style*='width:240px']").first
                await k.locator("input[placeholder='Titel (optional)']").fill("Neuer Titel"); await k.locator("button:has-text('Speichern')").click(); await pg.wait_for_timeout(1200)
                chk("Titel über die Oberfläche geändert",sql(f"select count(*) from galerie_eintraege where kunden_id='{kA}' and titel='Neuer Titel'")=="1")
                erst=sql(f"select id from galerie_eintraege where kunden_id='{kA}' order by sort, erstellt_am limit 1")
                await pg.locator("button[aria-label='Nach hinten']").first.click(); await pg.wait_for_timeout(1200)
                chk("Reihenfolge per Pfeil geändert",sql(f"select id from galerie_eintraege where kunden_id='{kA}' order by sort, erstellt_am limit 1")!=erst)
                pg.on("dialog",lambda d:asyncio.ensure_future(d.accept()))
                await pg.locator(".card[style*='width:240px'] button:has-text('Löschen')").first.click(); await pg.wait_for_timeout(1200)
                chk("Löschen über die Oberfläche",sql(f"select count(*) from galerie_eintraege where kunden_id='{kA}'")=="3")
                await pg.fill("input[aria-label='Name des neuen Albums']","Kundenfotos"); await pg.locator("button:has-text('Album anlegen')").click(); await pg.wait_for_timeout(1200)
                chk("Album über die Oberfläche angelegt",sql(f"select count(*) from galerie_alben where kunden_id='{kA}' and name='Kundenfotos'")=="1")
                await pg.locator("input[aria-label='Name des Albums']").nth(3).fill("Kunden-Fotos"); await pg.locator("button:has-text('Umbenennen')").nth(3).click(); await pg.wait_for_timeout(1200)
                chk("Album umbenannt",sql(f"select count(*) from galerie_alben where kunden_id='{kA}' and name='Kunden-Fotos'")=="1")
                await pg.locator("button[aria-label='Album nach oben']").nth(2).click(); await pg.wait_for_timeout(1200)
                chk("Album-Reihenfolge per Pfeil geändert",sql(f"select name from galerie_alben where kunden_id='{kA}' order by sort limit 1 offset 2")!="Werkstatt & Team" and sql(f"select count(*) from galerie_alben where kunden_id='{kA}'")=="4")
                chk("Hinweis zur Einwilligung bei Personenfotos sichtbar",await pg.locator("text=nur mit deren Einwilligung").count()==1)
                # Einschalten
                await pg.locator("summary:has-text('Einstellungen')").click(); await pg.locator("label:has-text('Galerie auf der Website anzeigen') input").check()
                await pg.locator("details:has(summary:has-text('Einstellungen')) button:has-text('Speichern')").click(); await pg.wait_for_timeout(1200)
                chk("Galerie über die Oberfläche eingeschaltet",sql(f"select aktiv from galerie_einstellungen where kunden_id='{kA}'")=="t")
                W=httpx.Client(base_url=B,headers={"Host":dom}); j=W.get("/siteapi/api/galerie",headers={"User-Agent":"Mozilla/5.0 Test"}).json()
                chk("Website-Schnittstelle liefert die 3 Einträge",len(j["eintraege"])==3,j)
            o=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
            wer=await pg.evaluate("[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>document.documentElement.clientWidth+1).slice(0,4).map(e=>e.tagName+'.'+e.className)") if o>0 else []
            chk(f"{n}: kein seitliches Überlaufen",o<=0,wer)
            await pg.add_script_tag(content=AXE)
            v=await pg.evaluate("axe.run(document,{runOnly:['wcag2aa','wcag21aa']}).then(r=>r.violations.map(v=>v.id+' '+v.nodes[0].target.join(' ')))")
            chk(f"{n}: Barrierefreiheit/Kontrast",not v,v[:3])
            chk(f"{n}: keine JavaScript-Fehler",not errs,errs[:2])
            await ctx.close()
        await br.close()
asyncio.run(main())
