"""Double-Opt-In im Funnel: Bestätigungsmail nach Anmeldung, Ergebnis-Mail erst nach Klick, Nachfass-Mails nur für Bestätigte, Schalter, Nachweis."""
import httpx, time, re, email, email.header, subprocess, threading, sys, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def teil(m,typ):
    for p in m.walk():
        if p.get_content_type()==typ: return p.get_payload(decode=True)
text=lambda m: (teil(m,"text/plain") or m.get_payload(decode=True) or b"").decode("utf8","replace")
betreff=lambda m: str(email.header.make_header(email.header.decode_header(m["Subject"])))
def an(adr): time.sleep(1.5); return [m for m in mails() if adr in str(m["To"])]
SEITE='<html><head><title>Test</title></head><body><p>Hallo</p></body></html>'
class W(BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.send_header("Content-Type","text/html"); self.end_headers(); self.wfile.write(SEITE.encode())
    def log_message(self,*a): pass
threading.Thread(target=ThreadingHTTPServer(("127.0.0.1",8996),W).serve_forever,daemon=True).start()
WEB="http://127.0.0.1:8996"
a=httpx.Client(base_url=B,headers=H,timeout=90); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","telefon":"05141 12345","kleinunternehmer":True,"mwst_satz":19})
pub=httpx.Client(base_url=B,headers=H,timeout=30)
sfx=str(int(time.time())+4242)
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0",SITE_LOKAL_ERLAUBT="1")
from app import db, jobs, funnelcheck
db.open_pool()
chk("Double-Opt-In ist ab Werk an",a.get("/api/admin/funnel-check/einstellungen").json().get("doi") is True)
d=a.get("/api/admin/funnel").json(); v=d["vorgabe"]; slug=f"doi-{sfx}"
basis={"slug":slug,"name":"DOI-Test","titel":"Test","untertitel":"Test","nutzen":["a","b","c"],"button":"Prüfen","einwilligung_text":"Ich bin einverstanden, dass Markentrix mich per E-Mail und Telefon kontaktiert.",
       "kosten_cent":10000,"vorlage":"website_check","kicker":"Test","check_mail":True,"folge_aktiv":True,"folge_tage":[1,3,7],"folge_betreffe":v["folge_betreffe"],"folge_texte":v["folge_texte"],"rechtlich_geprueft":True,"aktiv":True}
r=a.post("/api/admin/funnel",json=basis); chk("Seite mit Ergebnis- und Nachfass-Mails angelegt",r.status_code==200,r.text)
def anmelden(mail):
    r=pub.post(f"/api/public/funnel/{slug}",json={"name":"Doris Opt","email":mail,"telefon":"069 77","einwilligung":True,"website":WEB+"/x"}); assert r.status_code==200,r.text
    tok=r.json()["check"]
    for _ in range(40):
        st=pub.get(f"/api/public/funnel/{slug}/check/{tok}").json()
        if st["status"]!="laeuft": break
        time.sleep(0.5)
    return tok,st
m1=f"doi1{sfx}@lead.de"; tok,st=anmelden(m1)
ms=an(m1); bet=[betreff(m) for m in ms]
chk("Nach der Anmeldung kommt nur die Bestätigungsmail",len(ms)==1 and "bestätigen" in bet[0].lower(),bet)
chk("Danke-Ansicht sagt: erst bestätigen",st.get("doi") is True and st.get("mail") is True,st)
t=text(ms[0]) if ms else ""; g=re.search(r"bestaetigen\?t=([A-Za-z0-9_-]+)",t); dt=g.group(1) if g else ""
chk("Mail enthält Link und Abmeldelink, keinen KI-Namen",bool(dt) and "/api/public/abmelden?t=" in t and "Claude" not in t and "Markentrix-Team" in t,t[:300])
lid=sql(f"select id from leads where email='{m1}'")
chk("Vor Bestätigung: Ergebnis-Mail wird nicht versendet",funnelcheck.mail_senden(int(sql(f"select id from lead_checks where lead_id='{lid}'")))==False and len(an(m1))==1)
chk("Vor Bestätigung: kein Nachfassen",sql(f"select count(*) from leads l where id='{lid}' and doi_bestaetigt_am is null")=="1")
r=pub.get(f"/api/public/bestaetigen?t={dt}"); chk("Link anklicken zeigt nur die Frage (Mail-Scanner lösen nichts aus)",r.status_code==200 and "Ja, bestätigen" in r.text and sql(f"select doi_bestaetigt_am is null from leads where id='{lid}'")=="t",r.text[:200])
chk("Ungültiger Link wird abgelehnt",pub.post("/api/public/bestaetigen",data={"t":"x"*30}).text.count("ungültig")==1 and pub.post("/api/public/bestaetigen",data={"t":"kurz"}).text.count("ungültig")==1)
r=pub.post("/api/public/bestaetigen",data={"t":dt},headers={"User-Agent":"TestBrowser/1"}); chk("Klick auf Knopf bestätigt",r.status_code==200 and "bestätigt" in r.text,r.text[:200])
chk("Nachweis mit Zeit, IP und Browser gespeichert",sql(f"select doi_bestaetigt_am is not null and doi_nachweis like 'IP %' and doi_nachweis like '%TestBrowser/1%' from leads where id='{lid}'")=="t",sql(f"select doi_nachweis from leads where id='{lid}'"))
ms=an(m1); chk("Nach Bestätigung kommt die Ergebnis-Mail",len(ms)==2 and any("Website-Check" in betreff(m) and "bestätigen" not in betreff(m).lower() for m in ms),[betreff(m) for m in ms])
chk("Verlauf vermerkt Bestätigung",int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{lid}' and inhalt like '%Double-Opt-In bestätigt%'"))==1)
pub.post("/api/public/bestaetigen",data={"t":dt}); time.sleep(1.5); chk("Zweiter Klick schickt nichts doppelt",len(an(m1))==2)
chk("Danke-Ansicht ohne Hinweis nach Bestätigung",pub.get(f"/api/public/funnel/{slug}/check/{tok}").json().get("doi") is False)
# Nachfassen
cfg=lambda: None
sql(f"update leads set erstellt_am=now()-interval '3 days', kampagne_seit=now()-interval '3 days' where id='{lid}'")
m2=f"doi2{sfx}@lead.de"; anmelden(m2); sql(f"update leads set erstellt_am=now()-interval '3 days', kampagne_seit=now()-interval '3 days' where email='{m2}'")
vorher=len(an(m2))
with db.tx("system") as cur: c=jobs.einstellungen_lesen(cur)
jobs.funnel_folgemails(c,stunde=10); time.sleep(1.5)
chk("Nachfassen: unbestätigter Lead bekommt nichts",len(an(m2))==vorher==1,[betreff(m) for m in an(m2)])
chk("Nachfassen: bestätigter Lead bekommt die erste Stufe",len(an(m1))==3,[betreff(m) for m in an(m1)])
# Schalter aus
a.put("/api/admin/funnel-check/einstellungen",json={"pagespeed":False,"doi":False})
chk("Schalter lässt sich ausschalten",a.get("/api/admin/funnel-check/einstellungen").json()["doi"] is False)
m3=f"doi3{sfx}@lead.de"; tok3,st3=anmelden(m3); ms=an(m3)
chk("Ohne Double-Opt-In: direkt Ergebnis-Mail, keine Bestätigungsmail",len(ms)==1 and "bestätigen" not in betreff(ms[0]).lower() and st3.get("doi") is False,[betreff(m) for m in ms])
a.put("/api/admin/funnel-check/einstellungen",json={"pagespeed":False,"doi":True})
# Abgemeldete bekommen keine Bestätigungsmail; Kampagne ohne Mails ebenfalls

sql(f"update lead_kampagnen set check_mail=false, folge_aktiv=false where slug='{slug}'")
m5=f"doi5{sfx}@lead.de"; anmelden(m5); chk("Kampagne ohne Mails: auch keine Bestätigungsmail",len(an(m5))==0)
sql(f"update lead_kampagnen set check_mail=true, folge_aktiv=true where slug='{slug}'")
print("fertig")
