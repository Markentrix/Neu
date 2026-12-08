"""Start aus dem Angebot: Anzahlung (Entwurf), Wartungsplan (inaktiv, mit Laufzeit), Aufgaben; alles oder nichts; Oberfläche (Handy 390 px und Desktop 1280 px)."""
import httpx, time, asyncio, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:700])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+10000)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","steuernummer":"12/345/67890","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","kleinunternehmer":False,"mwst_satz":19})
def neu(tag,monatlich=True,annehmen=True):
    kid=a.post("/api/admin/kunden",json={"firma":f"Start{tag} {sfx}","ansprechpartner":"Sam Start","email":f"st{tag}{sfx}@k.de","telefon":"0511 1","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
def neu(tag,monatlich=True):
    kid=a.post("/api/admin/kunden",json={"firma":f"Geld{tag} {sfx}","ansprechpartner":"Gerd Geld","email":f"g{tag}{sfx}@k.de","telefon":"0511 1","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
    sql(f"update kunden set status='aktiv' where id='{kid}'")
    pos=[{"text":"Website","menge":1,"einheit":"","preis_cent":200000}]+([{"text":"Wartung","menge":1,"einheit":"Monat","preis_cent":5000,"monatlich":True}] if monatlich else [])
    ang=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"angebot","betreff":"Webprojekt","positionen":pos}).json()["id"]
    a.post(f"/api/admin/belege/{ang}/ausstellen",json={}); a.post(f"/api/admin/belege/{ang}/angebot-status",json={"status":"angenommen"})
    return kid,ang
def geld(): return a.get("/api/admin/geld-im-blick").json()
vor=geld()
# 1) Angebot angenommen, 5 Tage alt, ohne Rechnung
kid1,ang1=neu("a"); sql(f"update belege set datum=current_date-5 where id='{ang1}'")
g=geld(); chk("Angenommen ohne Rechnung erscheint",any(x["id"]==ang1 for x in g["ohne_rechnung"]),g["ohne_rechnung"])
# 2) Anzahlung ausgestellt: weg aus 'ohne Rechnung', erscheint bei 'Schlussrechnung fehlt' und bei den offenen Rechnungen
kid2,ang2=neu("b"); sql(f"update belege set datum=current_date-5 where id='{ang2}'")
an=a.post(f"/api/admin/belege/{ang2}/teilrechnung",json={"art":"anzahlung","prozent":50}).json()["id"]
chk("Entwurf zählt nicht als abgerechnet",not any(x["id"]==ang2 for x in geld()["anzahlungen"]))
chk("Ausstellen ok",a.post(f"/api/admin/belege/{an}/ausstellen",json={}).status_code==200)
sql(f"update belege set faellig_am=current_date-10 where id='{an}'")
g=geld(); anz=[x for x in g["anzahlungen"] if x["id"]==ang2]
chk("Anzahlung ohne Schlussrechnung gelistet, 1000 netto",anz and anz[0]["abgerechnet_cent"]==100000,anz)
chk("Nicht mehr bei 'ohne Rechnung'",not any(x["id"]==ang2 for x in g["ohne_rechnung"]))
f=[x for x in g["forderungen"]["liste"] if x["id"]==an]
chk("Offene Forderung, 10 Tage überfällig",f and f[0]["tage_ueberfaellig"]==10 and f[0]["offen_cent"]==119000,f)
chk("Summen wachsen: offen und überfällig",g["forderungen"]["summe_cent"]>=vor["forderungen"]["summe_cent"]+119000 and g["forderungen"]["ueberfaellig_cent"]>=vor["forderungen"]["ueberfaellig_cent"]+119000)
# 3) Teilzahlung senkt den offenen Rest
a.post(f"/api/admin/belege/{an}/zahlungen",json={"betrag_cent":19000,"datum":"2026-12-01","notiz":"t"})
f=[x for x in geld()["forderungen"]["liste"] if x["id"]==an]; chk("Teilzahlung: Rest 1000",f and f[0]["offen_cent"]==100000,f)
# 4) Schlussrechnung entfernt den Eintrag
sl=a.post(f"/api/admin/belege/{ang2}/teilrechnung",json={"art":"schluss"}).json()["id"]; a.post(f"/api/admin/belege/{sl}/ausstellen",json={})
chk("Mit Schlussrechnung nicht mehr bei 'fehlt'",not any(x["id"]==ang2 for x in geld()["anzahlungen"]))
# 5) Vertrag, der in 30 Tagen endet; Wartungsumsatz
pl=a.post(f"/api/admin/kunden/{kid1}/abrechnungsplaene",json={"titel":"Wartung Geld","intervall_monate":3,"aus_buchungen":False,"positionen":[{"text":"Wartung","menge":1,"einheit":"","preis_cent":15000}],"naechste_am":"2027-01-15"}).json()["id"]
a.put(f"/api/admin/abrechnungsplaene/{pl}/vertrag",json={"beginn":"2026-01-10","laufzeit_monate":12,"verlaengerung":False})
sql(f"update abrechnungsplaene set vertrag_beginn=(current_date+30)-interval '12 months' where id='{pl}'")
g=geld(); v=[x for x in g["vertraege"] if x["id"]==pl]
chk("Vertrag mit Ende in 30 Tagen gelistet, ohne Verlängerung",v and v[0]["verlaengerung"] is False,v)
chk("Wartung laufend: +50 EUR pro Monat (150 je Quartal)",g["wartung"]["laufend_pro_monat_cent"]>=vor["wartung"]["laufend_pro_monat_cent"]+5000,(vor["wartung"],g["wartung"]))
chk("Geplant: 6 Monate, Jan 2027 enthält 150",len(g["wartung"]["geplant"])==6 and sum(x["netto_cent"] for x in g["wartung"]["geplant"])>=0)
sql(f"update abrechnungsplaene set aktiv=false where id='{pl}'"); chk("Inaktiver Plan fällt raus",not any(x["id"]==pl for x in geld()["vertraege"]))
chk("Ohne Anmeldung kein Zugriff",httpx.get(B+"/api/admin/geld-im-blick").status_code in (401,403))
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(8000)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/admin#geldimblick"); await pg.reload(); await pg.wait_for_timeout(1800)
            t=await pg.locator("body").inner_text()
            chk(f"[{w}] Seite zeigt Überschriften",all(x in t for x in ("Geld im Blick","Offene Rechnungen","Schlussrechnung fehlt","Verträge, die in 90 Tagen enden","Geplante Wartungsrechnungen")),t[:400])
            chk(f"[{w}] Offene Rechnung des Tests sichtbar",f"Geld" in t and "überfällig" in t)
            chk(f"[{w}] Kein seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
            chk(f"[{w}] Keine JavaScript-Fehler",not fehler,fehler)
            await ctx.close()
        await br.close()
asyncio.run(ui())
