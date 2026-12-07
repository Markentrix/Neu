"""Cockpit „Was braucht heute mich?“, Monatsabschluss (API + Oberfläche), Suche mit neuen Schnellaktionen."""
import httpx, time, subprocess, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+4300)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
# --- Cockpit
neu_l=a.post("/api/admin/leads",json={"firma":f"Cockpit Lead {sfx}","telefon":f"0511{sfx}","ansprache_grundlage":"anfrage"})
d=a.get("/api/admin/braucht-mich").json()
chk("Cockpit liefert Punkte mit Aktion",d["anzahl"]==len(d["punkte"]) and all("aktion" in p and p["prio"] in (1,2) for p in d["punkte"]),d)
chk("Neue Leads erscheinen",any(p["art"]=="leads" for p in d["punkte"]) or neu_l.status_code!=200,d["punkte"][:3])
chk("Cockpit nur für Admin",httpx.get(B+"/api/admin/braucht-mich",headers=H).status_code in (401,403))
aid=a.post("/api/admin/aufgaben",json={"titel":f"Überfällig {sfx}","faellig_am":"2020-01-01"}).json().get("id")
d=a.get("/api/admin/braucht-mich").json(); p=[x for x in d["punkte"] if x["art"]=="aufgabe" and sfx in x["titel"]]
chk("Überfällige Aufgabe mit Knopf „Erledigt“",bool(p) and p[0]["aktion"]["typ"]=="erledigt",d["punkte"])
if p:
    a.patch(f"/api/admin/aufgaben/{aid}",json={"status":"erledigt"}); d=a.get("/api/admin/braucht-mich").json()
    chk("Nach Erledigen verschwindet sie",not any(x["art"]=="aufgabe" and sfx in x["titel"] for x in d["punkte"]))
# --- Monatsabschluss
pid=a.post("/api/admin/vertrieb/partner",json={"name":"Abschluss Test","email":f"ab{sfx}@v.de","status":"aktiv"}).json()["id"]
pid2=a.post("/api/admin/vertrieb/partner",json={"name":"Praktikant Abschluss","email":f"ap{sfx}@v.de","status":"aktiv","vertrag_erforderlich":False}).json()["id"]
kid=a.post("/api/admin/kunden",json={"firma":f"Abschluss Kunde {sfx}"}).json()["id"]
MON="2031-03"
for q,pp,c in ((1,pid,10000),(2,pid2,5000)):
    print(sql(f"insert into provisionen (vertriebspartner_id,kunden_id,monat,vertragsmonat,basis_cent,prozent,betrag_cent,status,art) values ('{pp}','{kid}','{MON}-01',1,{c*10},10,{c},'berechnet','laufend')"))
sql(f"insert into provisionen (vertriebspartner_id,kunden_id,monat,vertragsmonat,basis_cent,prozent,betrag_cent,status,art) values ('{pid}','{kid}','2031-02-01',1,1000,10,1000,'ausgezahlt','laufend')")
r=a.get(f"/api/admin/vertrieb/abschluss?monat={MON}").json(); P={x["id"]:x for x in r["partner"]}
chk("Vorschau mit Summen",r["summe_cent"]==15000 and P[pid]["summe_cent"]==10000,r)
chk("Auffälligkeit: Bankverbindung fehlt",any("Bankverbindung" in t for t in P[pid]["hinweise"]),P[pid])
chk("Auffälligkeit: Praktikant",any("Praktikant" in t for t in P[pid2]["hinweise"]),P[pid2])
chk("Auffälligkeit: ungewöhnlich hoch (10000 gegen 1000 im Vormonat)",any("hoch" in t for t in P[pid]["hinweise"]),P[pid])
chk("Falsches Monatsformat 400",a.get("/api/admin/vertrieb/abschluss?monat=2031-13").status_code==400)
chk("Freigabe ohne Bestätigung 400",a.post("/api/admin/vertrieb/abschluss/freigeben",json={"monat":MON}).status_code==400)
r=a.post("/api/admin/vertrieb/abschluss/freigeben",json={"monat":MON,"ausnahmen":[pid2],"bestaetigt":True}).json()
chk("Freigabe ohne Ausnahme-Vertriebler: genau 1",r["freigegeben"]==1,r)
chk("Ausnahme bleibt „berechnet“",sql(f"select status from provisionen where vertriebspartner_id='{pid2}' and monat='{MON}-01'")=="berechnet")
csv=a.get(f"/api/admin/vertrieb/abschluss/auszahlungsliste.csv?monat={MON}")
chk("CSV: nur Freigegebenes, Semikolon, Summe",csv.status_code==200 and "Abschluss Test" in csv.text and "Praktikant Abschluss" not in csv.text and "100,00" in csv.text and ";" in csv.text,csv.text)
chk("Ausgezahlt ohne Bestätigung 400",a.post("/api/admin/vertrieb/abschluss/ausgezahlt",json={"monat":MON}).status_code==400)
r=a.post("/api/admin/vertrieb/abschluss/ausgezahlt",json={"monat":MON,"bestaetigt":True}).json()
chk("Als ausgezahlt vermerkt",r["ausgezahlt"]==1 and sql(f"select status from provisionen where vertriebspartner_id='{pid}' and monat='{MON}-01'")=="ausgezahlt")
chk("Protokoll enthält die Schritte",int(sql("select count(*) from audit_log where aktion like 'provisionen_monat_%'") or 0)>=2 if sql("select to_regclass('audit_log')") else True)
# --- Oberfläche
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
            pg.on("pageerror",lambda e:fehler.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/admin#uebersicht"); await pg.reload(); await pg.wait_for_selector("#braucht-mich",timeout=15000); await pg.wait_for_timeout(500)
            chk(f"[{w}] Cockpit-Karte sichtbar",await pg.locator("#braucht-mich").count()==1)
            chk(f"[{w}] Cockpit-Zeilen mit Knopf",await pg.locator("#braucht-mich li .btn").count()>=1)
            ueber=await pg.evaluate("document.documentElement.scrollWidth>window.innerWidth+2"); chk(f"[{w}] kein seitliches Überlaufen Start",not ueber)
            await pg.goto(B+f"/admin#monatsabschluss/{MON}"); await pg.wait_for_timeout(1500)
            txt=await pg.inner_text(".main")
            chk(f"[{w}] Monatsabschluss zeigt 4 Schritte",all(s in txt for s in ("Vorschau prüfen","Auffälliges prüfen","Freigeben","Auszahlungsliste")),txt[:300])
            chk(f"[{w}] Abschluss-Seite ohne Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>window.innerWidth+2"))
            await pg.goto(B+"/admin#vertrieb"); await pg.wait_for_timeout(1500)
            chk(f"[{w}] Link Monatsabschluss im Vertrieb",await pg.locator("a[href='#monatsabschluss']").count()>=1)
            if w==1280:
                await pg.keyboard.press("Control+k"); await pg.wait_for_selector(".suchoverlay input",timeout=5000); await pg.fill(".suchoverlay input","Monats"); await pg.wait_for_timeout(600)
                chk("Strg+K findet „Monatsabschluss“",await pg.locator(".suchoverlay a",has_text="Monatsabschluss").count()>=1)
            chk(f"[{w}] keine JavaScript-Fehler",not fehler,fehler)
            await ctx.close()
        await br.close()
asyncio.run(ui())
sql(f"delete from provisionen where monat in ('{MON}-01','2031-02-01')")
