"""Wer darf was: Übersicht aus den registrierten Schnittstellen, nur für Admins, Oberfläche."""
import httpx, time, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
chk("Ohne Login 401",httpx.get(B+"/api/admin/berechtigungen",headers=H).status_code==401)
d=a.get("/api/admin/berechtigungen").json(); z={x["schluessel"]:x["anzahl"] for x in d["rollen"]}
chk("Alle Rollen mit Anzahl",all(z.get(k,0)>0 for k in ("admin","kunde","vertrieb","oeffentlich")),z)
chk("Bekannte Admin-Route zählt als Admin, bekannte Website-Route als öffentlich",any(x["pfad"]=="/api/public/wartung" for x in d["oeffentlich"]) and not any(x["pfad"].startswith("/api/admin/") for x in d["oeffentlich"]),[x["pfad"] for x in d["oeffentlich"] if x["pfad"].startswith("/api/admin/")][:5])
chk("Keine Kunden- oder Vertriebsroute ohne Anmeldung",not any(x["pfad"].startswith(("/api/kunde/","/api/vertrieb/")) for x in d["oeffentlich"]),[x["pfad"] for x in d["oeffentlich"] if x["pfad"].startswith(("/api/kunde/","/api/vertrieb/"))][:8])
chk("Bereiche und Kundenrollen",{b["schluessel"] for b in d["bereiche"]}>={"kunden","finanzen","einstellungen"} and "tickets" in d["kunde_rollen"]["empfang"])
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]; pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(8000)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/admin#berechtigungen"); await pg.reload(); await pg.wait_for_timeout(2000); t=await pg.locator("body").inner_text()
            chk(f"[{w}] Seite zeigt Rollen und Bereiche","Wer darf was" in t and "Rollen und Schnittstellen" in t and "Empfang darf" in t,t[:200])
            chk(f"[{w}] Kein seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
            chk(f"[{w}] Keine JavaScript-Fehler",not fehler,fehler); await ctx.close()
        await br.close()
asyncio.run(ui())
