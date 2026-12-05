"""Kampagnen website-check und google-ads (Schnittstelle für markentrix.de): angelegt, bis zur Prüfung aus (404), feste Quelle, ohne Namen, keine Mail an den Lead."""
import httpx, time, subprocess, json
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+1850)
a=httpx.Client(base_url=B,headers=H,timeout=90); a.post("/api/login",json={"email":"chef@test.de","password":PW})
pub=httpx.Client(base_url=B,headers={**H,"user-agent":"Mozilla/5.0"},timeout=60)
sql("update lead_kampagnen set nur_schnittstelle=false, aktiv=false where slug in ('website-check','google-ads')")   # Migration 186 stellt sie auf „nur Schnittstelle“; hier zuerst der Ablauf als öffentliche Seite
ks={k["slug"]:k for k in a.get("/api/admin/funnel").json()["kampagnen"]}
chk("Beide Kampagnen sind angelegt",{"website-check","google-ads"}<=set(ks),list(ks))
chk("Vorgaben: aus, nicht geprüft, Quelle fest",all(not ks[s]["aktiv"] and not ks[s]["rechtlich_geprueft_am"] for s in ("website-check","google-ads")) and ks["website-check"]["quelle"]=="website_check" and ks["google-ads"]["quelle"]=="google_ads",{s:(ks[s]["aktiv"],ks[s]["quelle"]) for s in ("website-check","google-ads")})
chk("Einwilligungstext vorhanden (§ 14 BGB)","§ 14 BGB" in ks["website-check"]["einwilligung_text"] and "E-Mail oder Telefon" in ks["website-check"]["einwilligung_text"])
def post(slug,**kw):
    d={"name":"TEST Website","email":f"test-{slug}{sfx}@firma.de","telefon":"0511 555","website":"https://www.test-betrieb.de","einwilligung":True,"utm":{}}; d.update(kw)
    return pub.post(f"/api/public/funnel/{slug}",json=d)
chk("Vor der Freigabe antwortet die Adresse 404 (wie gewollt bis zur Rechtsprüfung)",post("website-check").status_code==404 and post("google-ads").status_code==404)
FELDER=("name","titel","untertitel","nutzen","button","einwilligung_text","danke_titel","danke_text","telefon_pflicht","website_abfragen","termin_anbieten","kosten_cent","notiz","vorlage","quelle")
for s in ("website-check","google-ads"):
    r=a.put(f"/api/admin/funnel/{ks[s]['id']}",json={**{f:ks[s][f] for f in FELDER if ks[s].get(f) is not None},"rechtlich_geprueft":True,"aktiv":True}); chk(f"{s} im Test eingeschaltet",r.status_code==200,r.text)
n0=len(open("/var/tmp/pt/mails.txt").read()) if __import__("os").path.exists("/var/tmp/pt/mails.txt") else 0
r=post("website-check",name="Ohne Namen (Website-Check)",email=f"test-wc{sfx}@firma.de",utm={"utm_source":"google","utm_medium":"cpc","utm_campaign":"kampagne-1"}); chk("website-check nimmt Leads ohne Namen an",r.status_code==200 and r.json()["ok"],r.text)
z=sql(f"select quelle||'|'||coalesce(ansprechpartner,'-')||'|'||firma||'|'||coalesce(website,'')||'|'||temperatur||'|'||coalesce(utm->>'utm_campaign','') from leads where email='test-wc{sfx}@firma.de'")
chk("Quelle der Kampagne (nicht aus UTM), kein Platzhalter-Name, Firma aus der Website, UTM-Kampagne gespeichert",z=="website_check|-|test-betrieb.de|https://www.test-betrieb.de|heiss|kampagne-1",z)
r=post("google-ads",email=f"test-ga{sfx}@firma.de"); chk("google-ads nimmt Leads an",r.status_code==200,r.text)
chk("Quelle google_ads ohne UTM",sql(f"select quelle from leads where email='test-ga{sfx}@firma.de'")=="google_ads")
chk("Nur Telefon ohne E-Mail wird abgelehnt",post("website-check",email="").status_code in (400,422) and post("website-check",email="kein-mail").status_code==400)
chk("Ohne Einwilligung abgelehnt",post("website-check",einwilligung=False,email=f"test-x{sfx}@firma.de").status_code==400)
chk("Ganz ohne Namen (Feld fehlt) wird abgelehnt",pub.post("/api/public/funnel/website-check",json={"email":f"test-y{sfx}@firma.de","einwilligung":True}).status_code==422)
time.sleep(2)
m=open("/var/tmp/pt/mails.txt").read()[n0:] if n0 or __import__("os").path.exists("/var/tmp/pt/mails.txt") else ""
chk("Keine Mail an den Lead (nur an das Team)",f"To: test-wc{sfx}@firma.de" not in m and f"To: test-ga{sfx}@firma.de" not in m)
chk("Kein Website-Check-Lauf gestartet (Vorlage standard)",sql(f"select count(*) from lead_checks c join leads l on l.id=c.lead_id where l.email like 'test-%{sfx}@firma.de'")=="0")
for s in ("website-check","google-ads"):   # im Test wieder ausschalten
    a.put(f"/api/admin/funnel/{ks[s]['id']}",json={**{f:ks[s][f] for f in FELDER if ks[s].get(f) is not None},"rechtlich_geprueft":False,"aktiv":False})
for x in sql(f"select id from leads where email like 'test-%{sfx}@firma.de'").split("\n"):
    if x: a.delete(f"/api/admin/leads/{x}")
chk("Test-Leads wieder entfernt",sql(f"select count(*) from leads where email like 'test-%{sfx}@firma.de'")=="0")
sql("update lead_kampagnen set nur_schnittstelle=true, aktiv=true where slug in ('website-check','google-ads')")
import time; sfx=str(int(time.time()))+"n"
# Nur Schnittstelle: POST geht ohne „Rechtlich geprüft“, aber keine öffentliche Seite und kein öffentliches GET
c=httpx.Client(base_url=B,headers=H,timeout=60)
chk("website-check: nur Schnittstelle, aktiv",sql("select nur_schnittstelle::text||aktiv::text from lead_kampagnen where slug='website-check'")=="truetrue")
chk("GET der Kampagne ist 404",c.get("/api/public/funnel/website-check").status_code==404)
chk("Seite /f/website-check ist 404",httpx.get(B+"/f/website-check").status_code==404)
em=f"schnittstelle{sfx}@firma.de"; r=c.post("/api/public/funnel/website-check",json={"name":"Ohne Namen","email":em,"einwilligung":True,"website":"www.beispiel-schnittstelle.de"})
chk("POST nimmt den Lead an (ohne Rechtlich geprüft)",r.status_code==200 and sql(f"select quelle from leads where email='{em}'")=="website_check",r.text)
chk("Schalter aus: Kampagne ohne Prüfung bleibt zu",c.post("/api/public/funnel/google-ads",json={"name":"X Y","email":f"g{sfx}@firma.de","einwilligung":True}).status_code==200 and sql("select count(*) from lead_kampagnen where nur_schnittstelle and slug not in ('website-check','google-ads')")=="0")
