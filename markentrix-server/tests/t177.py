"""Baustein „Aktuelles“: Kunde pflegt Meldungen, Website liest /api/aktuelles (Zeitraum, dauerhaft, Reihenfolge, leere Felder fehlen), Rechte, Handy-Oberfläche."""
import httpx, time, re, email, subprocess, datetime, asyncio
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain":
            if str(p.get("Content-Transfer-Encoding","")).lower()=="8bit": return p.get_payload()
            return p.get_payload(decode=True).decode("utf8","replace")
def token(adr):
    time.sleep(1.2)
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m))
            if g: return g.group(1)
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":PW})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+477)
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"
kA,cA,mA=neuer_kunde("Aktua"); kB,cB,mB=neuer_kunde("Aktub")
dom=f"aktuell{sfx}.de"
sql(f"INSERT INTO websites (kunden_id, domain, art, status) VALUES ('{kA}','{dom}','live','live')")
W=httpx.Client(base_url=B,headers={"Host":dom})
def feed(p="/aktuelles"): return W.get("/siteapi/api"+p,headers={"User-Agent":"Mozilla/5.0 Test"})
S="/api/kunde/aktuelles"
heute=datetime.date.today(); T=lambda n:(heute+datetime.timedelta(days=n)).isoformat()
chk("Ohne Modul: Kundenportal gesperrt",cA.get(S).status_code==403)
chk("Ohne Modul: Website bekommt 404",feed().status_code==404)
sql(f"insert into kunden_module (kunden_id,modul_code,aktiv) values ('{kA}','aktuelles',true) on conflict (kunden_id,modul_code) do update set aktiv=true")
d=cA.get(S); chk("Mit Modul: leere Liste",d.status_code==200 and d.json()["meldungen"]==[],d.text[:200])
chk("Anderer Kunde ohne Modul gesperrt",cB.get(S).status_code==403)
chk("Ohne Anmeldung abgelehnt",httpx.get(B+S).status_code in (401,403))
chk("Leerer Feed ist gültig, ohne Zwischenspeicher",feed().json()=={"meldungen":[]} and any(x in feed().headers["cache-control"] for x in ("no-cache","no-store")),(feed().text,feed().headers.get("cache-control")))
# --- anlegen
r=cA.post(S,json={"titel":"Tag der offenen Tür","text":"Wir zeigen Ihnen den Hof.","thema":"Veranstaltung","ab":T(-3),"bis":T(10),"datum":T(10),"link":"kontakt.html","linktext":"Anmelden"}); chk("Datierte Meldung anlegen",r.status_code==200,r.text)
r=cA.post(S,json={"titel":"Shettyclub am Montag","text":"Jeden Montag von 16 bis 17 Uhr.","thema":"Shettyclub","dauerhaft":True,"bis":T(-100)}); chk("Dauerhafte Meldung anlegen (Enddatum wird ignoriert)",r.status_code==200,r.text)
r=cA.post(S,json={"titel":"Neu seit gestern, dauerhaft","text":"Ohne Enddatum, ohne Thema."}); chk("Meldung ohne Thema und Datum",r.status_code==200,r.text)
cA.post(S,json={"titel":"Bald","text":"Startet in 5 Tagen.","ab":T(5),"bis":T(8)})
cA.post(S,json={"titel":"Vorbei","text":"Gestern zu Ende.","ab":T(-9),"bis":T(-1)})
f=feed().json()["meldungen"]; titel=[x["titel"] for x in f]
chk("Feed: nur heute sichtbare, datierte zuerst, dann dauerhafte (neueste zuerst)",titel[0]=="Tag der offenen Tür" and set(titel)=={"Tag der offenen Tür","Shettyclub am Montag","Neu seit gestern, dauerhaft"} and titel.index("Neu seit gestern, dauerhaft")<titel.index("Shettyclub am Montag"),titel)
e=f[0]; chk("Datierte Meldung: alle Felder, Datum JJJJ-MM-TT",e=={"titel":"Tag der offenen Tür","text":"Wir zeigen Ihnen den Hof.","thema":"Veranstaltung","datum":T(10),"ab":T(-3),"bis":T(10),"link":"kontakt.html","linktext":"Anmelden"},e)
s=[x for x in f if x["titel"]=="Shettyclub am Montag"][0]; chk("Dauerhaft: kein „bis“, leere Felder fehlen",s=={"titel":"Shettyclub am Montag","text":"Jeden Montag von 16 bis 17 Uhr.","thema":"Shettyclub"},s)
n=[x for x in f if x["titel"].startswith("Neu seit")][0]; chk("Ohne Thema: Standard „Aktuell“",n["thema"]=="Aktuell" and "ab" not in n and "link" not in n,n)
chk("Feed auch unter /aktuelles.json",feed("/aktuelles.json").json()==feed().json())
chk("Fremde Domain bekommt nichts",httpx.get(B+"/siteapi/api/aktuelles",headers={"Host":"gibtes-nicht.de"}).status_code==404)
# --- Liste im Portal mit Status
l=cA.get(S).json()["meldungen"]; st={x["titel"]:x["status"] for x in l}
chk("Portal-Liste: sichtbar / geplant / abgelaufen",st["Tag der offenen Tür"]=="sichtbar" and st["Bald"]=="geplant" and st["Vorbei"]=="abgelaufen",st)
# --- Prüfungen
def pf(**k): return cA.post(S,json={"titel":"T","text":"X",**k})
chk("Titel über 60 Zeichen abgelehnt",pf(titel="x"*61).status_code==422)
chk("Text über 220 Zeichen abgelehnt",pf(text="x"*221).status_code==422)
chk("Leerer Titel abgelehnt",pf(titel="  ").status_code==422)
chk("Ende vor Start abgelehnt",pf(ab=T(5),bis=T(1)).status_code==422)
chk("Falsches Datum abgelehnt",pf(ab="05.12.2026").status_code==422)
chk("javascript:-Link abgelehnt",pf(link="javascript:alert(1)").status_code==422)
chk("http:-Link abgelehnt",pf(link="http://fremd.de").status_code==422)
chk("//-Link abgelehnt",pf(link="//fremd.de/x").status_code==422)
chk("https-Link und interne Seite erlaubt",pf(link="https://beispiel.de/seite?x=1").status_code==200 and pf(link="/kontakt#form").status_code==200)
r=pf(titel="<b>Fett</b>\n\tZeile",text="Ein <script>x</script>\nText"); w=[x for x in feed().json()["meldungen"] if "Fett" in x["titel"]]
chk("HTML bleibt reiner Text, Zeilenumbrüche werden Leerzeichen",r.status_code==200 and w and w[0]["titel"]=="<b>Fett</b> Zeile" and "\n" not in w[0]["text"],w)
# --- ändern / löschen / Mandanten
mid=[x["id"] for x in l if x["titel"]=="Bald"][0]
chk("Ändern",cA.put(f"{S}/{mid}",json={"titel":"Bald","text":"Startet heute.","ab":T(0),"bis":T(2)}).status_code==200 and any(x["titel"]=="Bald" for x in feed().json()["meldungen"]))
chk("Anderer Kunde kann fremde Meldung nicht ändern oder löschen",cB.put(f"{S}/{mid}",json={"titel":"x","text":"y"}).status_code in (403,404) and cB.delete(f"{S}/{mid}").status_code in (403,404))
sql(f"insert into kunden_module (kunden_id,modul_code,aktiv) values ('{kB}','aktuelles',true) on conflict (kunden_id,modul_code) do update set aktiv=true")
chk("Mit Modul sieht der andere Kunde nichts Fremdes und kann nicht ändern",cB.get(S).json()["meldungen"]==[] and cB.put(f"{S}/{mid}",json={"titel":"x","text":"y"}).status_code==404)
chk("Löschen",cA.delete(f"{S}/{mid}").status_code==200 and not any(x["titel"]=="Bald" for x in feed().json()["meldungen"]) and cA.delete(f"{S}/{mid}").status_code==404)
chk("Aktionen stehen in der Zeitleiste",int(sql(f"select count(*) from audit_log where kunden_id='{kA}' and aktion like 'aktuelles_%'"))>=5)
sql(f"update kunden_module set aktiv=false where kunden_id='{kA}' and modul_code='aktuelles'"); chk("Modul aus: Website 404",feed().status_code==404)
sql(f"update kunden_module set aktiv=true where kunden_id='{kA}' and modul_code='aktuelles'")
# --- Oberfläche (Handy)
async def ui():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (390,1280):
            ctx=await br.new_context(viewport={"width":w,"height":800},is_mobile=w<500,has_touch=w<500,bypass_csp=True); pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e))); pg.on("dialog",lambda d: asyncio.ensure_future(d.accept()))
            await pg.goto(B+"/"); await pg.fill("#e",mA); await pg.fill("#p","InhaberPasswort1"); await pg.click("#b"); await pg.wait_for_url("**/app*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true,willkommen_gesehen:true})})")
            await pg.goto(B+"/app#aktuelles"); await pg.wait_for_selector("h1:has-text('Aktuelles')",timeout=10000); await pg.wait_for_timeout(600)
            chk(f"{w}px: Seite zeigt Formular und Meldungen",await pg.locator("#aktuelles-formular").count()==1 and await pg.locator("h3:has-text('Tag der offenen Tür')").count()==1)
            await pg.fill("[aria-label=Titel]","Handy-Meldung "+str(w)); await pg.fill("[aria-label=Text]","Angelegt am Handy.")
            chk(f"{w}px: Zähler zeigt Zeichen",await pg.locator("text=/\\d+ von 60 Zeichen/").count()==1)
            await pg.locator("input[type=checkbox]").first.uncheck(); chk(f"{w}px: „Sichtbar bis“ erscheint ohne Dauerhaft",await pg.locator("[aria-label='Sichtbar bis']").is_visible())
            await pg.locator("input[type=checkbox]").first.check(); chk(f"{w}px: „Sichtbar bis“ weg bei Dauerhaft",not await pg.locator("[aria-label='Sichtbar bis']").is_visible())
            await pg.locator("button:text-is('Meldung speichern')").click(); await pg.wait_for_selector(f"h3:has-text('Handy-Meldung {w}')",timeout=8000)
            chk(f"{w}px: Meldung gespeichert und in der Liste",True)
            o=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth"); chk(f"{w}px: kein seitliches Überlaufen",o<=0,o)
            b=await pg.evaluate("[...document.querySelectorAll('button.btn')].filter(x=>x.offsetParent).map(x=>x.getBoundingClientRect().height).filter(h=>h<44).length"); chk(f"{w}px: alle Knöpfe mindestens 44 px hoch",b==0,b)
            AXE=open("/var/tmp/axe/node_modules/axe-core/axe.min.js").read(); await pg.add_script_tag(content=AXE)
            await pg.evaluate("Promise.all(document.getAnimations().filter(a=>a.effect.getComputedTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>0)))"); await pg.wait_for_timeout(500)
            v=await pg.evaluate("axe.run(document,{runOnly:['wcag2aa','wcag21aa']}).then(r=>r.violations.map(v=>v.id+' '+v.nodes[0].target.join(' ')))"); chk(f"{w}px: Barrierefreiheit",not v,v[:3])
            chk(f"{w}px: keine JavaScript-Fehler",not errs,errs); await ctx.close()
        await br.close()
asyncio.run(ui())
chk("Meldungen vom Handy sind im Feed",any(x["titel"]=="Handy-Meldung 390" for x in feed().json()["meldungen"]))
