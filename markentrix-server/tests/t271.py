import httpx, time, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
"""Admin Desktop: Symbole statt Emojis im Menü; Kunde mit Reitern; Vertrieb Heute mit großem Anrufen."""
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+13000)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
kid=a.post("/api/admin/kunden",json={"firma":f"Reiter Kunde {sfx}","ansprechpartner":"Rita Reiter","email":f"r{sfx}@kunde.de","telefon":f"0516{sfx}"}).json().get("id")
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":1280,"height":900},bypass_csp=True); pg=await ctx.new_page(); fe=[]
        pg.on("pageerror",lambda e: fe.append(str(e)))
        await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
        await pg.goto(B+f"/admin#kunde/{kid}"); await pg.reload(); await pg.wait_for_selector(".kundenuebersicht",timeout=15000); await pg.wait_for_timeout(1500)
        chk("Desktop-Menü: Liniensymbole vor den Punkten",await pg.locator(".side a.nav .sym.navsym").count()>=5)
        chk("Menü ohne Emoji-Vorsatz",await pg.evaluate("(()=>{const a=document.querySelector('.side a.nav');return getComputedStyle(a,'::before').content==='none'||getComputedStyle(a,'::before').content==='normal'})()"))
        chk("Kunde: sechs Reiter",await pg.locator(".kundenreiter button").count()==6)
        chk("Kunde: Übersicht zeigt keine Abrechnungskarten",await pg.locator("h2:text-is('Buchungen'):visible").count()==0)
        await pg.click(".kundenreiter button:text-is('Verwaltung')"); await pg.wait_for_timeout(300)
        chk("Kunde: Verwaltung zeigt Portal-Zugang",await pg.locator("summary:has-text('Portal-Zugang'), h2:has-text('Portal-Zugang')").count()>=1)
        await pg.click(".kundenreiter button:text-is('Leistungen')"); await pg.wait_for_timeout(300)
        chk("Kunde: Leistungen zeigt Module",await pg.locator("summary:has-text('Module des Kunden'), h2:has-text('Module des Kunden')").count()>=1)
        await pg.click(".kundenreiter button:text-is('Finanzen')"); await pg.wait_for_timeout(300)
        chk("Kunde: Finanzen zeigt Buchungen",await pg.locator("summary:has-text('Buchungen'), h2:has-text('Buchungen')").count()>=1)
        await pg.reload(); await pg.wait_for_selector(".kundenreiter",timeout=15000)
        chk("Kunde: Reiter bleibt nach Neuladen",await pg.locator(".kundenreiter button[aria-selected=true]").inner_text()=="Finanzen")
        chk("Kunde: Ansehen-Knopf ohne Emoji",await pg.locator("button:has-text('Ansehen als Kunde')").count()>=1 and await pg.locator("text=👁").count()==0)
        chk("Keine JavaScript-Fehler",not fe,fe)
        await br.close()
asyncio.run(ui())
