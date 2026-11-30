"""Angebot nach Muster: drei Stufen als Vorlage, 3-Seiten-PDF, Platzhalter-Sperre, AGB-Pflicht (ohne AGB kein Versand), AGB-Version im Angebot, Kopie, Rechnung nur aus Einmalpositionen."""
import httpx, time, re, email, subprocess, asyncio, os
from email.header import decode_header, make_header
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:700])
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def betreff(m): return str(make_header(decode_header(m["Subject"] or "")))
def anhaenge(m): return [p.get_filename() for p in m.walk() if p.get_filename()]
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -h /var/tmp/pgtest -p 54329 markentrix -At -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def fill(o):
    if isinstance(o,str): return re.sub(r"⟦([^⟧]*)⟧","Testwert",o)
    if isinstance(o,list): return [fill(x) for x in o]
    if isinstance(o,dict): return {k:fill(v) for k,v in o.items()}
    return o
def seiten_zahl(pdf): return len(re.findall(rb"/Type\s*/Page[^s]",pdf))
def text(pdf):
    open("/var/tmp/pt/t172.pdf","wb").write(pdf); return subprocess.run(["pdftotext","-layout","/var/tmp/pt/t172.pdf","-"],capture_output=True,text=True).stdout
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":PW})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Heinrich-Hüdig-Str. 1","plz":"29227","ort":"Celle","telefon":"0176 20370429","email":"info@markentrix.de","steuernummer":"12/345/67890","kleinunternehmer":False,"mwst_satz":19})
sfx=str(int(time.time()))
# ---- Vorlagen
r=a.get("/api/admin/belege/vorlagen/angebot"); chk("Vorlagen: drei Stufen",[s["key"] for s in r.json()["stufen"]]==["auftritt","anfragen","erreichbar"],r.text)
V={k:a.get("/api/admin/belege/vorlagen/angebot",params={"key":k}).json() for k in ("auftritt","anfragen","erreichbar")}
def netto(v): return sum(round(p["menge"]*p["preis_cent"]) for p in v["positionen"] if not p.get("monatlich"))
def mon(v): return sum(p["preis_cent"] for p in v["positionen"] if p.get("monatlich"))
chk("Vorlagen: Preise wie im Muster (4.490 / 5.490 / 6.480 einmalig)",[netto(V[k]) for k in V]==[449000,549000,648000],[netto(V[k]) for k in V])
chk("Vorlagen: Monatspreise 89 / 549 / 899",[mon(V[k]) for k in V]==[8900,54900,89900])
chk("Vorlagen: Platzhalter drin",all("⟦" in str(V[k]) for k in V))
chk("Vorlage unbekannt: 404",a.get("/api/admin/belege/vorlagen/angebot",params={"key":"x"}).status_code==404)
# ---- Lead-Angebot nach Muster
lid=a.post("/api/admin/leads",json={"firma":"Tischlerei Muster "+sfx,"ansprechpartner":"Max Mustermann","telefon":"05141 7"+sfx[-6:],"email":f"t{sfx}@s.de","trotzdem":True}).json()["id"]
def lead_angebot(v,gefuellt=True):
    d=fill(v) if gefuellt else v
    return a.post(f"/api/admin/leads/{lid}/angebote",json={"betreff":d["betreff"],"einleitung":d["einleitung"],"schluss":d["schluss"],"positionen":d["positionen"],"seiten":d["seiten"]})
