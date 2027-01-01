"""E01/E02/E10-Teil: Offline-Speicher gehört einem Benutzer (Kontowechsel), Wiederholung bei Serverfehlern, dauerhafte Ablehnung in die Klärliste, verlorene Antwort ohne Dublette."""
import asyncio, httpx, time, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
ADMPW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); assert a.post("/api/login",json={"email":"chef@test.de","password":ADMPW}).status_code==200
sfx=str(int(time.time())+3280); PW="MonaPasswort123456"
def partner(n):
    pid=a.post("/api/admin/vertrieb/partner",json={"name":n,"email":f"{n.lower()}{sfx}@v.de"}).json()["id"]
    lk=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":f"{n.lower()}{sfx}@v.de","per_mail":False}).json()["einladungslink"].replace(B,"")
    time.sleep(1.5); httpx.post(B+"/api/einladung",headers=H,json={"token":lk.split("token=")[1],"password":PW}); return pid
p1=partner("Anna"); p2=partner("Bert"); m1=f"anna{sfx}@v.de"; m2=f"bert{sfx}@v.de"
lid=a.post("/api/admin/leads",json={"firma":f"E328 {sfx} GmbH","telefon":f"0511 88{sfx}","ort":"Celle","plz":"29221","vertriebspartner_id":p1}).json()["id"]
a.put("/api/admin/sicherheit",json={"lange_sitzung":False,"offline_daten":True})
def n_akt(t): return int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{lid}' and inhalt like '%{t}%'"))
API="import('/static/js/common.js').then(m=>"
async def login(pg,ctx,mail):
    await ctx.clear_cookies(); await pg.goto(B+"/"); await pg.evaluate("try{sessionStorage.clear()}catch(e){}")
    await pg.fill("#e",mail); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*"); await pg.wait_for_selector(".side a.nav",state="attached"); await pg.wait_for_timeout(700)
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True); pg=await ctx.new_page()
        errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
        await login(pg,ctx,m1)
        await pg.evaluate(API+"m.api('/api/vertrieb/heute'))"); await pg.wait_for_timeout(300)
        chk("Zwischenspeicher trägt den Besitzer",await pg.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('mk-oc:')).every(k=>JSON.parse(localStorage[k]).u===localStorage['mk-owner'])") and await pg.evaluate("Object.keys(localStorage).some(k=>k.startsWith('mk-oc:'))"))
        # E01: A legt offline Notiz an, Sitzung läuft ab, B meldet sich an
        await ctx.set_offline(True)
        r=await pg.evaluate(API+f"m.api('/api/vertrieb/leads/{lid}/aktivitaet',{{method:'POST',body:{{art:'notiz',inhalt:'E328-A-{sfx}'}}}}))"); chk("A: Notiz wird gemerkt",r and r.get("queued") is True,r)
        sql(f"delete from sitzungen where benutzer_id in (select id from benutzer where email='{m1}')")
        await ctx.set_offline(False)
        n=await pg.evaluate(API+"m.warteschlangeSenden().then(()=>m.wartendeEintraege()))"); chk("Abgelaufene Sitzung: Eintrag bleibt erhalten (kein Verlust)",n==1 and n_akt("E328-A")==0,n)
        await login(pg,ctx,m2)
        chk("B sieht keine wartenden Einträge von A",await pg.evaluate(API+"m.wartendeEintraege())")==0)
        chk("B: im Zwischenspeicher liegt nichts von A",await pg.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('mk-oc:')).every(k=>JSON.parse(localStorage[k]).u===localStorage['mk-owner'])") and await pg.evaluate("localStorage['mk-owner']")!=await pg.evaluate("JSON.parse(localStorage['mk-queue'])[0].u"))
        await pg.evaluate(API+"m.warteschlangeSenden())"); await pg.wait_for_timeout(500)
        chk("B sendet nichts von A (kein Nachsenden als B)",n_akt("E328-A")==0 and "mk-queue" in await pg.evaluate("Object.keys(localStorage).join(',')"))
        chk("B: Leiste zeigt keine fremden Einträge",await pg.locator("#offlineleiste").count()==0)
        await login(pg,ctx,m1)
        for _ in range(20):
            if n_akt("E328-A")>=1: break
            await pg.evaluate(API+"m.warteschlangeSenden())"); await pg.wait_for_timeout(300)
        chk("A wieder angemeldet: Eintrag wird genau einmal gesendet",n_akt("E328-A")==1,n_akt("E328-A"))
        # E02: 503 bleibt wartend, 422 in die Klärliste
        await ctx.set_offline(True)
        await pg.evaluate(API+f"m.api('/api/vertrieb/leads/{lid}/aktivitaet',{{method:'POST',body:{{art:'notiz',inhalt:'E328-B-{sfx}'}}}}))")
        await pg.route("**/api/vertrieb/leads/*/aktivitaet",lambda r:asyncio.ensure_future(r.fulfill(status=503,content_type="application/json",body='{"detail":"Später"}')))
        await ctx.set_offline(False)
        await pg.evaluate(API+"m.warteschlangeSenden())"); await pg.wait_for_timeout(300)
        chk("503: Eintrag bleibt wartend, nichts verloren",await pg.evaluate(API+"m.wartendeEintraege())")==1 and await pg.evaluate(API+"m.klaerliste().length)")==0 and n_akt("E328-B")==0)
        await pg.unroute("**/api/vertrieb/leads/*/aktivitaet")
        await pg.route("**/api/vertrieb/leads/*/aktivitaet",lambda r:asyncio.ensure_future(r.fulfill(status=422,content_type="application/json",body='{"detail":"Eingabe ungültig"}')))
        await pg.evaluate(API+"m.warteschlangeSenden())"); await pg.wait_for_timeout(400)
        chk("422: Eintrag wandert in die sichtbare Klärliste",await pg.evaluate(API+"m.wartendeEintraege())")==0 and await pg.evaluate(API+"m.klaerliste().length)")==1)
        txt=await pg.locator("#offlineleiste").inner_text() if await pg.locator("#offlineleiste").count() else ""
        chk("Leiste nennt die Klärung und bietet Anzeigen",("Klärung" in txt) and await pg.locator("#offlineleiste button").count()==1,txt)
        await pg.locator("#offlineleiste button").click(); await pg.wait_for_selector(".dlg")
        chk("Klärliste zeigt Grund und Verwerfen",("Eingabe ungültig" in await pg.locator(".dlg").inner_text()) and await pg.locator(".dlg button:has-text('Verwerfen')").count()==1)
        await pg.locator(".dlg button:has-text('Verwerfen')").click(); await pg.wait_for_timeout(300)
        chk("Verwerfen räumt auf",await pg.evaluate(API+"m.klaerliste().length)")==0)
        await pg.unroute("**/api/vertrieb/leads/*/aktivitaet")
        # Verlorene Antwort: Server hat verarbeitet, Antwort geht verloren -> Wiederholung ohne Dublette
        async def verloren(route):
            await route.fetch(); await route.abort()
        await pg.route("**/api/vertrieb/leads/*/aktivitaet",lambda r:asyncio.ensure_future(verloren(r)))
        r=await pg.evaluate(API+f"m.api('/api/vertrieb/leads/{lid}/aktivitaet',{{method:'POST',body:{{art:'notiz',inhalt:'E328-C-{sfx}'}}}}).then(x=>x,e=>e.message))")
        await pg.unroute("**/api/vertrieb/leads/*/aktivitaet")
        chk("Verlorene Antwort: Eintrag wartet, Server hat ihn schon",n_akt("E328-C")==1 and (r=={"queued":True} or isinstance(r,dict)),(r,n_akt("E328-C")))
        for _ in range(10):
            if await pg.evaluate(API+"m.warteschlangeSenden().then(()=>m.wartendeEintraege()))")==0: break
            await pg.wait_for_timeout(300)
        chk("Wiederholung erzeugt keine Dublette",n_akt("E328-C")==1,n_akt("E328-C"))
        chk("Keine JS-Fehler",not errs,errs)
        await br.close()
