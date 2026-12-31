import asyncio, httpx, time, re, email, subprocess, os, sys, json
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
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
sfx=str(int(time.time())+278)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19,"steuernummer":"","ustid":""})
def neuer_kunde(name):  # Rechnungsempfänger
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"


kA,cA,mA=neuer_kunde("Rechn")
r=a.post(f"/api/admin/kunden/{kA}/belege",json={"art":"rechnung","betreff":"Webdesign","positionen":[{"text":"Website","menge":1,"preis_cent":50000,"einheit":"Stk"}]}); chk("Rechnungsentwurf angelegt",r.status_code in (200,201),r.text); bid=r.json()["id"]
r=a.post(f"/api/admin/belege/{bid}/ausstellen"); chk("API: ohne Steuernummer blockiert",r.status_code==400 and "Steuernummer" in r.text,r.text)
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch(); ctx=await br.new_context(viewport={"width":1280,"height":800}); pg=await ctx.new_page()
        native=[]
        async def d(x): native.append(x.message); await x.accept()
        pg.on("dialog",lambda x:asyncio.ensure_future(d(x)))
        await pg.goto(B+"/admin"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",open("/var/tmp/pt/adminpw").read().strip()); await pg.click("#b"); await pg.wait_for_timeout(1500)
        await pg.goto(B+f"/admin#beleg/{bid}"); await pg.wait_for_selector("button:text-is('Ausstellen')",timeout=8000)
        await pg.locator("button:text-is('Ausstellen')").click()
        await pg.wait_for_selector(".dlg [data-bestaetigen=ja]",timeout=8000); t1=await pg.locator(".dlg").inner_text(); await pg.locator(".dlg [data-bestaetigen=ja]").click()
        await pg.wait_for_selector(".dlg:has-text('§ 14 UStG')",timeout=8000); t2=await pg.locator(".dlg").inner_text()
        chk("Oberfläche: Rückfragen sind Dialoge, keine Browserfenster",len(native)==0,native)
        await pg.locator(".dlg [data-bestaetigen=ja]").click(); await pg.wait_for_selector("text=Ausgestellt als",timeout=8000)
        chk("Oberfläche: zweite Rückfrage nennt § 14 UStG und die Berichtigung","§ 14 UStG" in t2 and "berichtig" in t2 and "ausstellen" in t1,[t1,t2])
        chk("Oberfläche: Rechnung ausgestellt mit Warnhinweis",await pg.locator("text=Achtung").count()>=1)
        chk("Rechnung hat jetzt eine Nummer",sql(f"select status from belege where id='{bid}'")=="gestellt")
        await br.close()
asyncio.run(main())
