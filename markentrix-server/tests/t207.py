"""Geführter Start: Sperre (Standard aus) schaltet Lead-Arbeit erst nach Pflichtschritten frei; Banner „Als Nächstes“."""
import httpx, time, asyncio, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3700)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"start{sfx}@v.de"
pid=a.post("/api/admin/vertrieb/partner",json={"name":f"Start Test {sfx}","email":adr,"status":"aktiv"}).json()["id"]
tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"StartPasswort2026xx"})
v=httpx.Client(base_url=B,headers=H,timeout=90); assert v.post("/api/login",json={"email":adr,"password":"StartPasswort2026xx"}).status_code==200; v.post("/api/vertrieb/verpflichtung",json={"name":"Test Person","akzeptiert":True})
sp=a.get("/api/admin/einstellungen/spielregeln").json()
chk("Sperre ist standardmäßig aus",sp.get("pflicht_start") is False and v.get("/api/vertrieb/leads").status_code==200 and v.get("/api/vertrieb/heute").status_code==200)
def setz(an): return a.put("/api/admin/einstellungen/spielregeln",json={**{k:sp[k] for k in ("ablauf","sagen","datenschutz","nach_termin","hilfe","erreichbar","video_link")},"pflicht_start":an}).status_code==200
chk("Sperre einschalten",setz(True))
r=v.get("/api/vertrieb/leads"); chk("Lead-Liste gesperrt mit klarer Meldung",r.status_code==403 and "Startschritte" in r.text and "Spielregeln lesen" in r.text,r.text)
chk("Heute, Anruf-Modus, Lead anlegen ebenfalls gesperrt",all(x==403 for x in (v.get("/api/vertrieb/heute").status_code,v.get("/api/vertrieb/naechster").status_code,v.post("/api/vertrieb/leads",json={"firma":"X","telefon":"0511 1"}).status_code)))
e=v.get("/api/vertrieb/einarbeitung").json(); chk("Einarbeitung bleibt erreichbar und nennt, was fehlt",len(e["gesperrt"])>=2 and "Spielregeln lesen" in e["gesperrt"],e)
chk("Spielregeln lesen bleibt erreichbar",v.get("/api/vertrieb/spielregeln").status_code==200 and v.post("/api/vertrieb/einarbeitung/spielregeln-gelesen").status_code==200)
r=v.get("/api/vertrieb/leads"); chk("Vertrag fehlt noch: weiter gesperrt",r.status_code==403 and "Handelsvertretervertrag" in r.text,r.text)
sql(f"update vertriebspartner set vereinbarung_am=current_date, eignung_erforderlich=false where id='{pid}'")
chk("Nach Vertrag und Spielregeln frei",v.get("/api/vertrieb/leads").status_code==200 and v.get("/api/vertrieb/einarbeitung").json()["gesperrt"]==[])
chk("Sperre wieder aus: Lead-Arbeit offen",setz(False) and a.get("/api/admin/einstellungen/spielregeln").json()["pflicht_start"] is False)
setz(True); sql(f"update vertriebspartner set vereinbarung_am=NULL, spielregeln_gelesen_am=NULL, eignung_erforderlich=true where id='{pid}'")
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (1280,390):
            ctx=await br.new_context(viewport={"width":w,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","StartPasswort2026xx"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+("/vertrieb#konto" if w>900 else "/vertrieb#heute")); await pg.reload();   # am Handy steht die Startkarte nur auf „Heute“
            await pg.wait_for_selector("[aria-label='Nächster Schritt']",timeout=10000)
            t=await pg.locator("[aria-label='Nächster Schritt']").inner_text()
            chk(f"Banner zeigt nächsten Schritt und Sperrhinweis ({w}px)","Als Nächstes" in t and "freigeschaltet" in t,t)
            chk(f"Kein seitliches Überlaufen ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            await pg.click("[aria-label='Nächster Schritt'] a.btn"); await pg.wait_for_timeout(1200)
            chk(f"Knopf führt zum Schritt ({w}px)",pg.url.split("#")[1] in ("vertrag","eignung","einfuehrung","spielregeln","leitfaden"),pg.url)
            chk(f"Keine JavaScript-Fehler ({w}px)",not fe,fe)
            await ctx.close()
        await br.close()
asyncio.run(ui())
