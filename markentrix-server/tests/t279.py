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
sfx=str(int(time.time())+279)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"


kA,cA,mA=neuer_kunde("Kontakt")
def anf(name,kontakt): return sql(f"INSERT INTO anfragen (kunden_id,name,kontakt,nachricht,quelle,status,benachrichtigt) VALUES ('{kA}','{name}','{kontakt}','Bitte Termin','website','neu',true) RETURNING id").split("\n")[0]
a1=anf("Max Muster","max@x.de"); a2=anf("Rita Rueck","0511 123456")
st=lambda i: sql(f"select status from anfragen where id='{i}'")
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w in (390,1280):
            ctx=await br.new_context(viewport={"width":w,"height":800},bypass_csp=True,is_mobile=w<700,has_touch=w<700); pg=await ctx.new_page()
            await pg.add_init_script("window.__geoeffnet=[];window.open=(u)=>{window.__geoeffnet.push(u);return null};")
            await pg.goto(B+"/"); await pg.fill("#e",mA); await pg.fill("#p","InhaberPasswort1"); await pg.click("#b"); await pg.wait_for_url("**/app*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            sql(f"update anfragen set status='neu' where id in ('{a1}','{a2}')")
            await pg.goto(B+"/app#heute"); await pg.wait_for_selector("text=Max Muster",timeout=8000)
            zeile=pg.locator(".heutezeile:has-text('Max Muster')")
            await zeile.locator("button:has-text('Antworten')").first.click(); await pg.wait_for_selector("text=Im Mailprogramm öffnen",timeout=6000)
            await pg.locator("a:has-text('Im Mailprogramm öffnen')").click(); await pg.wait_for_timeout(500)
            chk(f"{w}px: Programm wurde geöffnet",len(await pg.evaluate("window.__geoeffnet"))==1)
            chk(f"{w}px: Öffnen allein markiert NICHT als beantwortet",st(a1)=="neu",st(a1))
            chk(f"{w}px: Rückfrage sichtbar",await pg.locator("[data-kontakt-rueckfrage]:visible").count()==1 and await pg.locator("button:has-text('Ja, Antwort gesendet')").count()==1)
            await pg.locator("button:has-text('Noch nicht')").click(); await pg.wait_for_timeout(300)
            chk(f"{w}px: „Noch nicht“ (Abbruch) lässt die Anfrage offen",st(a1)=="neu" and await pg.locator("[data-kontakt-rueckfrage]:visible").count()==0,st(a1))
            await pg.locator("a:has-text('Im Mailprogramm öffnen')").click(); await pg.locator("button:has-text('Ja, Antwort gesendet')").click(); await pg.wait_for_timeout(1200)
            chk(f"{w}px: Nach bewusster Bestätigung ist die Anfrage beantwortet",st(a1)=="beantwortet",st(a1))
            # Telefon
            await pg.goto(B+"/app#heute"); await pg.wait_for_selector("text=Rita Rueck",timeout=8000)
            await pg.locator(".heutezeile:has-text('Rita Rueck') button:has-text('Antworten')").first.click(); await pg.wait_for_selector(".dlg a:has-text('Anrufen')",timeout=6000)
            await pg.locator(".dlg a:has-text('Anrufen')").click(); await pg.wait_for_timeout(400)
            chk(f"{w}px: Anrufen allein markiert nicht",st(a2)=="neu" and await pg.locator("button:has-text('Ja, Rückruf erledigt')").count()==1,st(a2))
            await pg.locator("button:has-text('Ja, Rückruf erledigt')").click(); await pg.wait_for_timeout(1200)
            chk(f"{w}px: Rückruf bewusst bestätigt",st(a2)=="beantwortet",st(a2))
            await ctx.close()
        await br.close()
asyncio.run(main())
