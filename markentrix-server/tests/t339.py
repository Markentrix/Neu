"""Nachprüfung 2, Befund 8: Shop-Bestellungen mit Rechnung, Altbestand und Stornobeleg in sieben Ansichten (Browser-Emulation in Chromium, KEINE echten Geräte): kein seitliches Scrollen, axe, Touch-Ziele, Tastatur."""
import asyncio, os, httpx, time, re, email, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain":
            if str(p.get("Content-Transfer-Encoding","")).lower()=="8bit": return p.get_payload()     # kurze Zeilen gehen unkodiert (8bit) raus
            return p.get_payload(decode=True).decode("utf8","replace")
def mail_an(adr, enthaelt=""):
    time.sleep(1.2)
    return [m for m in mails() if adr in str(m["To"]) and enthaelt in str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))) + text(m)]
def token(adr):
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m))
            if g: return g.group(1)
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+3390)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"
import datetime, json
sfx2=sfx
kA,cA,mA=neuer_kunde("Shopea"); kB,cB,mB=neuer_kunde("Shopeb")
dom=f"se{sfx}.de"
sql(f"INSERT INTO websites (kunden_id, domain, art, status) VALUES ('{kA}','{dom}','live','live')")
W=httpx.Client(base_url=B,headers={"Host":dom})
S="/api/kunde/shop"; R=S+"/rabattcodes"
HK={"Origin":"https://"+dom,"User-Agent":"Mozilla/5.0 Test","Content-Type":"application/json"}
def pub(body): return W.post("/siteapi/api/anfrage",headers=HK,content=json.dumps(body).encode())
def pr(body,h=None): return W.post("/siteapi/api/rabatt/pruefen",headers=h or HK,content=json.dumps(body).encode())
cA.put("/api/kunde/website-dienste/mail",json={"aktiv":True,"empfaenger":f"chef@{dom}","betreff":"Neue Anfrage","name":"Shop A"})
cA.put("/api/kunde/website-dienste/paypal",json={"aktiv":True,"waehrung":"EUR","me_link":"https://paypal.me/shopea"})
sql(f"insert into kunden_module (kunden_id,modul_code,aktiv) values ('{kA}','shop',true) on conflict (kunden_id,modul_code) do update set aktiv=true")
chk("Ohne Modul: Rabattcodes gesperrt",cB.post(R,json={"code":"ABC10","art":"prozent","wert":10}).status_code==403)
cA.put(S+"/einstellungen",json={"aktiv":True,"ref_praefix":"SE","versand_pauschale":4.9,"versandfrei_ab":49,"abholung":True})
cA.post(S+"/farben",json={"name":"Orange","hex":"#e07a2a"})
r=cA.post(S+"/produkte",json={"name":"Kürbis-Trio","preis":2.79,"farben":["orange"],"aktiv":True}); chk("Artikel",r.status_code==200,r.text)
POS=lambda **kw:{**{"id":"kuerbis-trio","name":"Kürbis-Trio","farbe":"orange","text":"","menge":2,"einzelpreis":2.79},**kw}
BE=lambda **kw:{**{"typ":"bestellung","name":"Max Muster","email":f"max{sfx}@besucher.de","telefon":"","einwilligung":"ja","agb":"ja","website":"","lieferart":"versand","adresse":{"strasse":"Musterweg 1","plz":"29227","ort":"Celle","land":"DE"},"zahlungsart":"paypal","positionen":[POS()],"zwischensumme":5.58,"versand":4.90,"summe":10.48,"anmerkung":""},**kw}
AXE=open("/var/tmp/axe/node_modules/axe-core/axe.min.js").read()
cA.put(S+"/einstellungen",json={"aktiv":True,"ref_praefix":"SE","versand_pauschale":4.9,"versandfrei_ab":49,"abholung":True})
cA.put(S+"/rechnung-einstellungen",json={"re_aktiv":True,"re_praefix":"RE","re_steuernr":"12/345/67890","re_kleinunternehmer":False,"re_mwst":19,"re_zahlungsziel_tage":14,"re_bank":"IBAN"})
def neu(name):
    r=pub(BE(name=name,summe=5.58+4.9)); return sql(f"select id from shop_bestellungen where ref='{r.json()['ref']}'")
