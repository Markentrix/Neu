"""Wartungsmodus: Banner-Daten öffentlich, Sperre nur für Kunden/Vertrieb, Admin und Website-API laufen weiter, Oberfläche zeigt Sperrseite."""
import httpx, time, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3700)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"wart{sfx}@v.de"
p=a.post("/api/admin/vertrieb/partner",json={"name":f"Wart {sfx}","email":adr,"status":"aktiv"}).json(); pid=p["id"]
tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"WartPasswort123456"}); time.sleep(1.5)
v=httpx.Client(base_url=B,headers=H,timeout=90); assert v.post("/api/login",json={"email":adr,"password":"WartPasswort123456"}).status_code==200
chk("Ohne Wartung: öffentlich aus",httpx.get(B+"/api/public/wartung").json()["aktiv"] is False)
chk("Vertriebler erreicht sein Portal",v.get("/api/vertrieb/einarbeitung").status_code==200)
chk("Ungültiges Datum abgelehnt",a.put("/api/admin/wartung",json={"aktiv":False,"text":"x","ab":"kaputt"}).status_code==400)
chk("Nur Hinweis speichern",a.put("/api/admin/wartung",json={"aktiv":False,"text":"Update um 22 Uhr","ab":"2026-12-09T22:00"}).status_code==200)
time.sleep(5.5); w=httpx.get(B+"/api/public/wartung").json(); chk("Hinweis öffentlich sichtbar, keine Sperre",w["text"]=="Update um 22 Uhr" and not w["aktiv"] and v.get("/api/vertrieb/einarbeitung").status_code==200,w)
chk("Wartung einschalten",a.put("/api/admin/wartung",json={"aktiv":True,"text":"Wir sind gleich zurück."}).status_code==200)
r=v.get("/api/vertrieb/einarbeitung"); chk("Vertriebler: 503 mit Text",r.status_code==503 and r.json().get("wartung") and "gleich zurück" in r.json()["detail"],r.text)
chk("Admin läuft weiter",a.get("/api/admin/wartung").status_code==200 and a.get("/api/admin/kunden").status_code==200)
chk("Anmeldung und Healthcheck laufen weiter",httpx.get(B+"/healthz").status_code==200 and httpx.post(B+"/api/login",headers=H,json={"email":adr,"password":"WartPasswort123456"}).status_code==200)
chk("Öffentliche Schnittstellen nicht gesperrt",httpx.get(B+"/api/public/wartung").status_code==200)
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w_,hh in ((390,800),(1280,900)):
            ctx=await br.new_context(viewport={"width":w_,"height":hh}); pg=await ctx.new_page(); fehler=[]; pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(8000)
            await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","WartPasswort123456"); await pg.click("#b"); await pg.wait_for_timeout(2500)
            t=await pg.locator("body").inner_text(); chk(f"[{w_}] Sperrseite für Vertriebler","Wartung" in t and "gleich zurück" in t,t[:200])
            chk(f"[{w_}] Kein seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
            await ctx.close()
        await br.close()
asyncio.run(ui())
a.put("/api/admin/wartung",json={"aktiv":False,"text":"","ab":""}); time.sleep(5.5)
chk("Wartung aus: Vertriebler wieder erreichbar",v.get("/api/vertrieb/einarbeitung").status_code==200)
