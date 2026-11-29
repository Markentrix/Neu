"""Digitale Unterschrift im Browser: Seite @390/1280 px, Barrierefreiheit, kein Überlaufen, Code, Zeichnen, Unterschreiben, Abgelaufen-Meldung."""
import httpx, time, re, email, subprocess, asyncio, os
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails(): return [] if not os.path.exists("/var/tmp/pt/mails.txt") else [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
def text(m):
    p=next((t.get_payload(decode=True) for t in m.walk() if t.get_content_type()=="text/plain"),b"") if m.is_multipart() else m.get_payload(decode=True)
    return (p or b"").decode("utf-8","replace")
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
a.put("/api/admin/einstellungen/signatur",json={"aktiv":True,"gegenzeichnung_standard":False})
sfx=str(int(time.time()))
kid=a.post("/api/admin/kunden",json={"firma":"Browser Sig "+sfx,"ansprechpartner":"Bernd Browser","email":f"bs{sfx}@s.de","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
def neu():
    aid=a.post(f"/api/admin/kunden/{kid}/avv",json={"module":["portal"],"hauptvertrag_datum":"2026-10-01","weisung_name":"Bernd","weisung_email":f"bs{sfx}@s.de"}).json()["id"]
    a.post("/api/admin/signaturen",json={"art":"avv","ref_id":aid}); return re.search(r"/signatur\?t=([A-Za-z0-9_-]+)",text(mails()[-1])).group(1)
AXE=open("/var/tmp/axe/node_modules/axe-core/axe.min.js").read() if os.path.exists("/var/tmp/axe/node_modules/axe-core/axe.min.js") else None
async def warte(pg, sel):
    try: await pg.wait_for_selector(sel, timeout=15000)
    except Exception:
        print("CANVAS", await pg.evaluate("(()=>{const c=document.querySelector('canvas');if(!c)return 'keins';const r=c.getBoundingClientRect(),s=getComputedStyle(c);return [r.width,r.height,s.display,s.visibility,s.opacity,c.outerHTML.slice(0,200)].join(' / ')})()"))
        print("FAIL wartete auf", sel, "| Seitentext:", (await pg.inner_text("body"))[:300].replace("\n"," | ")); raise
async def browser():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (390,1280):
            tok=neu(); pg=await br.new_page(viewport={"width":w,"height":900}); fehler=[]
            pg.on("pageerror",lambda e: fehler.append(str(e))); pg.on("console",lambda m: fehler.append(m.text) if m.type=="error" else None)
            await pg.goto(B+f"/signatur?t={tok}"); await warte(pg, 'canvas')
            ax=[]
            if AXE:
                await pg.evaluate(AXE); ax=await pg.evaluate("axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','best-practice']}).then(r=>r.violations.map(v=>v.id+' '+v.nodes[0].target.join(' ')))")
            ov=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
            chk(f"Seite @{w}px: ohne Barrierefreiheits-Verstoß und ohne Überlaufen",not ax and ov<=0,(ax,ov))
            chk(f"Seite @{w}px: Titel und Dokument-Link",await pg.inner_text("#titel")=="Vertrag zur Auftragsverarbeitung (AVV)" and await pg.is_visible("text=Vertrag als PDF ansehen"))
            await pg.fill("input[placeholder='Ort']","Celle"); await pg.fill("input[placeholder='Vor- und Nachname']","Bernd Browser")
            await pg.click("text=Einmalcode per E-Mail anfordern"); await warte(pg, "text=Wir haben einen Code an")
            code=re.search(r"\n(\d{6})\n",text(mails()[-1])).group(1)
            await pg.click("text=Verbindlich unterschreiben"); await warte(pg, "text=6-stelligen Code")
            chk(f"Seite @{w}px: ohne Code kommt eine verständliche Meldung",True)
            await pg.fill("input[aria-label='Einmalcode aus der E-Mail']",code); await pg.check("#sigok")
            box=await pg.locator("canvas").bounding_box(); await pg.mouse.move(box["x"]+30,box["y"]+60); await pg.mouse.down()
            for i in range(1,12): await pg.mouse.move(box["x"]+30+i*18,box["y"]+60+(i%3)*14)
            await pg.mouse.up()
            await pg.screenshot(path=f"/var/tmp/pt/signatur_{w}.png",full_page=True)
            await pg.click("text=Verbindlich unterschreiben"); await warte(pg, "text=Ihre Unterschrift ist gespeichert")
            chk(f"Seite @{w}px: Unterschrift mit Zeichnung gespeichert",sql(f"select unterschrift_bild is not null and status='abgeschlossen' from signaturen where token_hash=encode(sha256('{tok}'::bytea),'hex')")=="t")
            chk(f"Seite @{w}px: keine JavaScript-Fehler",not fehler,fehler)
            await pg.reload(); await warte(pg, "text=abgeschlossen")
            chk(f"Seite @{w}px: nach Abschluss nur noch Ansicht",not await pg.locator("canvas").count())
            await pg.close()
        pg=await br.new_page(viewport={"width":390,"height":800}); await pg.goto(B+"/signatur?t=gibtesnicht"); await warte(pg, "text=nicht (mehr) gültig")
        chk("Ungültiger Link: klare Meldung statt Fehlerseite",True)
        await br.close()
asyncio.run(browser())
