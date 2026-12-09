"""Vertriebler: Handelsvertretervertrag anfordern (Admin bekommt Aufgabe und Mail) und Bankverbindung selbst eintragen (IBAN geprüft, verschlüsselt, nur gekürzt sichtbar, Abruf protokolliert)."""
import httpx, time, asyncio, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+4900)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"bk{sfx}@v.de"
pid=a.post("/api/admin/vertrieb/partner",json={"name":f"Bank Test {sfx}","email":adr,"status":"aktiv"}).json()["id"]
tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"BankPasswort2026xx"})
v=httpx.Client(base_url=B,headers=H,timeout=90); assert v.post("/api/login",json={"email":adr,"password":"BankPasswort2026xx"}).status_code==200
sql(f"update vertriebspartner set spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
import email
def mails():
    try: return [x for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
GUELTIG="DE89 3704 0044 0532 0130 00"
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); res={}
        for w in (1280,390):
            ctx=await br.new_context(viewport={"width":w,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","BankPasswort2026xx"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/vertrieb#vertrag"); await pg.reload(); await pg.wait_for_selector("h2:has-text('Dein Handelsvertretervertrag')",timeout=10000)
            if w==1280:
                chk("Vertrag fehlt: klare Meldung mit Knopf „Vertrag anfordern“",await pg.locator("button:has-text('Vertrag anfordern')").count()==1)
                await pg.click("button:has-text('Vertrag anfordern')"); await pg.wait_for_selector("text=angefordert",timeout=8000)
                chk("Nach dem Anfordern steht das Datum da",await pg.locator("text=Du hast den Vertrag am").count()==1)
            else:
                chk("Bereits angefordert: kein zweiter Knopf",await pg.locator("button:has-text('Vertrag anfordern')").count()==0 and await pg.locator("text=Du hast den Vertrag am").count()==1)
            chk(f"Kein seitliches Überlaufen Vertrag ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            await pg.goto(B+"/vertrieb#konto"); await pg.reload(); await pg.wait_for_selector("h2:has-text('Bankverbindung für die Provision')",timeout=10000)
            if w==1280:
                chk("Konto: Bankverbindung fehlt noch",await pg.locator(".pill:has-text('fehlt noch')").count()==1)
                await pg.fill("input[aria-label=Kontoinhaber]","Max Muster"); await pg.fill("input[aria-label=IBAN]","DE89 3704 0044 0532 0130 01"); await pg.click(".card:has(h2:has-text('Bankverbindung')) button:text-is('Speichern')")
                await pg.wait_for_selector("text=Prüfziffer",timeout=8000); chk("Falsche IBAN wird im Formular abgelehnt",True)
                await pg.fill("input[aria-label=IBAN]",GUELTIG); await pg.click(".card:has(h2:has-text('Bankverbindung')) button:text-is('Speichern')")
                await pg.wait_for_selector("text=IBAN endet auf 3000",timeout=10000); chk("Gültige IBAN gespeichert, nur Ende sichtbar",await pg.locator("text=370400440532").count()==0)
            else:
                chk("Bankverbindung bleibt sichtbar hinterlegt",await pg.locator(".pill:has-text('hinterlegt')").count()==1)
            chk(f"Kein seitliches Überlaufen Konto ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            chk(f"Keine JavaScript-Fehler ({w}px)",not fe,fe)
            await ctx.close()
        await br.close()
asyncio.run(ui())
# --- API
r=v.get("/api/vertrieb/vertrag").json(); chk("Vertrag: angefordert, noch kein Dokument",r["dokumente"]==[] and r["angefordert_am"] and r["erforderlich"],r)
chk("Zweites Anfordern: kein Doppel",v.post("/api/vertrieb/vertrag/anfordern").json().get("schon") is True)
chk("Aufgabe für den Admin genau einmal",sql(f"select count(*) from aufgaben where auto_schluessel='vertrag-angefordert-{pid}'")=="1")
time.sleep(1.5); chk("Mail an den Admin",any(f"Vertrag angefordert: Bank Test {sfx}" in x for x in mails()))
bk=v.get("/api/vertrieb/bankverbindung").json(); chk("Bankverbindung: hinterlegt, nur Ende",bk["hinterlegt"] and bk["iban_ende"]=="3000" and "37040044" not in str(bk),bk)
chk("IBAN liegt nicht im Klartext in der Datenbank",sql(f"select count(*) from vertriebspartner where id='{pid}' and iban_enc is not null and iban_enc not like '%3704%' and iban_enc not like '%DE89%'")=="1")
chk("Haken „hinterlegt“ setzt sich von allein",sql(f"select iban_hinterlegt from vertriebspartner where id='{pid}'")=="t")
e=v.get("/api/vertrieb/einarbeitung").json()["punkte"]; chk("Einarbeitung: Bankverbindung erledigt",[x for x in e if x["code"]=="iban"][0]["erledigt"],e)
for schlecht,warum in (("DE89370400440532013001","Prüfziffer"),("DE8937040044053201300","Länge"),("XX1234","Format"),("ABC","Format"),("<script>","Format"),("US64SVBKUS6S3300958879","Land")):
    chk(f"Ungültige IBAN abgelehnt: {warum}",v.put("/api/vertrieb/bankverbindung",json={"kontoinhaber":"Max Muster","iban":schlecht}).status_code==422,schlecht)
chk("Ohne Kontoinhaber 422",v.put("/api/vertrieb/bankverbindung",json={"kontoinhaber":"","iban":GUELTIG}).status_code==422)
ad=a.get(f"/api/admin/vertrieb/partner/{pid}/bankverbindung").json(); chk("Admin sieht nur gekürzt",ad["hinterlegt"] and ad["iban_ende"]=="3000" and "37040044" not in str(ad),ad)
r=a.post(f"/api/admin/vertrieb/partner/{pid}/bankverbindung/anzeigen").json(); chk("Admin kann volle IBAN abrufen",r["iban"]==GUELTIG and r["kontoinhaber"]=="Max Muster",r)
chk("Abruf steht im Protokoll",sql("select count(*) from audit_log where aktion='bankverbindung_eingesehen'")!="0")
chk("Vertriebler kommt nicht an die Admin-Schnittstelle",v.post(f"/api/admin/vertrieb/partner/{pid}/bankverbindung/anzeigen").status_code in (401,403))
chk("Ohne Anmeldung nichts",httpx.get(B+"/api/vertrieb/bankverbindung",headers=H).status_code in (401,403))
chk("Löschen klappt",v.delete("/api/vertrieb/bankverbindung").status_code==200 and not v.get("/api/vertrieb/bankverbindung").json()["hinterlegt"] and sql(f"select iban_hinterlegt from vertriebspartner where id='{pid}'")=="f")
sql(f"update vertriebspartner set vereinbarung_am=current_date where id='{pid}'")
chk("Nach bestätigtem Vertrag kein Anfordern mehr (409)",v.post("/api/vertrieb/vertrag/anfordern").status_code==409)
