"""Closer-Ablauf: Übergabetext aus dem Gesprächsbogen, Termin gehört dem Closer, Liste „Neu übergeben“ mit Wartezeit, Erinnerungen (Job), Closer-Ablauf im Lead (Oberfläche)."""
import httpx, time, subprocess, asyncio, os, sys, email
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, closerablauf
db.open_pool()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+5300)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
E={"aktiv":True,"dauer":30,"tage":14,"von":"09:00","bis":"17:00","wochentage":[1,2,3,4,5,6,7],"vorlauf_std":0,"ort":"Telefon","erlaubte_seiten":"markentrix.de, www.markentrix.de"}
assert a.put("/api/admin/einstellungen/buchung",json=E).status_code==200
a.put("/api/admin/einstellungen/uebergabe",json={"aktiv":True})
def partner(name,rolle):
    adr=f"{name}{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} Test","email":adr,"status":"aktiv"}).json()["id"]
    sql(f"update vertriebspartner set unterrolle='{rolle}', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
    t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"}); c=httpx.Client(base_url=B,headers=H,timeout=90)
    assert c.post("/api/login",json={"email":adr,"password":"CloserPasswort2026x"}).status_code==200
    return pid,c,adr
S,cS,sa=partner("csetter","setter"); C,cC,ca=partner("ccloser","closer")
def neuer_lead(n):
    lid=a.post("/api/admin/leads",json={"firma":f"Closer Lead {n} {sfx}","telefon":f"0513{n}{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
    sql(f"update leads set email='cl{n}{sfx}@kunde.de', ansprechpartner='Frau Muster' where id='{lid}'"); return lid
def slot(i):
    d=httpx.get(B+"/api/public/buchung/slots",headers=H).json(); alle=[s["start"] for t in d["tage"] for s in t["slots"]]; return alle[i]

# --- Vorschlag aus dem Bogen
l1=neuer_lead(1)
v0=cS.get(f"/api/vertrieb/leads/{l1}/uebergabe-vorschlag").json()
chk("Ohne Bogen und Termin: Text leer, zwei Hinweise",v0["text"]=="" and len(v0["hinweise"])==2,v0)
r=cS.put(f"/api/vertrieb/leads/{l1}/gespraechsbogen",json={"verlust":"Anfragen gehen abends unter","A":"6","ziel":"Mehr Aufträge ohne Telefonstress","entscheidung":"Chef entscheidet allein","u_gesehen":"Abends geht keiner ran","u_zitate":"Ich komme nicht hinterher","u_einwaende":"Zu teuer","u_hinweise":"Nur vormittags erreichbar"}); chk("Bogen gespeichert",r.status_code==200,r.text)
r=cS.post(f"/api/vertrieb/leads/{l1}/termin",json={"start":slot(3),"zugestimmt":True}); chk("Setter bucht Termin (noch ohne Closer)",r.status_code==200 and r.json().get("closer") is None,r.text)
chk("Termin ohne Closer",sql(f"select coalesce(closer_id::text,'-') from gespraechstermine where lead_id='{l1}' and status='gebucht'")=="-")
v=cS.get(f"/api/vertrieb/leads/{l1}/uebergabe-vorschlag").json()
chk("Vorschlag enthält Termin, Verlust, Ziel, Einwände und Hinweise",all(x in v["text"] for x in ("Termin:","Verlust:","Ziel:","Einwände: Zu teuer","Hinweise: Nur vormittags","Gesehen: Abends geht keiner ran")),v)
chk("Vorschlag höchstens 1000 Zeichen, keine Hinweise nötig",len(v["text"])<=1000 and v["hinweise"]==[],v)
lang="x"*1900; cS.put(f"/api/vertrieb/leads/{l1}/gespraechsbogen",json={"u_hinweise":lang,"u_einwaende":lang,"u_zitate":lang,"u_gesehen":lang}); v2=cS.get(f"/api/vertrieb/leads/{l1}/uebergabe-vorschlag").json()
chk("Auch bei sehr langen Antworten höchstens 1000 Zeichen",len(v2["text"])<=1000,len(v2["text"]))
cS.put(f"/api/vertrieb/leads/{l1}/gespraechsbogen",json={"verlust":"Anfragen gehen abends unter","ziel":"Mehr Aufträge ohne Telefonstress","u_gesehen":"Abends geht keiner ran","u_hinweise":"Nur vormittags erreichbar","u_einwaende":"Zu teuer","u_zitate":"","entscheidung":"Chef entscheidet allein"})
chk("Fremder Vertriebler kommt nicht an den Vorschlag",cC.get(f"/api/vertrieb/leads/{l1}/uebergabe-vorschlag").status_code==404)
chk("Ohne Anmeldung nichts",httpx.get(B+"/api/vertrieb/leads/"+l1+"/uebergabe-vorschlag",headers=H).status_code in (401,403))

# --- Übergabe: Termin geht zum Closer
r=cS.post(f"/api/vertrieb/leads/{l1}/uebergabe",json={"closer_id":C,"zusammenfassung":v["text"]}); chk("Übergabe klappt, Termin zugeordnet",r.status_code==200 and r.json()["termine"]==1,r.text)
chk("Termin gehört dem Closer",sql(f"select closer_id from gespraechstermine where lead_id='{l1}' and status='gebucht'")==C)
chk("Zuteilung gemerkt, noch nicht gesehen",sql(f"select closer_zugeteilt_am is not null and closer_gesehen_am is null and not uebergabe_erinnert from leads where id='{l1}'")=="t")
u=cC.get("/api/vertrieb/closer/uebersicht").json()
chk("Closer sieht den Lead unter „Neu übergeben“ mit Setter und Termin",any(x["id"]==l1 and x["setter"]=="csetter Test" and x["termin"] and x["wartet_stunden"]==0 for x in u["neu"]),u)
chk("Gespräch steht in „deine nächsten Gespräche“",any(x["id"]==l1 for x in u["kommend"]),u)
chk("Setter hat keine Closer-Liste",cS.get("/api/vertrieb/closer/uebersicht").json()=={"neu":[],"ergebnis_offen":[],"kommend":[]})
dS=cS.get(f"/api/vertrieb/leads/{l1}").json(); chk("Setter sieht Rolle „setter“",dS["rolle"]=="setter",dS.get("rolle"))
chk("Setter öffnet den Lead: nicht „gesehen“",sql(f"select closer_gesehen_am is null from leads where id='{l1}'")=="t")
dC=cC.get(f"/api/vertrieb/leads/{l1}").json(); chk("Closer sieht Rolle „closer“",dC["rolle"]=="closer",dC.get("rolle"))
chk("Closer öffnet den Lead: gesehen",sql(f"select closer_gesehen_am is not null from leads where id='{l1}'")=="t")
chk("Interne Felder nicht in der Antwort",not any(k in dC["lead"] for k in ("closer_gesehen_am","uebergabe_erinnert","vertriebspartner_id")),list(dC["lead"]))
chk("Liste „Neu übergeben“ nun leer",not any(x["id"]==l1 for x in cC.get("/api/vertrieb/closer/uebersicht").json()["neu"]))

# --- Termin bei bereits zugeteiltem Closer
l2=neuer_lead(2); assert a.put(f"/api/admin/leads/{l2}/closer",json={"closer_id":C}).status_code==200
chk("Admin-Zuteilung: Closer noch nicht gesehen",sql(f"select closer_gesehen_am is null and closer_zugeteilt_am is not null from leads where id='{l2}'")=="t")
vor=len(mails()); r=cS.post(f"/api/vertrieb/leads/{l2}/termin",json={"start":slot(5),"zugestimmt":True}); chk("Setter bucht, Closer wird genannt",r.status_code==200 and r.json()["closer"]=="ccloser Test",r.text)
chk("Termin gehört dem Closer",sql(f"select closer_id from gespraechstermine where lead_id='{l2}' and status='gebucht'")==C)
time.sleep(2); chk("Closer bekommt die Terminmail",any(ca in str(m["To"]) for m in mails()[vor:]),[str(m["To"]) for m in mails()[vor:]])
chk("Closer-Glocke: neues Gespräch",int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{C}' and n.titel='Neues Gespräch für dich'") or 0)>=1)
a.put(f"/api/admin/leads/{l2}/closer",json={"closer_id":None}); chk("Closer entfernt: Termin wieder ohne Closer",sql(f"select coalesce(closer_id::text,'-') from gespraechstermine where lead_id='{l2}' and status='gebucht'")=="-")

# --- Erinnerungen (Job)
l3=neuer_lead(3); a.put(f"/api/admin/leads/{l3}/closer",json={"closer_id":C})
sql(f"update leads set closer_zugeteilt_am=now()-interval '5 hours' where id='{l3}'")
n0=lambda: int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{C}' and n.titel='Übergabe wartet auf dich'") or 0)
closerablauf.auto_lauf(stunde=22); chk("Nachts keine Meldung",n0()==0 and sql(f"select uebergabe_erinnert from leads where id='{l3}'")=="f")
closerablauf.auto_lauf(stunde=10); chk("Übergabe seit 5 Stunden ungesehen: Meldung an den Closer",n0()==1)
closerablauf.auto_lauf(stunde=10); chk("Nicht zweimal",n0()==1)
sql(f"update leads set status='termin', closer_gesehen_am=now() where id='{l1}'")
sql(f"update gespraechstermine set start=now()-interval '3 hours', ende=now()-interval '150 minutes', nachgefragt=false where lead_id='{l1}' and status='gebucht'")
u=cC.get("/api/vertrieb/closer/uebersicht").json(); chk("Gespräch war, Ergebnis fehlt: steht in der Liste",any(x["id"]==l1 for x in u["ergebnis_offen"]),u)
m0=lambda: int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{C}' and n.titel='Gespräch war: Ergebnis eintragen'") or 0)
closerablauf.auto_lauf(stunde=10); chk("Meldung an den Closer zum Ergebnis",m0()==1)
closerablauf.auto_lauf(stunde=10); chk("Nur einmal",m0()==1 and sql(f"select nachgefragt from gespraechstermine where lead_id='{l1}' and status='gebucht'")=="t")
cC.post(f"/api/vertrieb/leads/{l1}/kontakt",json={"ergebnis":"kein_interesse"})
chk("Nach festgehaltenem Ergebnis nicht mehr in der Liste",not any(x["id"]==l1 for x in cC.get("/api/vertrieb/closer/uebersicht").json()["ergebnis_offen"]))

# --- Oberfläche: Closer-Ablauf und Setter-Ablauf
l4=neuer_lead(4); a.put(f"/api/admin/leads/{l4}/closer",json={"closer_id":C}); cS.post(f"/api/vertrieb/leads/{l4}/uebergabe",json={"closer_id":C,"zusammenfassung":"Chef will Angebot, Rückruf Dienstag"})
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (1280,390):
            for wer,adr,lid in (("closer",ca,l4),("setter",sa,l4)):
                ctx=await br.new_context(viewport={"width":w,"height":850},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
                pg.on("response",lambda r: fe.append(f"HTTP {r.status} {r.url}") if r.status>=500 else None)
                await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
                await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
                if wer=="closer":
                    await pg.goto(B+"/vertrieb#heute"); await pg.reload(); await pg.wait_for_selector("#closerkarte",timeout=10000)
                    chk(f"Heute zeigt „Als Closer“ mit dem Lead ({w}px)",await pg.locator("#closerkarte a.neuuebergeben").count()>=1)
                    chk(f"Kein seitliches Überlaufen Heute ({w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
                await pg.goto(B+f"/vertrieb#lead/{lid}"); await pg.reload(); await pg.wait_for_selector("ol.ablaufleiste",timeout=10000)
                titel=await pg.locator("ol.ablaufleiste .txt").all_inner_texts()
                if wer=="closer":
                    chk(f"Closer-Ablauf hat vier Schritte ({w}px)",titel==["Übergabe lesen","Gespräch","Ergebnis","Abschluss"],titel)
                    await pg.wait_for_selector("text=Notiz vom Setter",timeout=10000)
                    chk(f"Notiz vom Setter steht oben ({w}px)",await pg.locator("text=Chef will Angebot, Rückruf Dienstag").count()>=1)
                    await pg.click("button:has-text('Weiter: Gespräch')"); await pg.wait_for_selector("h2:has-text('Gesprächsbogen'), .card:has(textarea)",timeout=10000)
                    await pg.click("ol.ablaufleiste button:has-text('Ergebnis')"); await pg.wait_for_selector("text=Wie ist das Gespräch gelaufen?",timeout=10000)
                    chk(f"Ergebnis-Schritt zeigt Angebotsknopf ({w}px)",await pg.locator("button:has-text('Angebot erstellen oder Folgetermin buchen')").count()==1)
                else:
                    chk(f"Setter-Ablauf bleibt: Anrufen bis Abschluss ({w}px)",titel==["Anrufen","Fragen","Termin","Abschluss"],titel)
                chk(f"Kein seitliches Überlaufen Lead ({wer}, {w}px)",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
                chk(f"Keine JavaScript- oder Serverfehler ({wer}, {w}px)",not fe,fe)
                await ctx.close()
        await br.close()
asyncio.run(ui())
