"""Sackgassen-Test Einarbeitung: jeder Schritt der Checkliste ist erreichbar, zeigt eine Seite ohne Fehler und lässt sich abschließen (Fragebogen, Einführung, Vertrag anfordern, Leitfaden, Spielregeln, Übung, IBAN)."""
import httpx, time, subprocess, os, sys
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import routes_eignung as eignung
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+5300)
a=httpx.Client(base_url=B,headers=H,timeout=90); a.post("/api/login",json={"email":"chef@test.de","password":PW})
import asyncio
from playwright.async_api import async_playwright
NAME="Eva"; adr=f"eva{sfx}@v.de"
p=a.post("/api/admin/vertrieb/partner",json={"name":f"Eva Einarbeit {sfx}","email":adr,"status":"aktiv"}).json(); pid=p["id"]
l=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].replace(B,"")
httpx.post(B+"/api/einladung",headers=H,json={"token":l.split("token=")[1],"password":"EvaPasswort123456"})
v=httpx.Client(base_url=B,headers=H,timeout=90); assert v.post("/api/login",json={"email":adr,"password":"EvaPasswort123456"}).status_code==200
sql(f"update vertriebspartner set eignung_erforderlich=true, vertrag_erforderlich=true, vereinbarung_am=NULL where id='{pid}'")
def antworten(profil,neigung="setter",wunsch="offen",ns=None):
    """profil: Achse -> 'gut' oder 'schlecht'. gut = beste Antwort, schlecht = Antwort mit 0 Punkten. neigung: Rolle, die alle Entweder-oder-Fragen bekommt (ns: erste ns Fragen setter, Rest closer)."""
    out={eignung.WUNSCH["id"]:wunsch}
    for i,n in enumerate(eignung.NEIGUNG):
        r=neigung if ns is None else ("setter" if i<ns else "closer")
        out[n["id"]]=next(o[0] for o in n["optionen"] if o[2]==r)
    for f in eignung.FRAGEN:
        gut=profil.get(f["achse"])=="gut"
        out[f["id"]]=max(f["optionen"],key=lambda o:o[2])[0] if gut else min(f["optionen"],key=lambda o:o[2])[0]
    return out

