"""Kundenportal: Zahlungsstand, Bankverbindung, E-Rechnung (ZUGFeRD) auch bei Anzahlungsabzug; Handy 390 px und Desktop 1280 px."""
import httpx, time, asyncio, re, subprocess
import xml.etree.ElementTree as ET
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:700])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+9500); KPW="KundenPasswort2026xx"
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","steuernummer":"12/345/67890","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","kleinunternehmer":False,"mwst_satz":19})
def kunde(tag):
    k=a.post("/api/admin/kunden",json={"firma":f"ERe{tag} {sfx}","ansprechpartner":"Tina Teil","email":f"ere{tag}{sfx}@k.de","telefon":"0511 1","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json(); kid=k["id"]
    l=a.post(f"/api/admin/kunden/{kid}/einladung",json={"email":f"ere{tag}{sfx}@k.de","per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":l,"password":KPW})
    c=httpx.Client(base_url=B,headers=H,timeout=90); assert c.post("/api/login",json={"email":f"ere{tag}{sfx}@k.de","password":KPW}).status_code==200
    return kid,c
kid,c=kunde("a")
ang=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"angebot","betreff":"Webprojekt","positionen":[{"text":"Website","menge":1,"einheit":"","preis_cent":100000}]}).json()["id"]
a.post(f"/api/admin/belege/{ang}/ausstellen",json={}); a.post(f"/api/admin/belege/{ang}/angebot-status",json={"status":"angenommen"})
an=a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"anzahlung","prozent":50}).json()["id"]; r=a.post(f"/api/admin/belege/{an}/ausstellen",json={}); chk("Ausstellen ohne E-Rechnungs-Warnung",r.status_code==200 and "E-Rechnung" not in r.text,r.text)
a.post(f"/api/admin/belege/{an}/zahlungen",json={"betrag_cent":10000,"datum":"2026-12-01"})
sl=a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"schluss"}).json()["id"]; a.post(f"/api/admin/belege/{sl}/ausstellen",json={})
l=c.get("/api/kunde/belege").json(); x=[z for z in l if z["id"]==an][0]
chk("Liste: Art und bisher bezahlt",x["rechnungsart"]=="anzahlung" and x["bezahlt_cent"]==10000,x)
z=c.get(f"/api/kunde/belege/{an}/zahlung").json(); chk("Zahlungsstand: offen 595,00, 1 Zahlung",z["offen_cent"]==59500-10000 and len(z["zahlungen"])==1 and z["verwendungszweck"]==z["nummer"],z)
chk("Bankverbindung",z["iban"]=="DE89370400440532013000" and z["empfaenger"]=="Markentrix",z)
chk("Angebot: kein Zahlungsstand",c.get(f"/api/kunde/belege/{ang}/zahlung").status_code==404)
chk("Entwurf/fremd: 404",c.get("/api/kunde/belege/00000000-0000-0000-0000-000000000000/zahlung").status_code==404)
k2,c2=kunde("b"); chk("Fremder Kunde sieht nichts",c2.get(f"/api/kunde/belege/{an}/zahlung").status_code==404 and c2.get(f"/api/kunde/belege/{an}/xml").status_code==404)
pdf=c.get(f"/api/kunde/belege/{sl}/pdf"); chk("PDF enthält eingebettete E-Rechnung",pdf.content[:4]==b"%PDF" and b"factur-x.xml" in pdf.content)
r=c.get(f"/api/kunde/belege/{sl}/xml"); chk("XML-Download",r.status_code==200 and "xml" in r.headers["content-type"],r.status_code)
ns={"ram":"urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100","rsm":"urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"}
t=ET.fromstring(r.content)
preise=[float(e.text) for e in t.iter("{%s}ChargeAmount"%ns["ram"])]
mengen=[float(e.text) for e in t.iter("{%s}BilledQuantity"%ns["ram"])]
chk("Kein negativer Einzelpreis (EN 16931 BR-27)",min(preise)>=0 and any(m<0 for m in mengen),(preise,mengen))
zeilen=[float(e.text) for e in t.iter("{%s}LineTotalAmount"%ns["ram"])][:-1]      # das letzte ist die Summe im Kopf
netto=float(next(t.iter("{%s}TaxBasisTotalAmount"%ns["ram"])).text); brutto=float(next(t.iter("{%s}GrandTotalAmount"%ns["ram"])).text)
chk("Summen stimmen: Zeilen = netto 500,00, brutto 595,00",abs(sum(zeilen)-netto)<0.005 and abs(netto-500)<0.005 and abs(brutto-595)<0.005,(zeilen,netto,brutto))
# Storno der Schlussrechnung: ebenfalls ohne negativen Einzelpreis
st=a.post(f"/api/admin/belege/{sl}/stornieren").json()["id"]; xs=ET.fromstring(a.get(f"/api/admin/belege/{st}/xml").content)
chk("Storno-E-Rechnung ohne negativen Einzelpreis",min(float(e.text) for e in xs.iter("{%s}ChargeAmount"%ns["ram"]))>=0)
# unvollständiger Empfänger: Warnung beim Ausstellen
k3=a.post("/api/admin/kunden",json={"firma":f"Ohne Ort {sfx}","ansprechpartner":"X","email":f"oo{sfx}@k.de","telefon":"0511 1","paket_code":"KI_ONE"}).json()["id"]
rid=a.post(f"/api/admin/kunden/{k3}/belege",json={"art":"rechnung","betreff":"Test","positionen":[{"text":"X","menge":1,"einheit":"","preis_cent":1000}]}).json()["id"]
r=a.post(f"/api/admin/belege/{rid}/ausstellen",json={}); chk("Ohne Kundenanschrift lässt sich keine Rechnung ausstellen (damit jede eine E-Rechnung ist)",r.status_code==400 and "Anschrift" in r.text,r.text)
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            kid2,c3=kunde(f"u{w}")
            ang2=a.post(f"/api/admin/kunden/{kid2}/belege",json={"art":"angebot","betreff":"Web","positionen":[{"text":"Website","menge":1,"einheit":"","preis_cent":100000}]}).json()["id"]
            a.post(f"/api/admin/belege/{ang2}/ausstellen",json={}); a.post(f"/api/admin/belege/{ang2}/angebot-status",json={"status":"angenommen"})
            an2=a.post(f"/api/admin/belege/{ang2}/teilrechnung",json={"art":"anzahlung","prozent":30}).json()["id"]; a.post(f"/api/admin/belege/{an2}/ausstellen",json={})
            a.post(f"/api/admin/belege/{an2}/zahlungen",json={"betrag_cent":10000})
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(30000)
            await pg.goto(B+"/"); await pg.fill("#e",f"ereu{w}{sfx}@k.de"); await pg.fill("#p",KPW); await pg.click("#b"); await pg.wait_for_url("**/app*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/app#belege"); await pg.reload(); await pg.wait_for_selector("text=Anzahlungsrechnung",timeout=30000)
            t=await pg.locator("body").inner_text(); chk(f"[{w}] Liste zeigt Anzahlungsrechnung mit offenem Rest",("Anzahlungsrechnung" in t) and ("offen" in t),t[-500:])
            await pg.click("button:has-text('Zahlen')"); await pg.wait_for_selector("text=Verwendungszweck",timeout=30000)
            t=await pg.locator("body").inner_text(); chk(f"[{w}] Dialog: IBAN, Verwendungszweck, bisher gezahlt",("DE89 3704" in t.replace("DE89370400440532013000","DE89 3704") or "DE89370400440532013000" in t) and "Verwendungszweck" in t and "bisher gezahlt" in t,t[-600:])
            chk(f"[{w}] E-Rechnung-Link vorhanden",await pg.locator("a:has-text('E-Rechnung (XML)')").count()==1)
            ueber=await pg.evaluate("document.documentElement.scrollWidth-window.innerWidth"); chk(f"[{w}] Kein seitliches Überlaufen",ueber<=1,ueber)
            chk(f"[{w}] Keine JavaScript-Fehler",not fehler,fehler)
            await ctx.close()
        await br.close()
asyncio.run(ui())
