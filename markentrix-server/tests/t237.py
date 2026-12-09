"""Einarbeitungs-Auswertung: Zeiten je Schritt, Hänger, Praktikant ohne Vertrag, Oberfläche."""
import httpx, time, subprocess, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3800)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
def partner(n):
    adr=f"{n}{sfx}@v.de"; p=a.post("/api/admin/vertrieb/partner",json={"name":f"{n.upper()} Auswertung {sfx}","email":adr,"status":"aktiv"}).json(); pid=p["id"]
    tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"AuswPasswort123456"}); time.sleep(1.2)
    v=httpx.Client(base_url=B,headers=H,timeout=90); assert v.post("/api/login",json={"email":adr,"password":"AuswPasswort123456"}).status_code==200
    return pid,v
chk("Ohne Login 401",httpx.get(B+"/api/admin/vertrieb/einarbeitung-auswertung",headers=H).status_code==401)
pf,vf=partner("fix"); ph,vh=partner("haengt"); pp,vp=partner("prakt")
a.patch(f"/api/admin/vertrieb/partner/{pp}",json={"vertrag_erforderlich":False})
sql(f"update vertriebspartner set eignung_erforderlich=false where id in ('{pf}','{ph}','{pp}')")
vf.post("/api/vertrieb/verpflichtung",json={"name":"Fix Fertig","akzeptiert":True}); vf.post("/api/vertrieb/einarbeitung/spielregeln-gelesen"); vf.post("/api/vertrieb/einarbeitung/leitfaden-gelesen")
sql(f"update vertriebspartner set erstellt_am=now()-interval '10 days' where id='{ph}'")
vp.post("/api/vertrieb/verpflichtung",json={"name":"Prakt Test","akzeptiert":True})
d=a.get("/api/admin/vertrieb/einarbeitung-auswertung").json(); P={x["id"]:x for x in d["partner"]}
chk("Alle drei sind enthalten",{pf,ph,pp}<=set(P),list(P)[:3])
chk("Fertiger: Schritte erledigt, nächster Schritt genannt",P[pf]["erledigt"]>=3 and P[pf]["naechster"] and not P[pf]["haengt"],P[pf])
chk("Hänger: 10 Tage ohne Fortschritt erkannt",P[ph]["haengt"] and P[ph]["erledigt"]==0 and P[ph]["seit_tagen"]>=9,P[ph])
chk("Praktikant: Vertrag und Bankverbindung zählen nicht mit",P[pp]["gesamt"]==P[pf]["gesamt"]-2,(P[pp]["gesamt"],P[pf]["gesamt"]))
s={x["schluessel"]:x for x in d["schritte"]}
chk("Schritt-Statistik: Verpflichtung 2 erreicht, Median vorhanden",s["verpflichtung"]["erreicht"]>=2 and s["verpflichtung"]["median_tage"] is not None and s["leitfaden"]["erreicht"]>=1,s["verpflichtung"])
chk("Hänger-Liste enthält den Hänger",any(x["id"]==ph for x in d["haengen"]))
# Stillstand-Aufgabe: Standard aus, an = genau eine Aufgabe je Hänger und Schritt, nie doppelt
E="/api/admin/vertrieb/einarbeitung-einstellung"
chk("Stillstand-Aufgabe: Standard aus",a.get(E).json()["stillstand_aufgabe"] is False)
chk("Aus: Prüfung legt nichts an",a.post("/api/admin/vertrieb/einarbeitung-stillstand/pruefen").json()["neu"]==0 and sql(f"select count(*) from aufgaben where auto_schluessel like 'einarbeitung-stillstand-{ph}-%'")=="0")
chk("Einschalten",a.put(E,json={"stillstand_aufgabe":True}).status_code==200 and a.get(E).json()["stillstand_aufgabe"] is True)
n=a.post("/api/admin/vertrieb/einarbeitung-stillstand/pruefen").json()["neu"]
chk("An: Aufgabe für den Hänger angelegt",n>=1 and sql(f"select count(*) from aufgaben where auto_schluessel like 'einarbeitung-stillstand-{ph}-%'")=="1",n)
chk("Für den Fertigen keine Aufgabe",sql(f"select count(*) from aufgaben where auto_schluessel like 'einarbeitung-stillstand-{pf}-%'")=="0")
chk("Zweiter Lauf legt nichts doppelt an",a.post("/api/admin/vertrieb/einarbeitung-stillstand/pruefen").json()["neu"]==0)
chk("Eintrag zeigt Tage ohne Fortschritt",any(x["id"]==ph and x["ohne_fortschritt_tage"]>=9 for x in a.get("/api/admin/vertrieb/einarbeitung-auswertung").json()["partner"]))
chk("Wieder ausschalten",a.put(E,json={"stillstand_aufgabe":False}).status_code==200)
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            ctx=await br.new_context(viewport={"width":w,"height":hh},bypass_csp=True); pg=await ctx.new_page(); fehler=[]; pg.on("pageerror",lambda e:fehler.append(str(e))); pg.set_default_timeout(8000)
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/admin#vertrieb"); await pg.reload(); await pg.wait_for_timeout(2500); t=await pg.locator("body").inner_text()
            chk(f"[{w}] Karte Einarbeitung: Auswertung","Einarbeitung: Auswertung" in t and "Bis zum ersten Anruf" in t and "Hängen:" in t,t[:150])
            chk(f"[{w}] Kein seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1"))
            chk(f"[{w}] Keine JavaScript-Fehler",not fehler,fehler); await ctx.close()
        await br.close()
asyncio.run(ui())
