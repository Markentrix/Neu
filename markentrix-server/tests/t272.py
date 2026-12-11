"""Pflichtfragen vor dem Termin (Setter). Closer-Ablauf: Übergabetext aus dem Gesprächsbogen, Termin gehört dem Closer, Liste „Neu übergeben“ mit Wartezeit, Erinnerungen (Job), Closer-Ablauf im Lead (Oberfläche)."""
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
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+14300)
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
S,cS,sa=partner("psetter","setter"); C,cC,ca=partner("pcloser","closer")
def neuer_lead(n):
    lid=a.post("/api/admin/leads",json={"firma":f"Closer Lead {n} {sfx}","telefon":f"0513{n}{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
    sql(f"update leads set email='cl{n}{sfx}@kunde.de', ansprechpartner='Frau Muster' where id='{lid}'"); return lid
def slot(i):
    d=httpx.get(B+"/api/public/buchung/slots",headers=H).json(); alle=[s["start"] for t in d["tage"] for s in t["slots"]]; return alle[i]


l=neuer_lead(1)
bg=cS.get(f"/api/vertrieb/leads/{l}/gespraechsbogen").json()
chk("Bogen nennt drei Pflichtfragen, alle offen, Pflicht gilt für Setter",bg["pflicht"]==["verlust","wert","entscheidung"] and len(bg["fehlt"])==3 and bg["pflicht_aktiv"] is True,bg)
chk("Nur drei Fragen sind als Pflicht markiert",[f["id"] for f in bg["fragen"] if f["pflicht"]]==["verlust","wert","entscheidung"])
r=cS.post(f"/api/vertrieb/leads/{l}/termin",json={"start":slot(0),"zugestimmt":True})
chk("Ohne Pflichtfragen kein Termin (400, nennt Verlust, Wert, Entscheidung)",r.status_code==400 and all(x in r.text for x in ["Verlust","Wert","Entscheidung"]),r.text)
cS.put(f"/api/vertrieb/leads/{l}/gespraechsbogen",json={"verlust":"Anfragen gehen abends unter","W":"3000"})
bg=cS.get(f"/api/vertrieb/leads/{l}/gespraechsbogen").json()
chk("Wert zählt auch mit Zahl, Entscheidung fehlt noch",bg["fehlt"]==["Entscheidung"],bg["fehlt"])
r=cS.post(f"/api/vertrieb/leads/{l}/termin",json={"start":slot(0),"zugestimmt":True})
chk("Mit zwei von drei weiter gesperrt",r.status_code==400 and "Entscheidung" in r.text,r.text)
cS.put(f"/api/vertrieb/leads/{l}/gespraechsbogen",json={"verlust":"Anfragen gehen abends unter","W":"3000","entscheidung":"Chef allein"})
r=cS.post(f"/api/vertrieb/leads/{l}/termin",json={"start":slot(0),"zugestimmt":True})
chk("Mit drei Pflichtfragen klappt die Buchung (ohne ziel, ablauf, auffindbarkeit)",r.status_code==200,r.text)
# Closer-Rolle bleibt frei (Folgetermin)
l2=neuer_lead(2); sql(f"update leads set vertriebspartner_id='{C}', closer_id='{C}' where id='{l2}'")
bc=cC.get(f"/api/vertrieb/leads/{l2}/gespraechsbogen").json()
chk("Closer: Pflicht nicht aktiv",bc["pflicht_aktiv"] is False,bc)
r=cC.post(f"/api/vertrieb/leads/{l2}/termin",json={"start":slot(2),"zugestimmt":True})
chk("Closer kann ohne Pflichtfragen buchen",r.status_code==200,r.text)
# Oberfläche: Termin-Schritt zeigt Hinweis statt Zeiten
l3=neuer_lead(3); sql(f"update leads set wiedervorlage_am=current_date where id='{l3}'")
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":844},bypass_csp=True,has_touch=True,is_mobile=True); pg=await ctx.new_page()
        await pg.goto(B+"/"); await pg.fill("#e",sa); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*"); await pg.wait_for_timeout(1500); await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})"); await pg.wait_for_timeout(800)
        await pg.goto(B+f"/vertrieb#lead/{l3}"); await pg.reload(); await pg.wait_for_selector(".ablaufleiste",timeout=15000)
        await pg.locator(".ablaufleiste button").nth(2).click(); await pg.wait_for_timeout(1500)
        chk("Termin-Schritt: Hinweis mit offenen Pflichtfragen, keine Zeiten",await pg.locator("text=Vor dem Termin bitte noch beantworten").count()==1 and await pg.locator(".zeitenraster").count()==0)
        await pg.click("button:has-text('Zu den Fragen')"); await pg.wait_for_selector(".bogenkarte",timeout=8000)
        chk("Knopf führt zu den Fragen, Bogen nennt Pflicht",await pg.locator("text=Pflicht vor dem Termin").count()==1 and await pg.locator("text=freiwillig").count()+await pg.locator("text=Pflicht").count()>=1)
        await br.close()
asyncio.run(ui())