st=lambda b,s: cA.put(S+f"/bestellungen/{b}",json={"status":s,"sendungsnummer":"","abholtermin":"","notiz":"","mail":False})
bn=neu("Neu Rechnung"); cA.post(S+f"/bestellungen/{bn}/rechnung")
ba=neu("Alt Kunde"); cA.post(S+f"/bestellungen/{ba}/rechnung"); sql(f"update shop_bestellungen set rechnung_stand=null where id='{ba}'")
bs=neu("Storno Offen"); cA.post(S+f"/bestellungen/{bs}/rechnung"); st(bs,"storniert")
bb=neu("Storno Beleg"); cA.post(S+f"/bestellungen/{bb}/rechnung"); st(bb,"storniert"); cA.post(S+f"/bestellungen/{bb}/stornobeleg")
ANS=[(360,740,True),(390,844,True),(430,932,True),(768,1024,True),(1280,800,False),(1440,900,False),(844,390,True)]
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w,hh,touch in ANS:
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True,is_mobile=touch and w<700,has_touch=touch); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(30000)
            await pg.goto(B+"/"); await pg.fill("#e",mA); await pg.fill("#p","InhaberPasswort1"); await pg.click("#b"); await pg.wait_for_url("**/app*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/app#shop")
            try: await pg.wait_for_selector("h1:has-text('Online-Shop')")
            except Exception: print("DEBUG",(await pg.locator("body").inner_text())[:400]); raise
            await pg.wait_for_selector("summary:has-text('Storno Offen'), summary:has-text('SE-')")
            await pg.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
            await pg.wait_for_selector("button:has-text('Stornobeleg erstellen')"); await pg.wait_for_timeout(800); t=await pg.locator("body").inner_text()
            tag=f"@{w}x{hh}"
            chk(f"{tag} Altbestand-Kennzeichnung sichtbar","Altbestand, Stand nicht nachweisbar" in t)
            chk(f"{tag} Stornierte Bestellung: Rechnung, Stornobeleg erstellen und vorhandener Stornobeleg erreichbar",await pg.locator("a:has-text('Stornobeleg ST-')").count()==1 and await pg.locator("button:has-text('Stornobeleg erstellen')").count()==1)
            chk(f"{tag} kein seitliches Scrollen",await pg.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1"),await pg.evaluate("document.documentElement.scrollWidth-window.innerWidth"))
            if touch:
                klein=await pg.evaluate("[...document.querySelectorAll('details[open] .row a.btn, details[open] .row button.btn')].filter(e=>e.offsetParent&&(e.getBoundingClientRect().height<43.5)).map(e=>e.textContent.trim().slice(0,30)+':'+Math.round(e.getBoundingClientRect().height))")
                chk(f"{tag} Touch-Ziele der Belegknöpfe mindestens 44 px hoch",not klein,klein)
            await pg.evaluate(AXE); v=await pg.evaluate("axe.run(document.body,{runOnly:['wcag2a','wcag2aa']}).then(r=>r.violations.map(v=>v.id+':'+v.nodes.length+' '+v.nodes.slice(0,3).map(n=>n.target.join(' ')+' '+(n.any[0]&&n.any[0].message||'').slice(0,90)).join(' || ')))")
            chk(f"{tag} axe ohne Verstöße",not v,v)
            # Tastatur: Fokus erreicht den Knopf
            await pg.locator("button:has-text('Stornobeleg erstellen')").focus(); chk(f"{tag} Knopf per Tastatur fokussierbar",await pg.evaluate("document.activeElement.textContent.includes('Stornobeleg erstellen')"))
            if (w,hh)==(844,390):
                # Fehlerzustand: Server lehnt ab -> Meldung sichtbar, Seite bleibt bedienbar
                await pg.route("**/stornobeleg",lambda r:asyncio.ensure_future(r.fulfill(status=500,content_type="application/json",body='{"detail":"Interner Fehler. Bitte später erneut."}')))
                await pg.locator("button:has-text('Stornobeleg erstellen')").click(); await pg.wait_for_selector("text=Interner Fehler")
                chk(f"{tag} Fehlermeldung wird angezeigt, Knopf wieder bedienbar",await pg.locator("button:has-text('Stornobeleg erstellen')").is_enabled())
                await pg.unroute("**/stornobeleg")
                await pg.locator("button:has-text('Stornobeleg erstellen')").click(); await pg.wait_for_function("document.querySelectorAll('a').length&&[...document.querySelectorAll('a')].filter(a=>a.textContent.includes('Stornobeleg ST-')).length>=2")
                chk(f"{tag} Wiederholung erstellt den Beleg, danach als Link",await pg.locator("button:has-text('Stornobeleg erstellen')").count()==0)
            chk(f"{tag} keine JS-Fehler",not fehler,fehler); await ctx.close()
        await br.close()
asyncio.run(main())
