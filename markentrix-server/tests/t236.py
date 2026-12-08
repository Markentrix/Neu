"""Verarbeitungsverzeichnis: Standardeinträge aus dem Portal, Notizen und eigene Tätigkeiten, PDF, nur Admin."""
import httpx, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
chk("Ohne Login 401",httpx.get(B+"/api/admin/verzeichnis",headers=H).status_code==401)
d=a.get("/api/admin/verzeichnis").json()
chk("Standardtätigkeiten mit Pflichtangaben",len(d["eigene"])>=8 and all(e["zweck"] and e["grundlage"] and e["frist"] and e["betroffene"] and e["daten"] for e in d["eigene"]),len(d["eigene"]))
chk("Dienstleister aus der AVV (Hetzner, Google, Anthropic)",{"Hetzner","Google","Anthropic"}<=set(w for u in d["dienstleister"] for w in ("Hetzner","Google","Anthropic") if w in u["name"]),[u["name"] for u in d["dienstleister"]])
chk("Auftragsverarbeitung und Auftraggeberzahl",len(d["auftrag"])>=3 and d["auftraggeber_anzahl"]>=0)
chk("Ungültiges Prüfdatum abgelehnt",a.put("/api/admin/verzeichnis",json={"geprueft_am":"kaputt"}).status_code==400)
r=a.put("/api/admin/verzeichnis",json={"notizen":{"leads":"Anwalt prüft lit. f","gibtesnicht":"x"},"eigene":[{"name":"Bewerbermanagement","zweck":"Bewerbungen von Vertriebspartnern"}],"geprueft_am":"2026-12-08","geprueft_von":"RA Muster"})
chk("Speichern",r.status_code==200,r.text)
d=a.get("/api/admin/verzeichnis").json(); l=[e for e in d["eigene"] if e["id"]=="leads"][0]
chk("Notiz, eigene Tätigkeit und Prüfvermerk gespeichert",l["notiz"]=="Anwalt prüft lit. f" and any(e["name"]=="Bewerbermanagement" and not e["standard"] for e in d["eigene"]) and d["geprueft_von"]=="RA Muster",d["geprueft_von"])
chk("Unbekannte Notiz-ID verworfen","gibtesnicht" not in str(d["eigene"]))
p=a.get("/api/admin/verzeichnis/verzeichnis.pdf"); chk("PDF",p.status_code==200 and p.content[:4]==b"%PDF" and len(p.content)>3000,p.status_code)
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]; pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(8000)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/admin#verzeichnis"); await pg.reload(); await pg.wait_for_timeout(2000); t=await pg.locator("body").inner_text()
            chk(f"[{w}] Seite zeigt Tätigkeiten, Dienstleister, Ergänzung","Als Verantwortlicher" in t and "Eingesetzte Dienstleister" in t and "Bewerbermanagement" in t,t[:200])
            chk(f"[{w}] Kein seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
            chk(f"[{w}] Keine JavaScript-Fehler",not fehler,fehler); await ctx.close()
        await br.close()
asyncio.run(ui())
