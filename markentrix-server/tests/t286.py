"""Übergabe in der Kundenakte: nach „Zu Kunde machen“ zeigt die Akte (Übersicht) die strukturierte Übergabe samt „Intern bestätigte Zusagen“."""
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
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+8600)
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
lid=a.post("/api/admin/leads",json={"firma":f"Akte Übergabe {sfx}","telefon":f"0517{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
sql(f"update leads set email='ak{sfx}@kunde.de', ansprechpartner='Frau Akte', status='antwort', closer_id='{C}' where id='{lid}'")
r=cC.put(f"/api/vertrieb/leads/{lid}/gespraechsbogen",json={"verlust":"Anfragen gehen verloren","entscheidung":"Inhaberin","u_zusagen":"Einrichtung bis 15.02. intern zugesagt"}); chk("Bogen mit Zusage gespeichert",r.status_code==200,r.text)
r=a.post(f"/api/admin/leads/{lid}/zu-kunde",json={"paket_code":"KI_ONE","beginn":"2026-08-01"}); chk("Lead wird Kunde",r.status_code==200,r.text)
kid=sql(f"select kunden_id from leads where id='{lid}'")
j=a.get(f"/api/admin/kunden/{kid}/uebergabe").json()
F={f["label"]:f for b in (j["uebergabe"] or {}).get("bereiche",[]) for f in b["felder"]}
chk("API: Kundenakte hat die Übergabe mit Zusage in Bereich F",F.get("Intern bestätigte Zusagen",{}).get("wert","").startswith("Einrichtung bis 15.02."),list(F))
async def ui():
    async with async_playwright() as p:
        br=await p.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":844}); pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
        await pg.goto(B+"/admin"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",open("/var/tmp/pt/adminpw").read().strip()); await pg.click("#b"); await pg.wait_for_timeout(2000)
        await pg.goto(B+f"/admin#kunde/{kid}"); await pg.wait_for_selector(".kundenreiter",timeout=15000); await pg.wait_for_timeout(1500)
        t=await pg.locator("main").inner_text()
        chk("Kundenakte (Übersicht) zeigt „Übergabe aus dem Vertrieb“",("Übergabe aus dem Vertrieb" in t),t[:200])
        chk("Kundenakte zeigt die intern bestätigte Zusage",("Intern bestätigte Zusagen" in t and "Einrichtung bis 15.02. intern zugesagt" in t))
        chk("Kein Hinweis „Nächste Aktion liegt beim Closer“ in der Kundenakte",("Nächste Aktion:" not in t),"")
        chk("Kein JavaScript-Fehler",not errs,errs); await br.close()
asyncio.run(ui())
