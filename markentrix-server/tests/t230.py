"""Verpflichtung auf Vertraulichkeit und Datenschutz: Pflicht vor Übungsmodus und Probeanruf, Nachweis, Textversion, Zugriffe, Oberfläche."""
import asyncio, httpx, time, subprocess, hashlib
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3400)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
def partner(n):
    adr=f"{n}{sfx}@v.de"; p=a.post("/api/admin/vertrieb/partner",json={"name":f"{n.upper()} Test {sfx}","email":adr,"status":"aktiv"}).json(); pid=p["id"]
    tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"VerpflPasswort123456"}); time.sleep(1.5)
    v=httpx.Client(base_url=B,headers=H,timeout=90); assert v.post("/api/login",json={"email":adr,"password":"VerpflPasswort123456"}).status_code==200
    return pid,v,adr
pA,vA,eA=partner("va"); pB,vB,eB=partner("vb")
g=a.get("/api/admin/pruefung/verpflichtung").json()
chk("Admin sieht Standardtext, Fassung 1 und beide Vertriebler offen",g["version"]==1 and "Vertraulichkeit" in g["text"] and not g["angepasst"] and {x["id"] for x in g["partner"]}>={pA,pB} and all(x["bestaetigt_am"] is None for x in g["partner"] if x["id"] in (pA,pB)),g["version"])
chk("Vertriebler sieht Text, noch nicht bestätigt",vA.get("/api/vertrieb/verpflichtung").json()["bestaetigt"] is False)
chk("Vertriebler: Admin-Route gesperrt",vA.get("/api/admin/pruefung/verpflichtung").status_code==403 and vA.put("/api/admin/pruefung/verpflichtung",json={"text":"x"*200}).status_code==403)
chk("Ohne Login 401",httpx.Client(base_url=B,headers=H).get("/api/vertrieb/verpflichtung").status_code==401)
r=vA.post("/api/vertrieb/einarbeitung/uebung-gemacht"); chk("Übungsmodus ohne Bestätigung gesperrt",r.status_code==403 and "Verpflichtung" in r.text,r.text)
def pk(c): return {x["code"]:x["erledigt"] for x in c.get("/api/vertrieb/einarbeitung").json()["punkte"]}
chk("Checkliste zeigt den Schritt als offen",pk(vA).get("verpflichtung") is False,pk(vA))
r=a.post(f"/api/admin/pruefung/{pA}/probeanruf"); chk("Probeanruf ohne Bestätigung nicht abnehmbar",r.status_code==400 and "Verpflichtung" in r.text,r.text)
chk("Ohne Häkchen abgelehnt",vA.post("/api/vertrieb/verpflichtung",json={"name":"Anna Test","akzeptiert":False}).status_code==400)
chk("Name zu kurz abgelehnt",vA.post("/api/vertrieb/verpflichtung",json={"name":"A","akzeptiert":True}).status_code==422)
r=vA.post("/api/vertrieb/verpflichtung",json={"name":"Anna Test","akzeptiert":True}); chk("Bestätigt",r.status_code==200,r.text)
x=vA.get("/api/vertrieb/verpflichtung").json(); chk("Status bestätigt mit Name",x["bestaetigt"] and x["name"]=="Anna Test" and x["version"]==1,x)
chk("Nachweis: Name, Version, Prüfsumme des Textes, IP",sql(f"select name||'|'||version||'|'||(text_sha256='{hashlib.sha256(g['text'].encode()).hexdigest()}')::text||'|'||(ip<>'')::text from vertrieb_verpflichtungen where partner_id='{pA}'")=="Anna Test|1|true|true")
chk("Doppelt bestätigen ändert nichts",vA.post("/api/vertrieb/verpflichtung",json={"name":"Anderer Name","akzeptiert":True}).status_code==200 and sql(f"select count(*)||name from vertrieb_verpflichtungen where partner_id='{pA}' group by name")=="1Anna Test")
chk("Übungsmodus jetzt frei, Checkliste erledigt",vA.post("/api/vertrieb/einarbeitung/uebung-gemacht").status_code==200 and pk(vA)["verpflichtung"] is True)
chk("Anderer Vertriebler weiter gesperrt (keine Übertragung)",vB.post("/api/vertrieb/einarbeitung/uebung-gemacht").status_code==403 and pk(vB)["verpflichtung"] is False)
chk("Probeanruf jetzt abnehmbar",a.post(f"/api/admin/pruefung/{pA}/probeanruf").status_code==200)
chk("Nachweis nicht änderbar oder löschbar (Datenbank)",sql(f"select has_table_privilege('mk_app','vertrieb_verpflichtungen','UPDATE')::text||has_table_privilege('mk_app','vertrieb_verpflichtungen','DELETE')::text")=="falsefalse")
# Startsperre: Schritt zählt mit
a.put("/api/admin/einstellungen/spielregeln",json={**{k:a.get("/api/admin/einstellungen/spielregeln").json()[k] for k in ("ablauf","sagen","datenschutz","nach_termin","hilfe","erreichbar","video_link")},"pflicht_start":True})
e=vB.get("/api/vertrieb/einarbeitung").json(); chk("Startsperre nennt den Schritt",any("Verpflichtung" in s for s in e["gesperrt"]),e["gesperrt"])
chk("Bestätigter Vertriebler: Schritt nicht mehr in der Sperrliste",not any("Verpflichtung" in s for s in vA.get("/api/vertrieb/einarbeitung").json()["gesperrt"]))
a.put("/api/admin/einstellungen/spielregeln",json={**{k:a.get("/api/admin/einstellungen/spielregeln").json()[k] for k in ("ablauf","sagen","datenschutz","nach_termin","hilfe","erreichbar","video_link")},"pflicht_start":False})
# Textversion
chk("Zu kurzer Text abgelehnt",a.put("/api/admin/pruefung/verpflichtung",json={"text":"zu kurz"}).status_code==422)
chk("Gleicher Text: keine neue Fassung",a.put("/api/admin/pruefung/verpflichtung",json={"text":g["text"]}).json()["geaendert"] is False and a.get("/api/admin/pruefung/verpflichtung").json()["version"]==1)
r=a.put("/api/admin/pruefung/verpflichtung",json={"text":g["text"]+"\n\n9. Zusatz vom Anwalt: Beispielsatz."}).json(); chk("Neuer Text: Fassung 2",r["version"]==2 and r["geaendert"],r)
x=vA.get("/api/vertrieb/verpflichtung").json(); chk("Alle müssen neu bestätigen, Text neu",x["bestaetigt"] is False and x["version"]==2 and "Zusatz vom Anwalt" in x["text"],x)
chk("Übungsmodus wieder gesperrt",vA.post("/api/vertrieb/einarbeitung/uebung-gemacht").status_code==403)
vA.post("/api/vertrieb/verpflichtung",json={"name":"Anna Test","akzeptiert":True}); chk("Zwei Nachweise (Fassung 1 und 2) bleiben erhalten",sql(f"select count(*) from vertrieb_verpflichtungen where partner_id='{pA}'")=="2")
chk("Protokolliert",int(sql("select count(*) from audit_log where aktion in ('verpflichtung_bestaetigt','verpflichtung_text_geaendert')"))>=3)
# Oberfläche
LOGINS=[(390,800,eB),(1280,900,partner('vc')[2])]
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh,eB in LOGINS:
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(8000)
            await pg.goto(B+"/"); await pg.fill("#e",eB); await pg.fill("#p","VerpflPasswort123456"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/vertrieb#uebung"); await pg.reload(); await pg.wait_for_timeout(2500); t=await pg.locator("body").inner_text()
            chk(f"[{w}] Übungsmodus zeigt zuerst die Verpflichtung","Bevor du den Übungsmodus startest" in t and "Verpflichtung bestätigen" in t and "Was könnte der Kunde sagen" not in t,t[:300])
            await pg.fill("input[aria-label='Dein vollständiger Name']","Bert Test"); await pg.check("input[type=checkbox]"); await pg.click("button:has-text('Verpflichtung bestätigen')"); await pg.wait_for_timeout(2200)
            await pg.goto(B+"/vertrieb#uebung"); await pg.reload(); await pg.wait_for_timeout(1800)      # nach dem Bestätigen führt der Assistent selbst zum nächsten Startschritt, deshalb die Übung gezielt öffnen
            t=await pg.locator("body").inner_text(); chk(f"[{w}] Danach der Übungsmodus","Übungsmodus" in t and "Was könnte der Kunde sagen" in t,t[:300])
            await pg.goto(B+"/vertrieb#verpflichtung"); await pg.reload(); await pg.wait_for_timeout(1500); t=await pg.locator("body").inner_text()
            chk(f"[{w}] Seite zeigt Bestätigung mit Name","Bestätigt am" in t and "Bert Test" in t,t[:300])
            chk(f"[{w}] Kein seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
            chk(f"[{w}] Keine JavaScript-Fehler",not fehler,fehler)
            await ctx.close()
        ctx=await br.new_context(viewport={"width":1280,"height":900},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
        pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(8000)
        await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        await pg.goto(B+"/admin#vertrieb"); await pg.reload(); await pg.wait_for_timeout(2500); t=await pg.locator("body").inner_text()
        chk("Admin: Karte mit Fassung und Liste","Verpflichtung auf Vertraulichkeit und Datenschutz" in t and "Fassung 2" in t and "alle haben bestätigt" in t,t[t.find("Verpflichtung auf")-20:][:500] if "Verpflichtung auf" in t else t[:300])
        chk("Admin: keine JavaScript-Fehler",not fehler,fehler)
        await br.close()
asyncio.run(ui())
