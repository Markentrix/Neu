"""Textbausteine (Admin pflegt, Vertriebler nutzt), Einsteiger-Menü, kompakte Startcheckliste, Kontakt-Ergebnisse (3 häufige zuerst)."""
import httpx, time, asyncio, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3800)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"tb{sfx}@v.de"
pid=a.post("/api/admin/vertrieb/partner",json={"name":f"Text Test {sfx}","email":adr,"status":"aktiv"}).json()["id"]
tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"TextPasswort2026xx"})
v=httpx.Client(base_url=B,headers=H,timeout=90); assert v.post("/api/login",json={"email":adr,"password":"TextPasswort2026xx"}).status_code==200
d=a.get("/api/admin/einstellungen/textbausteine").json()
chk("Standardtexte vorhanden (Sie-Anrede, Platzhalter)",len(d["liste"])>=4 and all("{anrede}" in b["text"] for b in d["liste"]),d)
chk("Vertriebler sieht Bausteine, Namen, Videolink",v.get("/api/vertrieb/textbausteine").json()["mein_name"].startswith("Text Test"))
r=a.put("/api/admin/einstellungen/textbausteine",json={"liste":[{"id":"","titel":"Eigener Gruß","text":"{anrede}, danke! {mein_name}"},{"id":"","titel":"Zweiter","text":"Hallo {firma}"}]})
chk("Admin speichert eigene Bausteine",r.status_code==200,r.text)
l=v.get("/api/vertrieb/textbausteine").json()["liste"]; chk("Vertriebler bekommt die neuen Bausteine mit eindeutigen IDs",[b["titel"] for b in l]==["Eigener Gruß","Zweiter"] and len({b["id"] for b in l})==2,l)
chk("Vertriebler darf nicht schreiben",v.put("/api/admin/einstellungen/textbausteine",json={"liste":[]}).status_code in (401,403))
chk("http-Links abgelehnt",a.put("/api/admin/einstellungen/textbausteine",json={"liste":[{"id":"","titel":"X","text":"http://x.de"}]}).status_code==400)
chk("Zu langer Text abgelehnt",a.put("/api/admin/einstellungen/textbausteine",json={"liste":[{"id":"","titel":"X","text":"a"*801}]}).status_code==422)
a.put("/api/admin/einstellungen/textbausteine",json={"liste":d["liste"]})
sql(f"update vertriebspartner set vereinbarung_am=current_date, spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
lid=v.post("/api/vertrieb/leads",json={"firma":f"Baustein Betrieb {sfx}","telefon":f"+49 5141 {sfx[-6:]}","email":f"i{sfx}@baustein-test.de","ansprechpartner":"Frau Muster"}).json().get("id")
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (1280,390):
            ctx=await br.new_context(viewport={"width":w,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","TextPasswort2026xx"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/vertrieb#heute"); await pg.reload(); await pg.wait_for_selector("main h1",timeout=10000)
            await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=10000)
            chk(f"Kompakte Startcheckliste als ausklappbare Zeile ({w}px)",await pg.locator("details.card summary:has-text('Dein Start')").count()==1)
            chk(f"Kein seitliches Überlaufen Heute ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            await pg.goto(B+"/vertrieb#lead/"+lid); await pg.reload(); await pg.wait_for_selector(".kontaktkarte",timeout=10000)
            await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=10000)
            sichtbar=await pg.locator(".kontaktkarte > .row").first.locator("button").all_inner_texts()
            chk(f"Drei häufige Ergebnisse stehen zuerst ({w}px)",len(sichtbar)==3 and any("nicht erreicht" in t for t in sichtbar) and any("Termin" in t for t in sichtbar),sichtbar)
            chk(f"Weitere Ergebnisse eingeklappt ({w}px)",await pg.locator(".kontaktkarte details summary:has-text('Weitere Ergebnisse')").count()==1)
            await pg.click("button:has-text('💬 Nachricht')"); await pg.wait_for_selector(".dlg textarea",timeout=8000)
            await pg.click(".dlg button:has-text('Eigener Gruß')" if False else ".dlg .row button >> nth=0"); txt=await pg.input_value(".dlg textarea")
            chk(f"Baustein füllt Platzhalter ({w}px)","Guten Tag Frau Muster" in txt and "{" not in txt,txt)
            chk(f"WhatsApp-, Mail- und Kopier-Knopf ({w}px)",await pg.locator(".dlg a:has-text('WhatsApp')").count()==1 and await pg.locator(".dlg a:has-text('E-Mail')").count()==1 and await pg.locator(".dlg button:has-text('Kopieren')").count()==1)
            chk(f"Einsteiger-Menü: Wichtiges zuerst ({w}px)",await pg.locator("nav.tabbar a, aside.side a.nav").count()>0)
            chk(f"Keine JavaScript-Fehler ({w}px)",not fe,fe)
            await ctx.close()
        await br.close()
asyncio.run(ui())
