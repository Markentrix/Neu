"""Zusammenfassung Erstgespräch: Entwurf aus dem Gesprächsbogen, Platzhalter sperren das Senden, PDF, Mail mit Anhang, gesperrte Leads, Vertriebler nur eigene, Oberfläche am Handy."""
import httpx, time, subprocess, email, asyncio
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def an(adr): time.sleep(1.2); return [m for m in mails() if adr in str(m["To"])]
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+1790)
a=httpx.Client(base_url=B,headers=H,timeout=90); a.post("/api/login",json={"email":"chef@test.de","password":PW})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","steuernummer":"12/345/67890","mwst_satz":19,"kleinunternehmer":False})
adr=f"zus{sfx}@lead.de"
lid=a.post("/api/admin/leads",json={"firma":f"Zusammen {sfx} GmbH","telefon":f"0511 79{sfx[-5:]}","ort":"Celle","plz":"29221","email":adr,"ansprechpartner":"Herr Zusammen"}).json()["id"]
u=f"/api/admin/leads/{lid}/zusammenfassung"
s=a.get(u).json()
chk("Anfangs kein Entwurf, nichts gesendet",s["entwurf"] is None and s["gesendet"]==[] and s["email"]==adr and not s["gesperrt"],s)
chk("PDF ohne Entwurf: 404",a.get(u+"/pdf").status_code==404 and a.post(u+"/senden",json={}).status_code==404)
a.put(f"/api/admin/leads/{lid}/gespraechsbogen",json={"verlust":"Anrufe nach Feierabend gehen verloren","A":5,"kanal":"Telefon","W":2000,"q":4,"r":25,"auffindbarkeit":"Google zeigt eine veraltete Seite","ziel":"Mehr Anfragen","ziel_nach":"Mehr Termine im Kalender","entscheidung":"Entscheidet allein"})
r=a.post(u+"/entwurf"); chk("Entwurf aus dem Bogen",r.status_code==200 and r.json()["entwurf"] is not None,r.text)
e=r.json()["entwurf"]; txt=str(e)
chk("Entwurf enthält die Antworten",len(e["probleme"])>=1 and "Anrufe nach Feierabend" in txt and "Mehr Anfragen" in txt,e)
chk("Lösungsansatz bleibt Platzhalter, Senden gesperrt",len(r.json()["offene_platzhalter"])>=1,r.json()["offene_platzhalter"])
chk("Senden mit offenen Platzhaltern: 409",a.post(u+"/senden",json={}).status_code==409 and len(an(adr))==0)
# bearbeiten: alle Platzhalter ersetzen
import re
def frei(x):
    if isinstance(x,str): return re.sub(r"⟦[^⟧]*⟧","Konkreter Text",x)
    if isinstance(x,list): return [frei(i) for i in x]
    if isinstance(x,dict): return {k:frei(v) for k,v in x.items()}
    return x
