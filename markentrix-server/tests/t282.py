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
sfx=str(int(time.time())+282)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19,"steuernummer":"","ustid":""})
def neuer_kunde(name):  # Rechnungsempfänger
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"



import os
os.makedirs("/var/tmp/shots",exist_ok=True)
kA,cA,mA=neuer_kunde("Shot")
def partner(name,rolle):
    adr=f"{name}{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} Test","email":adr,"status":"aktiv"}).json()["id"]
    sql(f"update vertriebspartner set unterrolle='{rolle}', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
    t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"}); c=httpx.Client(base_url=B,headers=H,timeout=90)
    assert c.post("/api/login",json={"email":adr,"password":"CloserPasswort2026x"}).status_code==200
    return pid,c,adr


P,cP,aP=partner("shotc","closer")
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch(); STATE={}
        for name,login in (("kunde",(mA,"InhaberPasswort1","/")),("vertrieb",(aP,"CloserPasswort2026x","/vertrieb")),("admin",("chef@test.de",open("/var/tmp/pt/adminpw").read().strip(),"/admin"))):
            ctx=await br.new_context(); pg=await ctx.new_page()
            await pg.goto(B+login[2]); await pg.fill("#e",login[0]); await pg.fill("#p",login[1]); await pg.click("#b"); await pg.wait_for_timeout(2500)
            STATE[name]=await ctx.storage_state(); await ctx.close()
        for w in (360,390,768,1280,1440):
            for name,url in (("kunde","/app"),("vertrieb","/vertrieb"),("admin","/admin#meintag")):
                ctx=await br.new_context(viewport={"width":w,"height":820},storage_state=STATE[name]); pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
                await pg.goto(B+url); await pg.wait_for_timeout(2200)
                await pg.screenshot(path=f"/var/tmp/shots/{name}_{w}.png")
                chk(f"{name}@{w}: angemeldet, kein seitliches Überlaufen, keine JS-Fehler",await pg.locator("#e").count()==0 and await pg.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1") and not errs,errs)
                await ctx.close()
        await br.close()
asyncio.run(main())
