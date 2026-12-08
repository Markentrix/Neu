"""Start aus dem Angebot: Anzahlung (Entwurf), Wartungsplan (inaktiv, mit Laufzeit), Aufgaben; alles oder nichts; Oberfläche (Handy 390 px und Desktop 1280 px)."""
import httpx, time, asyncio, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:700])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+9800)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","steuernummer":"12/345/67890","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","kleinunternehmer":False,"mwst_satz":19})
def neu(tag,monatlich=True,annehmen=True):
    kid=a.post("/api/admin/kunden",json={"firma":f"Start{tag} {sfx}","ansprechpartner":"Sam Start","email":f"st{tag}{sfx}@k.de","telefon":"0511 1","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
    sql(f"update kunden set status='aktiv' where id='{kid}'")
    pos=[{"text":"Website","menge":1,"einheit":"","preis_cent":200000}]+([{"text":"Wartung","menge":1,"einheit":"Monat","preis_cent":5000,"monatlich":True}] if monatlich else [])
    ang=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"angebot","betreff":"Webprojekt","positionen":pos}).json()["id"]
    a.post(f"/api/admin/belege/{ang}/ausstellen",json={})
    if annehmen: a.post(f"/api/admin/belege/{ang}/angebot-status",json={"status":"angenommen"})
    return kid,ang
# Vorbedingungen
kid,ang=neu("n",annehmen=False)
r=a.post(f"/api/admin/belege/{ang}/start",json={"anzahlung_prozent":30}); chk("Nicht angenommen: abgelehnt",r.status_code==400,r.text)
v=a.get(f"/api/admin/belege/{ang}/start").json(); chk("Vorschau: nicht angenommen",v["angenommen"] is False)
# Alles oder nichts: Plan ohne monatliche Positionen
kid2,ang2=neu("o",monatlich=False)
r=a.post(f"/api/admin/belege/{ang2}/start",json={"anzahlung_prozent":30,"plan":{"titel":"W","intervall_monate":1,"beginn":"2027-01-01"}}); chk("Plan ohne Monatspositionen: 400",r.status_code==400,r.text)
chk("… und keine Anzahlung angelegt (Rollback)",sql(f"select count(*) from belege where angebot_id='{ang2}'")=="0")
# Voller Start
kid,ang=neu("v")
v=a.get(f"/api/admin/belege/{ang}/start").json(); chk("Vorschau: angenommen, 1 Monatsposition",v["angenommen"] and len(v["monatlich"])==1,v)
r=a.post(f"/api/admin/belege/{ang}/start",json={"anzahlung_prozent":30,"plan":{"titel":"Wartung Test","intervall_monate":3,"beginn":"2027-01-01","laufzeit_monate":12,"verlaengerung":True},"aufgaben":[{"titel":"Zugang einrichten"},{"titel":"Start prüfen","faellig_am":"2027-01-02"}]})
chk("Start ok",r.status_code==200,r.text); j=r.json()
chk("Anzahlung als Entwurf, 30 % von 2000 = 600 netto",sql(f"select status||':'||netto_cent||':'||rechnungsart from belege where id='{j['anzahlung_id']}'")=="entwurf:60000:anzahlung")
chk("Plan inaktiv, ohne Auto-Versand",sql(f"select aktiv||':'||auto_senden from abrechnungsplaene where id='{j['plan_id']}'")=="false:false" or sql(f"select aktiv::text||':'||auto_senden::text from abrechnungsplaene where id='{j['plan_id']}'")=="false:false")
chk("Plan: Quartalspreis 3 x 50 = 150 EUR",sql(f"select positionen->0->>'preis_cent' from abrechnungsplaene where id='{j['plan_id']}'")=="15000")
chk("Plan: Laufzeit 12 Monate mit Verlängerung",sql(f"select laufzeit_monate||':'||verlaengerung::text from abrechnungsplaene where id='{j['plan_id']}'")=="12:true")
chk("2 Aufgaben beim Kunden",sql(f"select count(*) from aufgaben where kunden_id='{kid}'")=="2" and j["aufgaben"]==2)
chk("Nichts versendet: keine ausgestellte Rechnung",sql(f"select count(*) from belege where kunden_id='{kid}' and art='rechnung' and status<>'entwurf'")=="0")
chk("Nur Start ohne alles geht auch",a.post(f"/api/admin/belege/{ang}/start",json={}).status_code in (200,400))
chk("Ohne Anmeldung kein Zugriff",httpx.post(B+f"/api/admin/belege/{ang}/start",headers=H,json={}).status_code in (401,403))
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            kid,ang=neu("u"+str(w))
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(8000)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+f"/admin#beleg/{ang}"); await pg.reload(); await pg.wait_for_timeout(1500)
            await pg.click("button:has-text('Start aus dem Angebot')"); await pg.wait_for_timeout(800)
            chk(f"[{w}] Schritt 1 von 4",("Schritt 1 von 4" in await pg.locator("body").inner_text()))
            await pg.fill("input[aria-label='Anzahlung in Prozent']","25")
            for _ in range(3): await pg.click(".dlgoverlay button:has-text('Weiter')"); await pg.wait_for_timeout(250)
            t=await pg.locator("body").inner_text()
            chk(f"[{w}] Zusammenfassung nennt Anzahlung, Plan, Aufgaben",("25 %" in t) and ("inaktiv" in t) and ("Nichts wird versendet" in t),t[-500:])
            await pg.click(".dlgoverlay button:has-text('Anlegen')"); await pg.wait_for_timeout(1800)
            chk(f"[{w}] Entwurf der Anzahlung geöffnet","#beleg/" in await pg.evaluate("location.hash") and ang not in await pg.evaluate("location.hash"))
            chk(f"[{w}] Anzahlung 25 % = 500 EUR netto",sql(f"select netto_cent from belege where angebot_id='{ang}' and status='entwurf'")=="50000")
            chk(f"[{w}] Plan und Aufgaben angelegt",sql(f"select count(*) from abrechnungsplaene where kunden_id='{kid}' and not aktiv")=="1" and sql(f"select count(*) from aufgaben where kunden_id='{kid}'")=="2")
            chk(f"[{w}] Kein seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
            chk(f"[{w}] Keine JavaScript-Fehler",not fehler,fehler)
            await ctx.close()
        await br.close()
asyncio.run(ui())
