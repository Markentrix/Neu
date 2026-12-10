"""Kunde: „Nächster Schritt“ (Reihenfolge: Rechnung, Nachricht, Freigabe, Onboarding, Datenschutz-Vertrag), Rechte, Oberfläche."""
import httpx, time, subprocess, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+7700)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
k=a.post("/api/admin/kunden",json={"firma":f"Schritt Kunde {sfx}","ansprechpartner":"Tina Test","email":f"sk{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json(); kid=k["id"]
def schritt(): r=a.get(f"/api/admin/kunden/{kid}/naechster-schritt"); return r.status_code,(r.json().get("schritt") if r.status_code==200 else None)
sql(f"update kunden set status='onboarding' where id='{kid}'")
sql(f"insert into onboarding_punkte (kunden_id, titel, erledigt) select '{kid}','Testpunkt',false where not exists (select 1 from onboarding_punkte where kunden_id='{kid}' and not erledigt)") if False else None
c,s=schritt(); n=sql(f"select count(*) from onboarding_punkte where kunden_id='{kid}' and not erledigt")
chk("Neuer Kunde: Onboarding oder Datenschutz-Vertrag zuerst",c==200 and s and s["art"] in ("onboarding","avv"),(c,s))
if int(n or 0): chk("Offene Onboarding-Punkte werden genannt",s["art"]=="onboarding" and "offen" in s["titel"],s)
sql(f"update onboarding_punkte set erledigt=true where kunden_id='{kid}'")
c,s=schritt(); chk("Onboarding fertig: Datenschutz-Vertrag fehlt",c==200 and s and s["art"]=="avv" and "AVV" in s["titel"],s)
fid=a.post(f"/api/admin/kunden/{kid}/freigaben-kunden",json={"titel":"Schritt Beitrag","art":"social","inhalt":"Text","veroeffentlichung_am":"2030-01-02"}).json()["id"]
sql(f"update kundenfreigaben set angefragt_am=now()-interval '5 days' where id='{fid}'")
c,s=schritt(); chk("Freigabe wartet seit Tagen: wird vor dem Vertrag genannt",s and s["art"]=="freigabe" and "5 Tagen" in s["titel"] and s["link"]=="#freigaben",s)
sql(f"insert into tickets (kunden_id, betreff, team_ungelesen) values ('{kid}','Frage zum Schritt',true)")
c,s=schritt(); chk("Ungelesene Nachricht hat Vorrang vor Freigabe",s and s["art"]=="nachricht" and s["link"].startswith("#postfach/"),s)
sql(f"update tickets set status='erledigt' where kunden_id='{kid}'"); sql(f"update kundenfreigaben set status='freigegeben' where id='{fid}'")
c,s=schritt(); chk("Nachricht erledigt und Freigabe beantwortet: wieder der Vertrag",s and s["art"]=="avv",s)
sql(f"insert into avv (kunden_id, version, datei, datei_name, datei_typ, unterschrieben_am) values ('{kid}','1',decode('255044462d','hex'),'avv.pdf','application/pdf',current_date)")
c,s=schritt(); chk("Alles erledigt: kein offener Schritt",c==200 and s is None,(c,s))
chk("Ohne Anmeldung nicht erreichbar",httpx.get(B+f"/api/admin/kunden/{kid}/naechster-schritt",headers=H).status_code in (401,403))
chk("Unbekannter Kunde: 404",a.get("/api/admin/kunden/00000000-0000-0000-0000-000000000000/naechster-schritt").status_code==404)
chk("Kaputte Kunden-ID: kein 500",a.get("/api/admin/kunden/kaputt/naechster-schritt").status_code in (404,422))
# Oberfläche
lid=a.post('/api/admin/leads',json={'firma':f'Schritt Lead {sfx}','telefon':f'0518{sfx}','ansprache_grundlage':'anfrage'}).json()['id']
sql(f"update avv set unterschrieben_am=NULL where kunden_id='{kid}'")
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (1280,390):
            ctx=await br.new_context(viewport={"width":w,"height":900},bypass_csp=True); pg=await ctx.new_page(); fe=[]
            pg.on("pageerror",lambda e: fe.append(str(e))); pg.on("response",lambda r: fe.append(f"HTTP {r.status} {r.url}") if r.status>=500 else None)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+f"/admin#kunde/{kid}"); await pg.reload(); await pg.wait_for_selector("#naechster-schritt",timeout=15000)
            t=await pg.locator("#naechster-schritt").inner_text()
            chk(f"Karte zeigt den Schritt ({w}px)","Nächster Schritt" in t and "Datenschutz-Vertrag" in t,t)
            chk(f"Karte steht ganz oben im Kunden ({w}px)",await pg.evaluate("document.querySelector('main .card').id==='naechster-schritt'"))
            chk(f"Kein seitliches Überlaufen ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            chk(f"Keine JavaScript- oder Serverfehler ({w}px)",not fe,fe)
            await pg.goto(B+f"/admin#lead/{lid}"); await pg.reload(); await pg.wait_for_timeout(1500); await pg.click("main >> text='Angebot' >> nth=-1") if False else None
            await pg.locator("[role=tab], .tabs button, .tabs a").filter(has_text="Angebot").first.click(); await pg.wait_for_selector("#alle-angebote",timeout=10000)
            await pg.click("#alle-angebote"); await pg.wait_for_selector("h1:has-text('Angebote')",timeout=10000)
            chk(f"Lead: „Alle Angebote ansehen“ führt zur gemeinsamen Liste ({w}px)","#belege" in pg.url and "art=angebot" in pg.url,pg.url)
            await ctx.close()
        await br.close()
asyncio.run(ui())