asyncio.run(main())
# Serverseitig: gleiche Kennung = gleiche Antwort, fremde Kennung/Pfad wird abgelehnt
c=httpx.Client(base_url=B,headers=H); assert c.post("/api/login",json={"email":m1,"password":PW}).status_code==200
k="kennung"+sfx; hk={"X-MK-Vorgang":k}
r1=c.post(f"/api/vertrieb/leads/{lid}/aktivitaet",json={"art":"notiz","inhalt":f"E328-D-{sfx}"},headers=hk); r2=c.post(f"/api/vertrieb/leads/{lid}/aktivitaet",json={"art":"notiz","inhalt":f"E328-D-{sfx}"},headers=hk)
chk("Server: gleiche Kennung wird nur einmal verarbeitet",r1.status_code==200 and r2.status_code==200 and n_akt("E328-D")==1,(r1.text,r2.text,n_akt("E328-D")))
r3=c.post(f"/api/vertrieb/leads/{lid}/kontakt",json={"ergebnis":"anruf_nicht_erreicht"},headers=hk); chk("Server: Kennung einer anderen Anfrage wird abgelehnt",r3.status_code==409,r3.text)
chk("Server: ungültige Kennung 400",c.post(f"/api/vertrieb/leads/{lid}/aktivitaet",json={"art":"notiz","inhalt":"x"},headers={"X-MK-Vorgang":"a b"}).status_code==400)
a.put("/api/admin/sicherheit",json={"offline_daten":False})
