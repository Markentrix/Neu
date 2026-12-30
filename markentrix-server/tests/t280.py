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
sfx=str(int(time.time())+280)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19,"steuernummer":"","ustid":""})


a.post("/api/admin/aufgaben",json={"titel":"Meine Aufgabe "+sfx,"zustaendig":"chef@test.de"})
a.post("/api/admin/aufgaben",json={"titel":"Freie Aufgabe "+sfx,"zustaendig":" "}) 
a.post("/api/admin/aufgaben",json={"titel":"Alte Aufgabe "+sfx,"zustaendig":"anderer@test.de","faellig_am":"2020-01-01"})
sql(f"update aufgaben set zustaendig='' where titel='Freie Aufgabe {sfx}'")
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w in (390,1280):
            ctx=await br.new_context(viewport={"width":w,"height":800}); pg=await ctx.new_page(); native=[]
            pg.on("dialog",lambda x:(native.append(x.message),asyncio.ensure_future(x.accept())))
            errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
            await pg.goto(B+"/admin"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",open("/var/tmp/pt/adminpw").read().strip()); await pg.click("#b"); await pg.wait_for_timeout(1500)
            await pg.goto(B+"/admin#meintag"); await pg.wait_for_selector("[data-aufgabenfilter]",timeout=8000)
            T=lambda: pg.locator(".tagblock:has([data-aufgabenfilter]) ul").inner_text()
            chk(f"@{w} Standard: Meine zeigt nur eigene",f"Meine Aufgabe {sfx}" in await T() and f"Freie Aufgabe {sfx}" not in await T())
            await pg.locator("[data-aufgabenfilter=unzugewiesen]").click()
            chk(f"@{w} Unzugewiesen zeigt freie Aufgabe",f"Freie Aufgabe {sfx}" in await T() and f"Meine Aufgabe {sfx}" not in await T(),await T())
            await pg.locator("[data-aufgabenfilter=ueberfaellig]").click()
            chk(f"@{w} Überfällig zeigt alte Aufgabe mit Zuständigem",f"Alte Aufgabe {sfx}" in await T() and "anderer@test.de" in await T(),await T())
            await pg.locator("[data-aufgabenfilter=alle]").click()
            txt=await T()
            chk(f"@{w} Alle zeigt alle drei",all(x+" Aufgabe "+sfx in txt for x in ("Meine","Freie","Alte")),txt)
            chk(f"@{w} Filter lädt nicht neu und markiert Auswahl",await pg.locator("[data-aufgabenfilter=alle]").get_attribute("aria-pressed")=="true" and await pg.locator("[data-aufgabenfilter=meine]").get_attribute("aria-pressed")=="false")
            ok=await pg.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1")
            chk(f"@{w} kein seitliches Überlaufen",ok)
            chk(f"@{w} keine JS-Fehler, keine Browserdialoge",not errs and not native,[errs,native])
            await ctx.close()
        await br.close()
asyncio.run(main())
