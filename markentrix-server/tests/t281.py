"""Vertriebsmenue je Rolle. (Alt: Closer-Neuverteilung (Ablehnen, keine Reaktion, Abwesenheit), Termine nach Abwesenheit, Kunde war nicht da, Abschluss melden, Meldung 10 Minuten vorher, Leadliste, Oberfläche."""
import httpx, time, subprocess, asyncio, os, sys, email, email.header
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}; TZ=ZoneInfo("Europe/Berlin")
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def betreff(m): return "".join(t.decode(c or "utf8") if isinstance(t,bytes) else t for t,c in email.header.decode_header(m["Subject"] or ""))
def an(m,adr): return adr in str(m["To"])
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
    return ""
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+5601)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
E={"aktiv":True,"dauer":30,"tage":14,"von":"09:00","bis":"17:00","wochentage":[1,2,3,4,5,6,7],"vorlauf_std":0,"ort":"Telefon","erlaubte_seiten":"markentrix.de, www.markentrix.de"}
assert a.put("/api/admin/einstellungen/buchung",json=E).status_code==200
def partner(name,rolle):
    adr=f"{name}{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} Test","email":adr,"status":"aktiv"}).json()["id"]
    sql(f"update vertriebspartner set unterrolle='{rolle}', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
    t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"}); c=httpx.Client(base_url=B,headers=H,timeout=90)
    assert c.post("/api/login",json={"email":adr,"password":"CloserPasswort2026x"}).status_code==200
    return pid,c,adr

S,cS,sa=partner("mset","setter"); C,cC,ac=partner("mclo","closer")
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w in (390,1280):
            for rolle,adr in (("setter",sa),("closer",ac)):
                ctx=await br.new_context(viewport={"width":w,"height":800}); pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
                await pg.route("**/api/vertrieb/einarbeitung",lambda r:r.fulfill(json={"fertig":True}))
                await pg.goto(B+"/vertrieb"); await pg.fill("#e",adr); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_timeout(1800)
                await pg.goto(B+"/vertrieb#provisionen"); await pg.wait_for_timeout(1200)
                if w==1280:
                    kopf=await pg.locator(".side .navkopf").all_inner_texts()
                    chk(f"{rolle}: Menü hat die Bereiche Mein Tag, Leads, Angebote, Provisionen, Wissen & Konto (oder Einstiegsmenü)",(["mein tag","leads","angebote","provisionen","wissen & konto"]==[k.split("\n")[0].strip().lower() for k in kopf] if rolle=="setter" else ["mein tag","angebote","leads","provisionen","wissen & konto"]==[k.split("\n")[0].strip().lower() for k in kopf]),kopf)
                chk(f"{rolle}@{w}: Provisionsseite mit Statustext, keine JS-Fehler","Noch nicht ausgezahlt" in await pg.inner_text("main") and not errs,errs)
                chk(f"{rolle}@{w}: kein seitliches Überlaufen",await pg.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1"))
                await ctx.close()
        await br.close()
asyncio.run(main())
