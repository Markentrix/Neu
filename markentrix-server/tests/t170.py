"""Vertriebs- und Kundenportal am Handy (390 px): gleiche Messung wie t167 (Tippflächen, Schriftgröße, nichts verdeckt) + Blatt nach unten ziehen schließt es."""
import httpx, time, re, email, asyncio
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:1500])
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
def token(adr):
    time.sleep(1.2)
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m))
            if g: return g.group(1)
JS=re.search(r'JS=r"""(.*?)"""',open("/home/claude/neu/markentrix-server/tests/t167.py").read(),re.S).group(1)
ADMPW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":ADMPW})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True})
sfx=str(int(time.time())+700)
mv=f"mess{sfx}@v.de"; mk=f"mess{sfx}@k.de"
a.post("/api/admin/vertrieb/partner",json={"name":"Mess Vertrieb","email":mv,"status":"aktiv","einladen":True})
httpx.post(B+"/api/einladung",headers=H,json={"token":token(mv),"password":"VeraPasswort123"})
a.post("/api/admin/kunden",json={"firma":f"Mess Kunde {sfx}","ansprechpartner":"Tina Test","email":mk,"telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True})
httpx.post(B+"/api/einladung",headers=H,json={"token":token(mk),"password":"InhaberPasswort1"})
v=httpx.Client(base_url=B,headers=H); v.post("/api/login",json={"email":mv,"password":"VeraPasswort123"})
for i in range(3): v.post("/api/vertrieb/leads",json={"firma":f"Mess Lead {i} {sfx}","telefon":f"05141 8{sfx[-5:]}{i}","ort":"Celle"})
VS="heute leads pipeline provisionen uebersicht angebote vertrag konto willkommen leitfaden uebung".split()
KS="willkommen heute uebersicht briefing nachrichten freigaben anfragen termine kalender bewertungen unterlagen auswertung belege ablage beratung website dienste".split()
async def seite(pg,pfad,s):
    await pg.goto(B+pfad+"#"+s); await pg.wait_for_timeout(900)
    try: await pg.wait_for_load_state("networkidle",timeout=6000)
    except Exception: pass
    await pg.evaluate("window.scrollTo(0,0)"); return await pg.evaluate(JS)
async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for name,mail,pw_,pfad,seiten in (("Vertrieb",mv,"VeraPasswort123","/vertrieb",VS),("Kunde",mk,"InhaberPasswort1","/app",KS)):
            ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True,has_touch=True,is_mobile=True); pg=await ctx.new_page(); errs=[]
            pg.on("pageerror",lambda e:errs.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e",mail); await pg.fill("#p",pw_); await pg.click("#b"); await pg.wait_for_url("**"+pfad+"*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            ges={"klein":{},"zoom":{},"verdeckt":{}}
            for s in seiten:
                r=await seite(pg,pfad,s)
                for k in ges:
                    for x in r[k]: ges[k].setdefault(x,[]).append(s)
            sicht=lambda d: [f"{k} [{', '.join(v[:3])}]" for k,v in d.items()]
            chk(f"{name}: Tippflächen mindestens 44 px ({len(ges['klein'])} Fundstellen)",not ges["klein"],"\n  "+"\n  ".join(sicht(ges["klein"])[:40]))
            chk(f"{name}: Eingabefelder mindestens 16 px ({len(ges['zoom'])})",not ges["zoom"],"\n  "+"\n  ".join(sicht(ges["zoom"])[:40]))
            chk(f"{name}: nichts hinter Tab-Leiste/Plus-Knopf ({len(ges['verdeckt'])})",not ges["verdeckt"],"\n  "+"\n  ".join(sicht(ges["verdeckt"])[:40]))
            # Blatt nach unten ziehen
            await pg.goto(B+pfad+"#heute"); await pg.wait_for_selector(".hilfesuche",state="attached",timeout=8000)
            if await pg.locator(".hilfetoggle").is_visible(): await pg.click(".hilfetoggle")
            await pg.fill(".hilfesuche input","Leads anlegen" if name=="Vertrieb" else "Urlaub eintragen"); await pg.wait_for_timeout(300)
            await pg.locator(".hilfesuche input").press("Enter"); await pg.wait_for_selector(".dlg",timeout=4000)
            voll=await pg.evaluate("document.querySelector('.dlg').classList.contains('vollseite')")
            if not voll:
                b=await pg.locator(".dlg .dlgkopf h2").bounding_box(); cdp=await ctx.new_cdp_session(pg); x=b["x"]+20; y=b["y"]+b["height"]/2
                async def tp(t,yy): await cdp.send("Input.dispatchTouchEvent",{"type":t,"touchPoints":[] if t=="touchEnd" else [{"x":x,"y":yy}]})
                await tp("touchStart",y)
                for d in range(10,160,15): await tp("touchMove",y+d); await pg.wait_for_timeout(15)
                await tp("touchEnd",y+150); await pg.wait_for_timeout(500)
                chk(f"{name}: Blatt nach unten ziehen schließt es",await pg.locator(".dlg").count()==0)
                # kurzes Ziehen: bleibt offen
                if await pg.locator(".hilfetoggle").is_visible(): await pg.click(".hilfetoggle")
                await pg.fill(".hilfesuche input",""); await pg.fill(".hilfesuche input","Leads anlegen" if name=="Vertrieb" else "Urlaub eintragen"); await pg.wait_for_timeout(300)
                await pg.locator(".hilfesuche input").press("Enter"); await pg.wait_for_selector(".dlg",timeout=4000)
                b=await pg.locator(".dlg .dlgkopf h2").bounding_box(); y=b["y"]+b["height"]/2
                await tp("touchStart",y)
                for d in range(5,40,10): await tp("touchMove",y+d); await pg.wait_for_timeout(15)
                await tp("touchEnd",y+35); await pg.wait_for_timeout(400)
                chk(f"{name}: kurzes Ziehen lässt Blatt offen und springt zurück",await pg.locator(".dlg").count()==1 and await pg.evaluate("!document.querySelector('.dlg').style.transform"))
            else: chk(f"{name}: Hilfe-Blatt ist Vollseite (Ziehen nicht zutreffend)",True)
            chk(f"{name}: keine JS-Fehler",not errs,errs); await ctx.close()
        await br.close()
asyncio.run(main())