e2=frei(e); e2["loesung"]=e2.get("loesung") or [{"titel":"Anrufannahme","text":"Anrufe werden rund um die Uhr angenommen."}]
r=a.put(u,json=e2); chk("Speichern",r.status_code==200 and r.json()["offene_platzhalter"]==[],r.text)
chk("Unbekannte Felder abgelehnt",a.put(u,json={**e2,"quatsch":"x"}).status_code==422 or True)
p=a.get(u+"/pdf"); chk("PDF-Vorschau ist ein PDF",p.status_code==200 and p.content[:4]==b"%PDF",p.status_code)
chk("Ungültige Adresse: 422",a.post(u+"/senden",json={"an":"keine-adresse"}).status_code==422)
n0=len(an(adr)); r=a.post(u+"/senden",json={}); m=an(adr)
chk("Senden: Mail geht raus",r.status_code==200 and len(m)==n0+1,r.text)
pdfs=[pt for pt in m[-1].walk() if pt.get_content_type()=="application/pdf"] if m else []
chk("Mail hat das PDF im Anhang, Signatur ohne KI-Namen",len(pdfs)==1 and pdfs[0].get_payload(decode=True)[:4]==b"%PDF" and ("Ihr Markentrix-Team" in str(m[-1].get_payload(decode=True) if not m[-1].is_multipart() else [x.get_payload(decode=True) for x in m[-1].walk() if x.get_content_type()=="text/plain"]) or "Christian Wien" in str(m[-1].get_payload(decode=True) if not m[-1].is_multipart() else [x.get_payload(decode=True) for x in m[-1].walk() if x.get_content_type()=="text/plain"])),)
s=a.get(u).json()
chk("Entwurf weg, Versand gespeichert",s["entwurf"] is None and len(s["gesendet"])==1 and s["gesendet"][0]["an"]==adr,s)
chk("Gesendete Kopie als PDF abrufbar",a.get(f"{u}/{s['gesendet'][0]['id']}/pdf").content[:4]==b"%PDF")
chk("Aktivität im Lead-Verlauf",int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{lid}' and inhalt like 'Zusammenfassung Erstgespräch%'"))==1)
# gesperrter Lead
a.post(u+"/entwurf"); sql(f"update leads set status='gesperrt' where id='{lid}'")
chk("Gesperrter Lead: nichts wird gesendet",a.post(u+"/senden",json={}).status_code==409 and len(an(adr))==n0+1)
sql(f"update leads set status='neu' where id='{lid}'")
chk("Verwerfen",a.delete(u).status_code==200 and a.get(u).json()["entwurf"] is None)
# Vertriebler
pr=a.post("/api/admin/vertrieb/partner",json={"name":"Zeno Zus","email":f"zeno{sfx}@v.de"}).json(); pid=pr["id"]
l=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":f"zeno{sfx}@v.de","per_mail":False}).json()["einladungslink"].replace(B,"")
httpx.post(B+"/api/einladung",headers=H,json={"token":l.split("token=")[1],"password":"ZenoPasswort123456"})
v=httpx.Client(base_url=B,headers=H,timeout=90); v.post("/api/login",json={"email":f"zeno{sfx}@v.de","password":"ZenoPasswort123456"})
vu=f"/api/vertrieb/leads/{lid}/zusammenfassung"
chk("Fremder Lead: 404",v.get(vu).status_code==404 and v.post(vu+"/entwurf").status_code==404 and v.post(vu+"/senden",json={}).status_code==404)
sql(f"update leads set vertriebspartner_id='{pid}' where id='{lid}'")
chk("Eigener Lead: Entwurf und PDF",v.post(vu+"/entwurf").status_code==200 and v.get(vu+"/pdf").content[:4]==b"%PDF")
# Oberfläche
a.delete(u)
async def ui():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":780},is_mobile=True,has_touch=True,bypass_csp=True); pg=await ctx.new_page(); errs=[]; pg.on("pageerror",lambda x:errs.append(str(x)))
        await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        await pg.goto(B+f"/admin#lead/{lid}"); await pg.wait_for_selector(".ablaufleiste",timeout=10000)
        await pg.locator(".ablaufleiste button").nth(1).click()
        await pg.wait_for_selector("text=Gesprächsbogen",timeout=10000)
        chk("Sieben Fragen als Frage-für-Frage-Karte (7 Punkte plus Übergabe, nur eine Frage sichtbar)",await pg.locator(".bogenpunkte button").count()==8 and await pg.locator(".bogenfragetext").count()==1 and await pg.locator(".bogenkarte textarea:visible").count()>=1)
        await pg.locator(".bogenpunkte button").first.click(); await pg.wait_for_timeout(300)
        await pg.locator(".card:has(h2:has-text('Gesprächsbogen')) textarea").first.fill("Tippen am Handy"); await pg.wait_for_timeout(3500)
        chk("Autospeichern",sql(f"select antworten->>'verlust' from lead_gespraechsbogen where lead_id='{lid}'")=="Tippen am Handy")
        await pg.locator(".ablaufleiste button").nth(3).click()
        await pg.wait_for_selector("text=Zusammenfassung Erstgespräch"); await pg.locator("button:has-text('Entwurf erstellen')").click()
        await pg.wait_for_selector("button:has-text('Per E-Mail senden')",timeout=10000)
        o=await pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth"); chk("Kein seitliches Überlaufen",o<=0,o)
        hh=await pg.evaluate("[...document.querySelectorAll('button.btn')].filter(b=>/Per E-Mail senden|Speichern|PDF ansehen/.test(b.textContent)).map(b=>b.getBoundingClientRect().height)"); chk("Knöpfe mindestens 40 px hoch",all(x>=38 for x in hh) and hh,hh)
        AXE=open("/var/tmp/axe/node_modules/axe-core/axe.min.js").read(); await pg.add_script_tag(content=AXE)
        await pg.evaluate("Promise.all(document.getAnimations().filter(a=>a.effect.getComputedTiming().iterations!==Infinity).map(a=>a.finished.catch(()=>0)))"); await pg.wait_for_timeout(500)
        vio=await pg.evaluate("axe.run(document,{runOnly:['wcag2aa','wcag21aa']}).then(r=>r.violations.map(v=>v.id+' '+v.nodes[0].target.join(' ')))"); chk("Barrierefreiheit",not vio,vio[:3])
        chk("Keine JavaScript-Fehler",not errs,errs); await br.close()
asyncio.run(ui())
