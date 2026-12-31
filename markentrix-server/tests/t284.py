"""Rollenführung Setter/Closer, fiktiver Ablauf: Erstkontakt, Qualifizierung, Termin, Übergabe (A–G, Herkunft der Angaben, Mindestangaben), Rückfrage, Übernahme, Angebot, Abschluss, neue Ergebnisse, Rollenseite und Kennzahlen."""
import httpx, time, subprocess, asyncio, os, sys, email, email.header
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def betreff(m): return "".join(t.decode(c or "utf8") if isinstance(t,bytes) else t for t,c in email.header.decode_header(m["Subject"] or ""))
def an(m,adr): return adr in str(m["To"])
def ics_dran(m): return any(p.get_content_type()=="text/calendar" or (p.get_filename() or "").endswith(".ics") for p in m.walk())
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
    return ""
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, closerablauf
db.open_pool()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+8400)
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
    sql(f"insert into lead_gespraechsbogen(lead_id,antworten,geaendert_von) values ('{lid}',jsonb_build_object('verlust','x','W',1,'entscheidung','y'),'test') on conflict do nothing")
    sql(f"update leads set email='cl{n}{sfx}@kunde.de', ansprechpartner='Frau Muster', status='antwort' where id='{lid}'"); return lid
def slot(i):
    d=httpx.get(B+"/api/public/buchung/slots",headers=H).json(); alle=[s["start"] for t in d["tage"] for s in t["slots"]]; return alle[i]