r=lead_angebot(V["anfragen"],False); chk("Entwurf mit Platzhaltern lässt sich speichern",r.status_code==200,r.text); bid0=r.json()["id"]
sql("update agb_versionen set aktiv=false")
r=a.post(f"/api/admin/leads/{lid}/angebote/{bid0}/senden",json={"an":f"t{sfx}@s.de"}); chk("Platzhalter offen: Versand gesperrt (400, nennt den Platzhalter)",r.status_code==400 and "Platzhalter" in r.text,r.text)
r=lead_angebot(V["anfragen"]); bid=r.json()["id"]; chk("Ausgefülltes Angebot gespeichert, Netto 5.490 €",r.json()["netto_cent"]==549000,r.text)
r=a.post(f"/api/admin/leads/{lid}/angebote/{bid}/senden",json={"an":f"t{sfx}@s.de"}); chk("Ohne AGB: Versand gesperrt (409)",r.status_code==409 and "AGB" in r.text,r.text)
chk("Ohne AGB: Angebot bleibt Entwurf",sql(f"select status from belege where id='{bid}'")=="entwurf")
PDF=b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
import base64
r=a.post("/api/admin/agb",json={"version":"Stand 11/2026","datei_base64":base64.b64encode(PDF).decode(),"datei_name":"AGB.pdf","mitsenden":False,"login_pflicht":False}); chk("AGB hochgeladen",r.status_code==200,r.text)
r=a.post(f"/api/admin/leads/{lid}/angebote/{bid}/senden",json={"an":f"t{sfx}@s.de"}); chk("AGB nicht zum Mitsenden freigegeben: Versand gesperrt (409)",r.status_code==409 and "Mitsenden" in r.text or "mitsenden" in r.text.lower(),r.text)
vid=sql("select id from agb_versionen where aktiv")
a.put(f"/api/admin/agb/{vid}",json={"mitsenden":True})
n0=len(mails())
r=a.post(f"/api/admin/leads/{lid}/angebote/{bid}/senden",json={"an":f"t{sfx}@s.de"}); chk("Mit aktiver AGB: Versand klappt",r.status_code==200 and r.json().get("gesendet"),r.text)
time.sleep(1.5); m=[x for x in mails()[n0:] if f"t{sfx}@s.de" in str(x["To"])]
chk("Mail enthält die AGB als Anhang",bool(m) and any((n or "").lower().startswith("agb") for n in anhaenge(m[-1])),[anhaenge(x) for x in m])
chk("AGB-Version beim Angebot festgehalten",sql(f"select agb_version from belege where id='{bid}'")=="Stand 11/2026")
pdf=a.get(f"/api/admin/leads/{lid}/angebote/{bid}/pdf").content; t=text(pdf)
chk("PDF: genau drei Seiten",seiten_zahl(pdf)==3,seiten_zahl(pdf))
for s in ("Festpreis einmalig, netto","5.490,00 €","− 490,00 €","6.533,10 €","549,00 €","653,31 €","2.745,00 €","12.078,00 €","Wenn Sie anders einsteigen möchten","MEINE EMPFEHLUNG","So läuft es ab","Bedingungen","So nehmen Sie an","Version: Stand 11/2026","Angebot AN-"):
    chk(f"PDF enthält „{s}“",s in t,t[:200] if s=="Angebot AN-" else "")
