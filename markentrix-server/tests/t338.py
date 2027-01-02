"""Ablauf J (Nachprüfung 2): zwei Tabs desselben Browsers mit wartenden Einträgen senden gemeinsam genau einmal; Kontowechsel in einem Tab trifft den anderen nicht mit fremden Daten (Browser-Emulation)."""
import asyncio, httpx, time, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
ADMPW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); assert a.post("/api/login",json={"email":"chef@test.de","password":ADMPW}).status_code==200
sfx=str(int(time.time())+3380); PW="MonaPasswort123456"
def partner(n):
    pid=a.post("/api/admin/vertrieb/partner",json={"name":n,"email":f"{n.lower()}{sfx}@v.de"}).json()["id"]
    lk=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":f"{n.lower()}{sfx}@v.de","per_mail":False}).json()["einladungslink"].replace(B,"")
    time.sleep(1.5); httpx.post(B+"/api/einladung",headers=H,json={"token":lk.split("token=")[1],"password":PW}); return pid
p1=partner("Anna"); p2=partner("Bert"); m1=f"anna{sfx}@v.de"; m2=f"bert{sfx}@v.de"
lid=a.post("/api/admin/leads",json={"firma":f"E328 {sfx} GmbH","telefon":f"0511 88{sfx}","ort":"Celle","plz":"29221","vertriebspartner_id":p1}).json()["id"]
a.put("/api/admin/sicherheit",json={"lange_sitzung":False,"offline_daten":True})
def n_akt(t): return int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{lid}' and inhalt like '%{t}%'"))
API="import('/static/js/common.js').then(m=>"

async def login(pg,ctx,mail):
    await ctx.clear_cookies(); await pg.goto(B+"/"); await pg.evaluate("try{sessionStorage.clear()}catch(e){}")
    await pg.fill("#e",mail); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*"); await pg.wait_for_selector(".side a.nav",state="attached")
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True); pg=await ctx.new_page(); errs=[]
        pg.on("pageerror",lambda e:errs.append(str(e)))
        await login(pg,ctx,m1)
        await pg.evaluate(API+"m.api('/api/vertrieb/heute'))")
        pg2=await ctx.new_page(); pg2.on("pageerror",lambda e:errs.append(str(e))); await pg2.goto(B+"/vertrieb"); await pg2.wait_for_selector(".side a.nav",state="attached")
        await pg2.evaluate(API+"m.api('/api/vertrieb/heute'))")
        await ctx.set_offline(True)
        for i in range(5):
            r=await pg.evaluate(API+f"m.api('/api/vertrieb/leads/{lid}/aktivitaet',{{method:'POST',body:{{art:'notiz',inhalt:'J338-{i}-{sfx}'}}}}))"); assert r and r.get("queued"),r
        chk("Fünf Einträge warten (gemeinsamer Speicher beider Tabs)",await pg2.evaluate(API+"m.wartendeEintraege())")==5)
        await ctx.set_offline(False)
        # beide Tabs senden gleichzeitig
        await asyncio.gather(pg.evaluate(API+"m.warteschlangeSenden())"),pg2.evaluate(API+"m.warteschlangeSenden())"))
        for _ in range(40):
            if await pg.evaluate(API+"m.wartendeEintraege())")==0 and n_akt("J338")>=5: break
            await pg.wait_for_timeout(250)
        chk("Jeder Eintrag genau einmal gespeichert",all(n_akt(f"J338-{i}")==1 for i in range(5)),[n_akt(f"J338-{i}") for i in range(5)])
        chk("Warteschlange ist leer, nichts wurde zurückgeschrieben",await pg.evaluate(API+"m.wartendeEintraege())")==0 and await pg2.evaluate(API+"m.wartendeEintraege())")==0)
        chk("Keine Klärfälle durch gleichzeitiges Senden",await pg.evaluate(API+"m.klaerliste().length)")==0)
        # Kontowechsel in Tab 1, Tab 2 darf nichts von Konto 2 als Konto 1 senden
        await ctx.set_offline(True)
        await pg.evaluate(API+f"m.api('/api/vertrieb/leads/{lid}/aktivitaet',{{method:'POST',body:{{art:'notiz',inhalt:'J338-X-{sfx}'}}}}))")
        sql(f"delete from sitzungen where benutzer_id in (select id from benutzer where email='{m1}')")      # Sitzung läuft ab, bevor das Netz zurückkommt
        await ctx.set_offline(False)
        await login(pg,ctx,m2)
        await pg2.evaluate(API+"m.warteschlangeSenden())"); await pg2.wait_for_timeout(600)
        chk("Nach Kontowechsel sendet kein Tab den Eintrag des anderen Kontos",n_akt("J338-X")==0)
        await login(pg,ctx,m1)
        for _ in range(20):
            await pg.evaluate(API+"m.warteschlangeSenden())")
            if n_akt("J338-X")>=1: break
            await pg.wait_for_timeout(300)
        chk("Mit dem richtigen Konto wird er genau einmal gesendet",n_akt("J338-X")==1,n_akt("J338-X"))
        chk("Keine JS-Fehler",not errs,errs)
        await br.close()
asyncio.run(main())