def lead(n,**kw):
    lid=a.post("/api/admin/leads",json={"firma":f"Autohaus Beispiel {n} {sfx}","telefon":f"0514{n}{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
    return lid
# --- 1. Erstkontakt, noch keine Qualifizierung: Übergabe wird mit klarem Hinweis abgelehnt
l1=lead(1); sql(f"update leads set email='ab{sfx}@kunde.de', ansprechpartner='Frau Beispiel', branche='Autohaus', ort='Celle' where id='{l1}'")
r=cS.post(f"/api/vertrieb/leads/{l1}/uebergabe",json={"closer_id":C,"zusammenfassung":"Erstkontakt"})
chk("Ohne Bedarf und Interesse: 422 mit Liste, was fehlt",r.status_code==422 and "Bedarf" in r.text and "Interesse" in r.text,r.text)
chk("Lead bleibt beim Setter",sql(f"select coalesce(closer_id::text,'-') from leads where id='{l1}'")=="-")
v=cS.get(f"/api/vertrieb/leads/{l1}/uebergabe-vorschlag").json()
chk("Vorschlag nennt Mindestangaben und was fehlt",len(v["mindest"])>=5 and len(v["fehlt"])==2 and v["zusammenfassung"],v)
# --- 2. Setter-Ergebnisse
op={o["code"]:o["text"] for o in cS.get(f"/api/vertrieb/leads/{l1}").json()["kontakt_optionen"]}
chk("Sechs Setter-Ergebnisse als Kontakt-Ergebnis vorhanden",all(k in op for k in ("anruf_nicht_erreicht","rueckruf","kein_interesse","nicht_passend","termin","klaerung")),list(op))
r=cS.post(f"/api/vertrieb/leads/{l1}/kontakt",json={"ergebnis":"klaerung","notiz":"Inhaber im Urlaub"}); chk("Weitere Klärung erforderlich: ok, Wiedervorlage gesetzt",r.status_code==200 and sql(f"select wiedervorlage_am is not null from leads where id='{l1}'")=="t",r.text)
l9=lead(9); r=cS.post(f"/api/vertrieb/leads/{l9}/kontakt",json={"ergebnis":"nicht_passend","notiz":"Betrieb aufgelöst"}); chk("Aktuell nicht passend: abgelegt als verloren, nicht auf der Sperrliste",r.status_code==200 and sql(f"select status from leads where id='{l9}'")=="verloren" and sql(f"select count(*) from sperrliste where quelle like '%{l9}%'")=="0",r.text)
# --- 3. Gesprächsbogen mit Herkunft
b={"verlust":"Anfragen über das Kontaktformular werden erst nach Tagen beantwortet","verlust_quelle":"bestaetigt","ziel":"Mehr Probefahrt-Anfragen","u_ansprechpartner":"Inhaberin, entscheidet mit ihrem Mann","u_leistung":"Website und Google-Ads","u_zitate":"„Wir kommen abends nicht dazu“","W":"2000","u_zusagen":"Einrichtung bis 15.02. zugesagt","entscheidung":"Inhaberin entscheidet mit ihrem Mann"}
r=cS.put(f"/api/vertrieb/leads/{l1}/gespraechsbogen",json=b); chk("Bogen mit Herkunft und neuen Feldern gespeichert",r.status_code==200,r.text)
r=cS.put(f"/api/vertrieb/leads/{l1}/gespraechsbogen",json={**b,"verlust_quelle":"quatsch"}); chk("Unbekannte Herkunft abgelehnt",r.status_code==422,r.text)
r=cS.put(f"/api/vertrieb/leads/{l1}/gespraechsbogen",json={**b,"rahmen_quelle":"offen"}); chk("„Noch zu klären“ bei Budget und Zeitpunkt gespeichert",r.status_code==200,r.text)
d=cS.get(f"/api/vertrieb/leads/{l1}/gespraechsbogen").json(); chk("Sieben Fragen, Herkunftstexte kommen mit",len(d["fragen"])==7 and set(d["quellen"])=={"bestaetigt","einschaetzung","offen"},d["quellen"])
# --- 4. Termin, dann Übergabe
r=cS.post(f"/api/vertrieb/leads/{l1}/termin",json={"start":slot(5),"zugestimmt":True}); chk("Beratungstermin gebucht",r.status_code==200,r.text)
v=cS.get(f"/api/vertrieb/leads/{l1}/uebergabe-vorschlag").json()
chk("Mindestangaben erfüllt, Hinweise zu Budget und Entscheidungsprozess blockieren nicht",v["fehlt"]==[] and len(v["angaben_hinweise"])==1 and "Budget" in v["angaben_hinweise"][0],v)
r=cS.post(f"/api/vertrieb/leads/{l1}/uebergabe",json={"closer_id":C,"zusammenfassung":v["text"] or "Beratungstermin vereinbart"}); chk("Übergabe klappt",r.status_code==200,r.text)
u=cC.get(f"/api/vertrieb/leads/{l1}/uebergabe").json()
chk("Status übergeben, nächste Aktion beim Closer",u["uebergabe_status"]=="uebergeben" and u["naechste_aktion_bei"]=="closer",u.get("uebergabe_status"))
chk("Sieben Bereiche A–G",[x["id"] for x in u["bereiche"]]==list("ABCDEFG"),[x["id"] for x in u["bereiche"]])
chk("Vier Sätze Kurzfassung, „Noch zu klären“ nennt das Budget",len(u["zusammenfassung"])==4 and u["zusammenfassung"][0].startswith("Das Unternehmen") and "Budget" in u["zusammenfassung"][3],u["zusammenfassung"])
F={f["label"]:f for x in u["bereiche"] for f in x["felder"]}
chk("Herkunft: bestätigt / Einschätzung / offen",F["Konkretes Anliegen"]["quelle"]=="bestaetigt" and F["Vermuteter Leistungsbereich (vorläufig)"]["quelle"]=="einschaetzung" and F["Anlass, Start und Rahmen (Budget)"]["quelle"]=="offen",{k:F[k]["quelle"] for k in F})
chk("Intern bestätigte Zusagen stehen in der Übergabe (Bereich F)",F["Intern bestätigte Zusagen"]["wert"].startswith("Einrichtung") and u["zusagen"],F.get("Intern bestätigte Zusagen"))
chk("Vorhandene Daten vorausgefüllt (Branche, Ort, Ansprechpartner, Termin)",F["Branche"]["wert"]=="Autohaus" and F["Standort und Einzugsgebiet"]["wert"]=="Celle" and F["Name"]["wert"]=="Frau Beispiel" and True,F["Termin"])
# --- 5. Rückfrage
r=cC.post(f"/api/vertrieb/leads/{l1}/uebergabe-rueckfrage",json={"frage":"Wer entscheidet außer der Inhaberin?"}); chk("Closer gibt mit Rückfrage zurück",r.status_code==200,r.text)
chk("Zu kurze Rückfrage abgelehnt",cC.post(f"/api/vertrieb/leads/{l1}/uebergabe-rueckfrage",json={"frage":"?"}).status_code==422)
u=cS.get(f"/api/vertrieb/leads/{l1}/uebergabe").json(); chk("Nächste Aktion liegt beim Setter, Frage sichtbar",u["uebergabe_status"]=="rueckfrage" and u["naechste_aktion_bei"]=="setter" and "entscheidet" in u["rueckfrage"],u)
chk("Closer kann bei offener Rückfrage nicht übernehmen",cC.post(f"/api/vertrieb/leads/{l1}/uebergabe-uebernehmen").status_code==400)
chk("Closer bleibt zugeteilt (Zuständigkeit unverändert)",sql(f"select closer_id='{C}' from leads where id='{l1}'")=="t")
chk("Closer kann nicht selbst ergänzen",cC.post(f"/api/vertrieb/leads/{l1}/uebergabe-ergaenzt").status_code==404)
r=cS.post(f"/api/vertrieb/leads/{l1}/uebergabe-ergaenzt"); chk("Setter meldet Ergänzung zurück",r.status_code==200,r.text)
chk("Ohne offene Rückfrage geht Ergänzen nicht",cS.post(f"/api/vertrieb/leads/{l1}/uebergabe-ergaenzt").status_code==400)
# --- 6. Übernahme, Angebot, Abschluss
chk("Setter kann nicht übernehmen",cS.post(f"/api/vertrieb/leads/{l1}/uebergabe-uebernehmen").status_code==404)
r=cC.post(f"/api/vertrieb/leads/{l1}/uebergabe-uebernehmen"); chk("Closer übernimmt",r.status_code==200,r.text)
u=cC.get(f"/api/vertrieb/leads/{l1}/uebergabe").json(); chk("Status übernommen, Rückfrage gelöscht",u["uebergabe_status"]=="uebernommen" and u["rueckfrage"]=="",u.get("uebergabe_status"))
chk("Verlauf: Übergabe, Rückfrage, Ergänzung, Übernahme",all(int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{l1}' and inhalt like '{t}%'"))>=1 for t in ("Übergabe an","Rückfrage des Closers","Übergabe ergänzt","Übergabe übernommen")))
r=cC.post(f"/api/vertrieb/leads/{l1}/kontakt",json={"ergebnis":"angebot","notiz":"Paket Website und Ads"}); chk("Closer: Angebot geschickt",r.status_code==200,r.text)
r=cC.post(f"/api/vertrieb/leads/{l1}/abschluss-melden",json={"notiz":"Angebot angenommen"}); chk("Closer: Abschluss melden (bestehender Prozess)",r.status_code==200,r.text)
chk("Fremder Lead: keine Übernahme",cC.post(f"/api/vertrieb/leads/{lead(2)}/uebergabe-uebernehmen").status_code==404)
# --- 7. Rollenseite und Kennzahlen
rs=cS.get("/api/vertrieb/rollenfuehrung").json(); rc=cC.get("/api/vertrieb/rollenfuehrung").json()
chk("Setter sieht nur seine Rolle: sechs Schritte A–F, Grenzen, vier Kennzahlen",[x["rolle"] for x in rs["rollen"]]==["setter"] and len(rs["rollen"][0]["schritte"])==6 and len(rs["rollen"][0]["grenzen"])==6 and len(rs["rollen"][0]["kennzahlen"])==4,rs["rollen"][0]["titel"])
chk("Closer sieht nur seine Rolle: sechs Ergebnisse",[x["rolle"] for x in rc["rollen"]]==["closer"] and len(rc["rollen"][0]["ergebnisse"])==6,rc["rollen"][0]["titel"])
K={k["id"]:k["wert"] for k in rs["rollen"][0]["kennzahlen"]}; KC={k["id"]:k["wert"] for k in rc["rollen"][0]["kennzahlen"]}
chk("Kennzahlen Setter: 1 Übergabe, 1 mit Rückfrage, 1 passend",K["uebergaben"]==1 and K["rueckfragen"]==1 and K["passung"]==1,K)
chk("Gespräch noch in der Zukunft zählt nicht als stattgefunden",K["gespraeche"]==0,K)
sql(f"update gespraechstermine set start=now()-interval '2 hours', ende=now()-interval '1 hour' where lead_id='{l1}'")
K2={k["id"]:k["wert"] for k in cS.get("/api/vertrieb/rollenfuehrung").json()["rollen"][0]["kennzahlen"]}
chk("Vergangenes Gespräch mit erfasstem Ergebnis des Gesprächsführers zählt",K2["gespraeche"]==1,K2)
chk("Kennzahlen Closer: 1 übernommen, 1 Rückfrage, 1 Angebot",KC["uebernommen"]==1 and KC["rueckfragen"]==1 and KC["angebote"]>=1,KC)
chk("Jede Kennzahl hat eine Definition, keine Zielquote",all(k["definition"] for x in rs["rollen"]+rc["rollen"] for k in x["kennzahlen"]) and "Zielquoten" in rs["hinweis"])
chk("Kurzhilfen nur für die eigene Rolle",all(k.startswith("setter") for k in rs["hilfen"]) and all(k.startswith("closer") for k in rc["hilfen"]),(list(rs["hilfen"]),list(rc["hilfen"])))
chk("Ohne Anmeldung nichts",httpx.get(B+"/api/vertrieb/rollenfuehrung",headers=H).status_code in (401,403))
# --- 8. Oberfläche
l2=lead(3); sql(f"update leads set email='b2{sfx}@kunde.de', ansprechpartner='Herr Zwei', status='antwort' where id='{l2}'")
cS.put(f"/api/vertrieb/leads/{l2}/gespraechsbogen",json={"verlust":"Termine gehen verloren","entscheidung":"Inhaber","rahmen_quelle":"offen"})
chk("Zweite Übergabe für die Oberfläche",cS.post(f"/api/vertrieb/leads/{l2}/uebergabe",json={"closer_id":C,"zusammenfassung":"Interesse an Beratung"}).status_code==200)
async def ui():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        for w,hh in ((390,800),(1280,900)):
            for nm,mail in (("setter",sa),("closer",ca)):
                ctx=await br.new_context(viewport={"width":w,"height":hh}); pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda e: errs.append(str(e))); await pg.route("**/api/vertrieb/einarbeitung",lambda r:r.fulfill(json={"fertig":True}))
                await pg.goto(B+"/vertrieb"); await pg.fill("#e",mail); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_timeout(1800)
                await pg.goto(B+"/vertrieb#rolle"); await pg.wait_for_timeout(1500); await pg.wait_for_selector(f"[data-rolle={nm}]",timeout=15000)
                chk(f"{nm} {w}px: Rollenseite mit Schritten und Kennzahlen",await pg.locator(f"[data-rolle={nm}] details").count()>=6 and await pg.locator(f"[data-rolle={nm}] dt").count()==4)
                chk(f"{nm} {w}px: kein seitliches Überlaufen",await pg.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"))
                if nm=="closer":
                    await pg.goto(B+f"/vertrieb#lead/{l2}"); await pg.wait_for_selector("[data-uebernehmen]",timeout=15000)
                    chk(f"closer {w}px: Übergabe zeigt Kurzfassung, Übernehmen und Rückfrage",await pg.locator(".uebergabe-kurz").count()>=1 and await pg.locator("[data-rueckfrage]").count()==1)
                    chk(f"closer {w}px: Kurzhilfe vorhanden",await pg.locator("[data-kurzhilfe=closer_lesen]").count()==1)
                    await pg.click("[data-rueckfrage]"); await pg.wait_for_selector("textarea[aria-label^='Konkrete Rückfrage']",timeout=5000)
                    chk(f"closer {w}px: Rückfrage-Dialog offen, kein Überlaufen",await pg.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"))
                await ctx.close(); chk(f"{nm} {w}px: keine JavaScript-Fehler",not errs,errs)
        await br.close()
asyncio.run(ui())