RG=[r[0] for r in eignung.REGELN]; Q={q["id"]:q["richtig"] for q in eignung.QUIZ}
def punkte(): return {x["code"]:x for x in v.get("/api/vertrieb/einarbeitung").json()["punkte"]}
chk("Ausgangslage: Verpflichtung, Fragebogen, Einführung, Vertrag, Leitfaden, Spielregeln, Übung, IBAN offen",all(c in punkte() for c in ("verpflichtung","eignung","einfuehrung","vertrag","leitfaden","spielregeln","uebung","iban")))
fertig_per_api={
 "verpflichtung":lambda: v.post("/api/vertrieb/verpflichtung",json={"name":"Eva Einarbeit","akzeptiert":True}),
 "eignung":lambda: v.post("/api/vertrieb/eignung",json={"antworten":antworten({"setter":"gut","grundlagen":"gut","closer":"gut"})}),
 "einfuehrung":lambda: v.post("/api/vertrieb/einfuehrung",json={"regeln":RG,"quiz":Q}),
 "leitfaden":lambda: v.post("/api/vertrieb/einarbeitung/leitfaden-gelesen"),
 "spielregeln":lambda: v.post("/api/vertrieb/einarbeitung/spielregeln-gelesen"),
 "uebung":lambda: v.post("/api/vertrieb/einarbeitung/uebung-gemacht"),
 "iban":lambda: v.put("/api/vertrieb/bankverbindung",json={"kontoinhaber":"Eva Einarbeit","iban":"DE89 3704 0044 0532 0130 00"}),
}
async def ui():
    async def hash_():
        for _ in range(5):
            try: await pg.wait_for_load_state(); return await pg.evaluate("location.hash")
            except Exception: await asyncio.sleep(0.5)
        return ""

    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]
        pg.on("pageerror",lambda e: fe.append(str(e))); pg.on("response",lambda r: fe.append(f"HTTP {r.status} {r.url}") if r.status>=500 else None)
        await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","EvaPasswort123456"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        gesehen=set()
        for runde in range(14):
            offen=[x for x in v.get("/api/vertrieb/einarbeitung").json()["punkte"] if not x["erledigt"]]
            todo=[x for x in offen if x["code"] in fertig_per_api or x["code"]=="vertrag"]
            if not todo: break
            x=todo[0]
            await pg.goto(B+"/vertrieb"+x["link"]); await pg.reload(); await pg.wait_for_timeout(1200)
            sicht=await pg.evaluate("(document.querySelector('#app, main, .main, body')||document.body).innerText.trim().length")
            chk(f"Schritt {x['code']}: Seite lädt und zeigt Inhalt",sicht>80,sicht)
            if x["code"]=="vertrag":
                chk("Schritt vertrag: Knopf „Vertrag anfordern“ da",await pg.locator("button:has-text('Vertrag anfordern')").count()==1)
                await pg.click("button:has-text('Vertrag anfordern')"); await pg.wait_for_timeout(1500)
                sql(f"update vertriebspartner set vereinbarung_am=current_date where id='{pid}'")   # Admin sendet, Vertriebler bestätigt (anderswo getestet)
            elif x["code"] in ("spielregeln","leitfaden"):
                knopf={"spielregeln":"Ich habe die Spielregeln gelesen","leitfaden":"Ich habe den Leitfaden gelesen"}[x["code"]]
                await pg.click(f"button:has-text('{knopf}')")
                try: await pg.wait_for_function(f"!location.hash.includes('{x['code']}')",timeout=6000); ok=True
                except Exception: ok=False
                chk(f"Schritt {x['code']}: nach „gelesen“ geht es von allein zum nächsten Schritt",ok,await hash_())
            elif x["code"]=="verpflichtung":
                await pg.fill("input[aria-label='Dein vollständiger Name']","Eva Einarbeit"); await pg.check("input[aria-label*='Verpflichtung gelesen']"); await pg.click("button:has-text('Verpflichtung bestätigen')")
                try: await pg.wait_for_function("!location.hash.includes('verpflichtung')",timeout=8000); ok=True
                except Exception: ok=False
                chk("Schritt verpflichtung: nach „bestätigen“ geht es von allein zum nächsten Schritt",ok,await hash_())
            else:
                r=fertig_per_api[x["code"]](); chk(f"Schritt {x['code']}: lässt sich abschließen",r.status_code==200,r.text)
            gesehen.add(x["code"])
            nach={y["code"]:y["erledigt"] for y in v.get("/api/vertrieb/einarbeitung").json()["punkte"]}
            chk(f"Schritt {x['code']}: erscheint danach in der Checkliste als erledigt",nach.get(x["code"]) is True,nach)
        chk("Alle Pflichtschritte durchlaufen",gesehen>={"verpflichtung","eignung","einfuehrung","vertrag","leitfaden","spielregeln","uebung","iban"},gesehen)
        rest=[y["code"] for y in v.get("/api/vertrieb/einarbeitung").json()["punkte"] if not y["erledigt"]]
        chk("Offen bleiben nur Zwei-Faktor und erster Anruf (brauchen Gerät bzw. echten Lead)",set(rest)<={"zwei_faktor","anruf"},rest)
        for link in ("#konto","#heute"):
            await pg.goto(B+"/vertrieb"+link); await pg.reload(); await pg.wait_for_timeout(1000)
            chk(f"Seite {link} lädt",await pg.evaluate("document.body.innerText.trim().length")>80)
        chk("Keine JavaScript-Fehler und keine 5xx-Antworten",not fe,fe)
        await br.close()
asyncio.run(ui())