chk("PDF: Anzahlung und Abnahme je 50 %",t.count("2.745,00 €")>=2)
chk("PDF: keine Platzhalter-Klammern",not re.search("[⟦⟧]",t))
# ---- Kunden-Angebot
kid=a.post("/api/admin/kunden",json={"firma":"Muster Kunde "+sfx,"ansprechpartner":"Tina Test","email":f"k{sfx}@s.de","telefon":"0511 1","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
d=V["erreichbar"]
r=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"angebot","betreff":d["betreff"],"einleitung":d["einleitung"],"positionen":d["positionen"],"seiten":d["seiten"]}); kb=r.json()["id"]
r=a.post(f"/api/admin/belege/{kb}/ausstellen",json={}); chk("Kunden-Angebot mit Platzhaltern: Ausstellen gesperrt",r.status_code==400 and "Platzhalter" in r.text,r.text)
d=fill(V["erreichbar"]); r=a.put(f"/api/admin/belege/{kb}",json={"betreff":d["betreff"],"einleitung":d["einleitung"],"positionen":d["positionen"],"seiten":d["seiten"]}); chk("Angebot ausgefüllt gespeichert",r.status_code==200,r.text)
sql("update agb_versionen set aktiv=false")
r=a.post(f"/api/admin/belege/{kb}/ausstellen",json={}); chk("Kunden-Angebot ohne AGB: Ausstellen gesperrt (409)",r.status_code==409,r.text)
sql(f"update agb_versionen set aktiv=true where id='{vid}'")
r=a.post(f"/api/admin/belege/{kb}/ausstellen",json={}); chk("Kunden-Angebot ausgestellt",r.status_code==200,r.text)
pdf=a.get(f"/api/admin/belege/{kb}/pdf").content; t=text(pdf)
chk("Kunden-Angebot (Immer erreichbar): drei bis vier Seiten, 6.480 € und 899 €",seiten_zahl(pdf) in (3,4) and "6.480,00 €" in t and "899,00 €" in t,seiten_zahl(pdf))
n0=len(mails()); r=a.post(f"/api/admin/belege/{kb}/senden"); time.sleep(1.5)
m=[x for x in mails()[n0:] if f"k{sfx}@s.de" in str(x["To"])]
chk("Kunden-Angebot per Mail mit AGB-Anhang",r.status_code==200 and bool(m) and any((n or "").lower().startswith("agb") for n in anhaenge(m[-1])),r.text)
# ---- Kopie: Platzhalter statt Daten des früheren Kunden
r=a.post(f"/api/admin/belege/{kb}/kopie",json={"kunden_id":kid}); kk=r.json()["id"]; det=a.get(f"/api/admin/belege/{kk}").json()["beleg"]
chk("Kopie: Befunde wieder Platzhalter",all("⟦" in x for x in det["angebot_inhalt"]["befunde"]) and "⟦" in det["einleitung"],det["angebot_inhalt"]["befunde"])
chk("Kopie: Preise und Stufen bleiben",det["netto_cent"]==648000 and len(det["angebot_inhalt"]["stufen"])==3)
chk("Kopie lässt sich nicht ausstellen, solange Platzhalter offen sind",a.post(f"/api/admin/belege/{kk}/ausstellen",json={}).status_code==400)
# ---- Rechnung nur aus Einmalpositionen
a.post(f"/api/admin/belege/{kb}/angebot-status",json={"status":"angenommen"})
r=a.post(f"/api/admin/belege/{kb}/rechnung"); chk("Rechnung aus Angebot",r.status_code==200,r.text)
re_=a.get(f"/api/admin/belege/{r.json()['id']}").json()["beleg"]
chk("Rechnung enthält nur die Einmalpositionen (Netto 6.480 €, keine Monatsposition)",re_["netto_cent"]==648000 and not any(p.get("monatlich") for p in re_["positionen"]),re_["netto_cent"])
# ---- einfaches Angebot ohne Seiten bleibt wie bisher
r=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"angebot","betreff":"Einfach","einleitung":"Hallo","positionen":[{"text":"Pauschale","menge":1,"preis_cent":10000}]}); eb=r.json()["id"]
chk("Einfaches Angebot: keine Seiteninhalte gespeichert",sql(f"select angebot_inhalt is null from belege where id='{eb}'")=="t")
a.post(f"/api/admin/belege/{eb}/ausstellen",json={}); t=text(a.get(f"/api/admin/belege/{eb}/pdf").content)
chk("Einfaches Angebot: altes Layout mit Bedingungs-Hinweis",("Es gelten die AGB" in t) and "Pauschale" in t)
# ---- Browser: Vorlage laden, Platzhalter-Zähler
async def ui():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True); pg=await ctx.new_page(); errs=[]
        pg.on("pageerror",lambda e:errs.append(str(e))); pg.on("dialog",lambda d: asyncio.ensure_future(d.accept()))
        await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        await pg.goto(B+f"/admin#neubeleg/{kid}/angebot"); await pg.wait_for_selector("#angebotseiten",timeout=8000)
        await pg.select_option("#angebotseiten select","anfragen"); await pg.wait_for_timeout(900)
        hin=await pg.locator("#angebotseiten [role=status]").inner_text(); chk("Vorlage laden: Platzhalter-Zähler zeigt offene Stellen",bool(re.search(r"Noch \d+ Platzhalter",hin)),hin)
        chk("Vorlage laden: Positionen eingetragen (8)",await pg.locator("input[placeholder='Beschreibung']").count()==8,await pg.locator("input[placeholder='Beschreibung']").count())
        chk("Vorlage laden: Beschreibung je Position sichtbar",await pg.locator("textarea[aria-label='Beschreibung der Position']").count()==8)
        chk("Kein seitliches Überlaufen am Handy",await pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
        await pg.click("text=Entwurf speichern"); await pg.wait_for_timeout(1200)
        await pg.evaluate("()=>document.querySelectorAll('textarea,input').forEach(x=>{x.value=x.value.replace(/⟦([^⟧]*)⟧/g,'Wert'); x.dispatchEvent(new Event('input'))})")
        await pg.locator("input[placeholder='z. B. Website-Paket']").fill("Angebot Test")
        hin=await pg.locator("#angebotseiten [role=status]").inner_text(); chk("Nach dem Ausfüllen: keine offenen Platzhalter",hin.startswith("Keine offenen"),hin)
        chk("keine JS-Fehler",not errs,errs); await br.close()
asyncio.run(ui())
# ---- Rechnung: Pflichtangaben § 14 UStG
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Heinrich-Hüdig-Str. 1","plz":"29227","ort":"Celle","email":"info@markentrix.de","steuernummer":"12/345/67890","kleinunternehmer":False,"mwst_satz":19})
k2=a.post("/api/admin/kunden",json={"firma":"Ohne Anschrift "+sfx,"ansprechpartner":"Paul Probe","email":f"p{sfx}@s.de","telefon":"0511 2","paket_code":"KI_ONE"}).json()["id"]
rb=a.post(f"/api/admin/kunden/{k2}/belege",json={"art":"rechnung","positionen":[{"text":"Leistung","menge":1,"preis_cent":10000}]}).json()["id"]
r=a.post(f"/api/admin/belege/{rb}/ausstellen",json={}); chk("Rechnung ohne Kundenanschrift blockiert, nennt Anschrift",r.status_code==400 and "Anschrift des Kunden" in r.text,r.text)
sql(f"update kunden set strasse='Weg 2', plz='29221', ort='Celle' where id='{k2}'")
r=a.post(f"/api/admin/belege/{rb}/ausstellen",json={}); chk("Rechnung mit vollständigen Angaben ausgestellt",r.status_code==200,r.text)
chk("Leistungsdatum automatisch gesetzt",sql(f"select leistungszeitraum from belege where id='{rb}'")=="entspricht dem Rechnungsdatum")
t=text(a.get(f"/api/admin/belege/{rb}/pdf").content); chk("Rechnungs-PDF: Steuernummer, Leistungsdatum, Anschrift",all(x in t for x in ("12/345/67890","Leistungsdatum","Weg 2","29221 Celle","19 %")),t[:300])
