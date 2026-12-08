"""Team-Übersicht, Erinnern, Rollen-Nachricht und Wochenplan, Feedback/Fokus, Wochenübersicht."""
import httpx, time, asyncio, subprocess, os, sys
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import wochenuebersicht, eignung_fragen as ef
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+4100)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
def neu(name,annehmen=True):
    adr=f"{name}{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} Test","email":adr,"status":"aktiv"}).json()["id"]
    l=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    c=None
    if annehmen:
        httpx.post(B+"/api/einladung",headers=H,json={"token":l,"password":"TeamPasswort2026xx"}); c=httpx.Client(base_url=B,headers=H,timeout=90); assert c.post("/api/login",json={"email":adr,"password":"TeamPasswort2026xx"}).status_code==200; c.post("/api/vertrieb/verpflichtung",json={"name":"Test Person","akzeptiert":True})
    return pid,adr,c
def team(): return {x["id"]:x for x in a.get("/api/admin/vertrieb/team").json()["team"]}
PA,adrA,_=neu("aaaoffen",False); PB,adrB,cB=neu("bbbstart"); PC,adrC,cC=neu("cccrolle")
sql(f"update vertriebspartner set erstellt_am=now()-interval '4 days' where id='{PA}'")
tm=team()
chk("Einladung seit 4 Tagen offen: rot mit Klartext",tm[PA]["ampel"]=="rot" and "Einladung" in tm[PA]["hinweis"] and not tm[PA]["hat_zugang"],tm[PA])
chk("Neuer Vertriebler mit offenen Startschritten: gelb",tm[PB]["ampel"]=="gelb" and "Startschritte offen" in tm[PB]["hinweis"] and tm[PB]["gesamt"]>=7,tm[PB])
ids=[x["id"] for x in a.get("/api/admin/vertrieb/team").json()["team"]]
chk("Rot steht vor Gelb in der Liste",ids.index(PA)<ids.index(PB))
chk("Vertriebler darf die Team-Übersicht nicht sehen",cB.get("/api/admin/vertrieb/team").status_code in (401,403))
sql(f"update vertriebspartner set eignung_erforderlich=true where id='{PC}'")
ant={f["id"]:max(f["optionen"],key=lambda o:o[2])[0] for f in ef.FRAGEN if f["achse"]!="closer"}
ant.update({f["id"]:min(f["optionen"],key=lambda o:o[2])[0] for f in ef.FRAGEN if f["achse"]=="closer"})
for n in ef.NEIGUNG: ant[n["id"]]=next(o[0] for o in n["optionen"] if o[2]=="setter")
ant[ef.WUNSCH["id"]]="setter"
chk("Fragebogen abgegeben",cC.post("/api/vertrieb/eignung",json={"antworten":ant}).status_code==200)
tC=team()[PC]
chk("Rolle offen: Hinweis und Vorschlag Setter sichtbar",tC["rolle_offen"] and tC["vorschlag"]=="setter" and "Rolle bestätigen" in tC["hinweis"],tC)
r=a.post(f"/api/admin/vertrieb/partner/{PB}/erinnern",json={"per_mail":False}); chk("Erinnern: Push und Glocke",r.status_code==200 and r.json()["push"],r.text)
chk("Glocke des Vertrieblers hat die Erinnerung",sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{PB}' and n.tag='erinnerung'")=="1")
chk("Zweite Erinnerung am selben Tag abgelehnt (409)",a.post(f"/api/admin/vertrieb/partner/{PB}/erinnern",json={}).status_code==409)
chk("Unbekannter Vertriebler (404)",a.post("/api/admin/vertrieb/partner/00000000-0000-0000-0000-000000000000/erinnern",json={}).status_code==404)
chk("Ohne Zugang und ohne Mail-Versand: klare Meldung (409)",a.post(f"/api/admin/vertrieb/partner/{PA}/erinnern",json={}).status_code==409)
chk("Vertriebler darf nicht erinnern",cB.post(f"/api/admin/vertrieb/partner/{PC}/erinnern",json={}).status_code in (401,403))
chk("Wochenplan ohne bestätigte Rolle (Standard Setter und Closer) vorhanden",cC.get("/api/vertrieb/startwoche").json()["plan"]["rolle"]=="beides")
chk("Admin bestätigt Setter",a.post(f"/api/admin/vertrieb/partner/{PC}/eignung/bestaetigen",json={"rolle":"setter"}).status_code==200)
chk("Rollen-Nachricht in der Glocke",sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{PC}' and n.tag='rolle'")=="1")
pl=cC.get("/api/vertrieb/startwoche").json()["plan"]
chk("Setter-Plan: Übung, 10 Anrufe, Termin, Feedback; Satz zur Rolle",pl["rolle"]=="setter" and [x["tag"] for x in pl["punkte"]]==["Tag 1","Tag 2","Tag 3","Tag 5"] and not pl["fertig"] and "Setter" in pl["titel"] and ("Fragebogen" in pl["text"] or "gemeinsam" in pl["text"]),pl)
chk("Kein Anruf bisher: nichts als erledigt gemeldet",not any(x["erledigt"] for x in pl["punkte"]))
sql(f"update vertriebspartner set uebung_am=now() where id='{PC}'")
chk("Übung erledigt wird erkannt",cC.get("/api/vertrieb/startwoche").json()["plan"]["punkte"][0]["erledigt"])
sql(f"update vertrieb_eignung set bestaetigt_am=now()-interval '15 days' where partner_id='{PC}'")
chk("Nach 14 Tagen kein Wochenplan mehr",cC.get("/api/vertrieb/startwoche").json()["plan"] is None)
sql(f"update vertrieb_eignung set bestaetigt_am=now() where partner_id='{PC}'")
chk("Unbekanntes Thema abgelehnt",a.post(f"/api/admin/vertrieb/partner/{PC}/feedback",json={"text":"x","thema":"quatsch"}).status_code==400)
chk("Leeres Feedback abgelehnt",a.post(f"/api/admin/vertrieb/partner/{PC}/feedback",json={"text":""}).status_code==422)
chk("Vertriebler darf kein Feedback schreiben",cB.post(f"/api/admin/vertrieb/partner/{PC}/feedback",json={"text":"hi"}).status_code in (401,403))
chk("Admin schreibt Feedback mit Thema",a.post(f"/api/admin/vertrieb/partner/{PC}/feedback",json={"text":"Einstieg super. Bei Preis-Einwänden zuerst nachfragen.","thema":"leitfaden"}).json()["zugestellt"])
fk=cC.get("/api/vertrieb/fokus").json()["fokus"]; chk("Vertriebler sieht Fokus mit Link, ohne Absender-Mail",fk and fk["link"]=="#leitfaden" and "@" not in str(fk) and not fk["gelesen"],fk)
chk("Anderer Vertriebler sieht fremdes Feedback nicht",cB.get("/api/vertrieb/fokus").json()["fokus"] is None)
cB.post(f"/api/vertrieb/fokus/{fk['id']}/gelesen"); chk("Fremdes Feedback kann nicht als gelesen markiert werden",not cC.get("/api/vertrieb/fokus").json()["fokus"]["gelesen"])
cC.post(f"/api/vertrieb/fokus/{fk['id']}/gelesen"); chk("Eigenes Feedback als gelesen markiert",cC.get("/api/vertrieb/fokus").json()["fokus"]["gelesen"])
chk("Feedback zählt im Wochenplan",cC.get("/api/vertrieb/startwoche").json()["plan"]["punkte"][-1]["erledigt"])
chk("Admin sieht Feedback-Liste mit gelesen-Status",a.get(f"/api/admin/vertrieb/partner/{PC}/feedback").json()["liste"][0]["gelesen_am"] is not None)
sql(f"update vertrieb_feedback set erstellt_am=now()-interval '15 days' where partner_id='{PC}'")
chk("Feedback älter als 14 Tage verschwindet vom Fokus",cC.get("/api/vertrieb/fokus").json()["fokus"] is None)
w=a.get("/api/admin/einstellungen/wochenuebersicht").json(); chk("Wochenübersicht ist standardmäßig aus",w["aktiv"] is False and w["per_mail"] is False)
chk("Wochenübersicht einschalten und wieder aus",a.put("/api/admin/einstellungen/wochenuebersicht",json={"aktiv":True,"per_mail":False}).status_code==200 and a.get("/api/admin/einstellungen/wochenuebersicht").json()["aktiv"] and a.put("/api/admin/einstellungen/wochenuebersicht",json={"aktiv":False,"per_mail":False}).status_code==200)
from app import db
db.open_pool()
from app.db import tx
with tx("system") as cur: z=wochenuebersicht.zahlen(cur,PC)
chk("Zahlen der Vorwoche sind Zahlen",all(isinstance(z[k],int) for k in ("anrufe","erreicht","termine")),z)
k,l=wochenuebersicht.text("Max Muster",{"anrufe":12,"erreicht":5,"termine":2,"fokus":"Ruhig bleiben"})
chk("Text lobt Termine, nennt Fokus, Du-Form, keine KI-Namen","2 Termine" in k and "Fokus" in k and "Hallo Max" in l and "Dein Markentrix-Team" in l and "Claude" not in l,l)
k0,_=wochenuebersicht.text("Max",{"anrufe":0,"erreicht":0,"termine":0,"fokus":None}); chk("Ohne Anrufe: freundlich statt Vorwurf","Kein Problem" in k0)
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for bw in (1280,390):
            ctx=await br.new_context(viewport={"width":bw,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
            sql(f"update vertrieb_feedback set erstellt_am=now(), gelesen_am=NULL where partner_id='{PC}'")
            await pg.goto(B+"/"); await pg.fill("#e",adrC); await pg.fill("#p","TeamPasswort2026xx"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/vertrieb#heute"); await pg.reload(); await pg.wait_for_selector("[aria-label='Dein Fokus']",timeout=10000)
            await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=10000)
            chk(f"Fokus-Karte auf Heute ({bw}px)","Preis-Einwänden" in await pg.locator("[aria-label='Dein Fokus']").inner_text())
            chk(f"Deine erste Woche mit Rolle ({bw}px)","Du startest als Setter" in await pg.locator("[aria-label='Deine erste Woche']").inner_text())
            chk(f"Kein seitliches Überlaufen ({bw}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            await pg.click("[aria-label='Dein Fokus'] button:has-text('Verstanden')"); await pg.wait_for_timeout(800)
            chk(f"Verstanden blendet die Karte aus ({bw}px)",await pg.locator("[aria-label='Dein Fokus'] button:has-text('Verstanden')").count()==0)
            chk(f"Keine JavaScript-Fehler Vertriebler ({bw}px)",not fe,fe)
            await ctx.close()
            ctx=await br.new_context(viewport={"width":bw,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
            await pg.goto(B+"/admin#vertrieb"); await pg.reload(); await pg.wait_for_selector("h2:has-text('Team: Wer steht wo?')",timeout=10000)
            await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=10000)
            tt=await pg.locator("main").inner_text()
            chk(f"Admin: Team-Karte mit Ampel und Namen ({bw}px)","Jetzt kümmern" in tt and "aaaoffen Test" in tt and "bbbstart Test" in tt)
            chk(f"Admin: Kein seitliches Überlaufen Team ({bw}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
            await pg.goto(B+"/admin#partner/"+PC); await pg.reload(); await pg.wait_for_selector("h2:has-text('Feedback und Fokus')",timeout=10000)
            chk(f"Admin: Feedback-Karte am Vertriebler ({bw}px)",await pg.locator("textarea[aria-label='Feedback']").count()==1)
            await pg.goto(B+"/admin#einstellungen"); await pg.reload(); await pg.wait_for_selector("h2:has-text('Wochenübersicht für Vertriebler')",timeout=10000)
            chk(f"Admin: Wochenübersicht in den Einstellungen ({bw}px)",True)
            chk(f"Keine JavaScript-Fehler Admin ({bw}px)",not fe,fe)
            await ctx.close()
        await br.close()
asyncio.run(ui())
for p in (PA,PB,PC): a.patch(f"/api/admin/vertrieb/partner/{p}",json={"status":"beendet"})
