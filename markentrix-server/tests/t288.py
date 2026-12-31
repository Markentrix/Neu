"""Dialoge im Browser (Playwright, Chromium): Fokus beim Öffnen, Tab-Falle, gesperrter Hintergrund, Esc, Fokus zurück, verschachtelte Fenster,
Schutz vor ungespeicherten Eingaben (Esc, ✕, Zurück-Taste), Bereichssuche und Benachrichtigungen kollidieren nicht. Desktop 1280 px und Handy 390 px."""
import asyncio, httpx, time, subprocess, re, email
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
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
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m))
            if g: return g.group(1)
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+8800)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
adr=f"dlg{sfx}@k.de"; k=a.post("/api/admin/kunden",json={"firma":f"Dialog Kunde {sfx}","ansprechpartner":"Tina Test","email":adr,"telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
httpx.post(B+"/api/einladung",headers=H,json={"token":token(adr),"password":"InhaberPasswort1"})
for i in range(3): sql(f"INSERT INTO anfragen (kunden_id,name,kontakt,nachricht,quelle,status,erstellt_am,benachrichtigt) VALUES ('{k['id']}','Anfrager {i}','a{i}@x.de','Bitte um Rückruf','website','neu',now()-interval '{i+1} days',true)")
c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":adr,"password":"InhaberPasswort1"}); assert r.status_code==200,r.text
c.put("/api/me/ansicht",json={"tour_gesehen":True})
COOK=[{"name":x.name,"value":x.value,"domain":"localhost","path":"/"} for x in c.cookies.jar]
IN="""(() => { const d=[...document.querySelectorAll('.dlg')].pop(); return !!d && d.contains(document.activeElement); })()"""
async def lauf(br,w):
    ctx=await br.new_context(viewport={"width":w,"height":820},bypass_csp=True,has_touch=w<500); await ctx.add_cookies(COOK); pg=await ctx.new_page(); errs=[]
    pg.on("pageerror",lambda e:errs.append(str(e)))
    await pg.goto(B+"/app#anfragen"); await pg.wait_for_selector(".app-header",timeout=15000); await pg.wait_for_timeout(1500)
    t=f"@{w}px: "
    # --- Bereichssuche: Knopf sichtbar, öffnet, Fokus, Esc, Fokus zurück
    sk=pg.locator(".app-directory-button"); bb=await sk.bounding_box()
    chk(t+"Suchknopf sichtbar mit Symbol, mind. 44x44, benannt",bool(bb) and bb["width"]>=44 and bb["height"]>=44 and await sk.locator(".sym, svg").count()>=1 and bool(await sk.get_attribute("aria-label")),bb)
    await sk.focus(); await sk.press("Enter"); await pg.wait_for_selector(".app-directory",timeout=4000); await pg.wait_for_timeout(300)
    chk(t+"Bereichssuche: Fokus liegt im Fenster",await pg.evaluate(IN))
    chk(t+"Hintergrund gesperrt (inert), Fenster gesetzt",await pg.evaluate("!!document.querySelector('.app-shell').closest('[inert]') && document.querySelector('.dlg').getAttribute('aria-modal')==='true'"))
    ok=True
    for i in range(30):
        await pg.keyboard.press("Tab")
        if not await pg.evaluate(IN): ok=False; break
    chk(t+"Tab führt nur innerhalb des Fensters (30x)",ok)
    ok=True
    for i in range(30):
        await pg.keyboard.press("Shift+Tab")
        if not await pg.evaluate(IN): ok=False; break
    chk(t+"Shift+Tab führt nur innerhalb des Fensters (30x)",ok)
    await pg.keyboard.press("Escape"); await pg.wait_for_timeout(300)
    chk(t+"Esc schließt die Bereichssuche",await pg.locator(".dlg").count()==0)
    chk(t+"Fokus kehrt zum Suchknopf zurück",await pg.evaluate("document.activeElement && document.activeElement.classList.contains('app-directory-button')"))
    chk(t+"Hintergrund wieder bedienbar",await pg.evaluate("!document.querySelector('.app-shell').closest('[inert]')"))
    # --- Benachrichtigungen und Dialog kollidieren nicht
    await pg.click(".glocke"); await pg.wait_for_timeout(300); offen=await pg.evaluate("getComputedStyle(document.querySelector('.glockepanel')).display!=='none'")
    await pg.click(".app-directory-button"); await pg.wait_for_selector(".dlg",timeout=4000); await pg.wait_for_timeout(200)
    chk(t+"Benachrichtigungen schließen, wenn ein Fenster aufgeht",offen and await pg.evaluate("getComputedStyle(document.querySelector('.glockepanel')).display==='none'"),offen)
    await pg.keyboard.press("Escape"); await pg.wait_for_timeout(200)
    # --- Fenster mit Eingabe: Antworten
    await pg.goto(B+"/app#heute"); await pg.wait_for_selector(".app-header",timeout=15000); await pg.wait_for_timeout(1500)
    knopf=pg.locator("button:text-matches('antworten','i')").first
    await knopf.focus(); await knopf.press("Enter"); await pg.wait_for_selector(".dlg",timeout=5000); await pg.wait_for_timeout(300)
    chk(t+"Antwort-Fenster: Fokus im Fenster",await pg.evaluate(IN))
    feld=pg.locator(".dlg textarea, .dlg input[type=text], .dlg input:not([type])").first
    if await feld.count()==0: print("FAIL kein Eingabefeld im Antwort-Fenster"); await ctx.close(); return
    # unveränderte Eingabe: Esc schließt direkt
    await pg.keyboard.press("Escape"); await pg.wait_for_timeout(300); chk(t+"Ohne Eingabe schließt Esc sofort",await pg.locator(".dlg").count()==0)
    chk(t+"Fokus kehrt zum Auslöser zurück",await pg.evaluate("document.activeElement && /antworten/i.test(document.activeElement.textContent)"))
    # mit Eingabe
    await knopf.press("Enter"); await pg.wait_for_selector(".dlg",timeout=5000); await pg.wait_for_timeout(300)
    feld=pg.locator(".dlg textarea, .dlg input[type=text], .dlg input:not([type])").first; await feld.fill("Meine Antwort, noch nicht gesendet"); await pg.wait_for_timeout(200)
    await pg.keyboard.press("Escape"); await pg.wait_for_timeout(400)
    chk(t+"Mit Eingabe: Esc fragt nach (zweites Fenster), erstes bleibt",await pg.locator(".dlgoverlay").count()==2 and "nicht gespeichert" in await pg.locator(".dlg").last.inner_text())
    chk(t+"Rückfrage: Fokus im obersten Fenster",await pg.evaluate(IN))
    ok=True
    for i in range(12):
        await pg.keyboard.press("Tab")
        if not await pg.evaluate(IN): ok=False; break
    chk(t+"Rückfrage: Tab bleibt im obersten Fenster (verschachtelt)",ok)
    await pg.keyboard.press("Escape"); await pg.wait_for_timeout(300)
    chk(t+"Esc schließt nur die Rückfrage, Eingabe bleibt erhalten",await pg.locator(".dlgoverlay").count()==1 and await feld.input_value()=="Meine Antwort, noch nicht gesendet")
    await pg.go_back(); await pg.wait_for_timeout(500)
    chk(t+"Zurück-Taste mit Eingabe: fragt nach statt zu schließen",await pg.locator(".dlgoverlay").count()==2 and "#heute" in pg.url,[await pg.locator(".dlgoverlay").count(),pg.url])
    await pg.locator("[data-bestaetigen=nein]").click(); await pg.wait_for_timeout(300)
    chk(t+"„Abbrechen“ in der Rückfrage lässt das Fenster mit Eingabe offen",await pg.locator(".dlgoverlay").count()==1 and await pg.locator(".dlg textarea, .dlg input[type=text], .dlg input:not([type])").first.input_value()!="")
    await pg.locator(".dlg [aria-label=Schließen]").click(); await pg.wait_for_timeout(400)
    chk(t+"✕ mit Eingabe fragt ebenfalls nach",await pg.locator(".dlgoverlay").count()==2)
    await pg.locator("[data-bestaetigen=ja]").click(); await pg.wait_for_timeout(500)
    chk(t+"„Verwerfen und schließen“ schließt beide Fenster",await pg.locator(".dlgoverlay").count()==0 and await pg.evaluate("!document.querySelector('.app-shell').closest('[inert]')"))
    # Zurück ohne Eingabe: Fenster zu, Seite bleibt
    await knopf.focus(); await knopf.press("Enter"); await pg.wait_for_selector(".dlg",timeout=5000); await pg.go_back(); await pg.wait_for_timeout(500)
    chk(t+"Zurück-Taste ohne Eingabe schließt das Fenster, Seite bleibt",await pg.locator(".dlg").count()==0 and "#heute" in pg.url,pg.url)
    chk(t+"keine JavaScript-Fehler",not errs,errs); await ctx.close()
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w in (1280,390): await lauf(br,w)
        await br.close()
asyncio.run(main())
