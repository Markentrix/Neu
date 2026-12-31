"""N03/N04/N12: vorgemerkte Mails zählen nicht als versendet; überholte Mahnungen werden gestoppt; unklarer Versand und mehrere Anhänge in der Freigabe."""
import httpx, time, os, sys, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
a.put("/api/admin/einstellungen/zahlung",json={"glaeubiger_id":"DE98ZZZ09999999999","vorab_tage":3,"mahn_aktiv":True,"tage_1":7,"tage_2":21,"tage_3":35})
f=a.get("/api/admin/einstellungen/firma").json(); f["name"]=f["name"] or "Markentrix Test"; f.update({"strasse":"Weg 5","plz":"29221","ort":"Celle","steuernummer":"12/345/67890","email":"info@markentrix.de","inhaber":"Chris Test"}); a.put("/api/admin/einstellungen/firma",json=f)
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, mailfreigabe, mailer, routes_zahlung, abo
db.open_pool()
sfx=str(int(time.time()))
def rechnung(n):
    kid=a.post("/api/admin/kunden",json={"firma":f"N03 {n} {sfx}","paket_code":"KI_ONE","email":f"n03{n}{sfx}@kunde-extern.de","ansprechpartner":"Tina Test","strasse":"Weg 1","plz":"29221","ort":"Celle"}).json()["id"]
    sql(f"update kunden set status='aktiv' where id='{kid}'")
    b=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"rechnung","betreff":"Web","positionen":[{"text":"Leistung","menge":1,"einheit":"","preis_cent":10000}]}).json()["id"]
    assert a.post(f"/api/admin/belege/{b}/ausstellen").status_code==200
    sql(f"update belege set faellig_am=current_date-10, mahnstufe=0, mahn_am=null where id='{b}'")
    return b,kid
def job(q,f):
    tok=mailfreigabe.QUELLE.set(q)
    try: return f()
    finally: mailfreigabe.QUELLE.reset(tok)
# ---- N03: Wartungsrechnung
b,_=rechnung("w"); sql(f"update belege set status='gestellt', versendet_am=null where id='{b}'")
res=job("abrechnungsplaene",lambda: abo.senden(b))
chk("N03: Vormerken liefert eindeutigen Zustand 'vorgemerkt'",getattr(res,"status","")=="vorgemerkt",res)
chk("N03: vorgemerkte Rechnung bleibt 'gestellt' ohne Versanddatum",sql(f"select status||'|'||(versendet_am is null) from belege where id='{b}'")=="gestellt|true")
mid=sql(f"select id from mail_ausgang where status='wartet' and (folge->>'beleg_id')='{b}'")
chk("N03: wartende Mail trägt die Folge 'beleg_versendet'",bool(mid) and sql(f"select folge->>'typ' from mail_ausgang where id={mid}")=="beleg_versendet")
res2=job("abrechnungsplaene",lambda: abo.senden(b)); chk("N03: Wiederholung erzeugt keine zweite wartende Mail",sql(f"select count(*) from mail_ausgang where status='wartet' and (folge->>'beleg_id')='{b}'")=="1",res2)
r=a.post(f"/api/admin/mail-ausgang/{mid}/senden"); chk("N03: Freigabe sendet",r.status_code==200,r.text)
chk("N03: nach Freigabe 'versendet' mit Datum",sql(f"select status||'|'||(versendet_am is not null) from belege where id='{b}'")=="versendet|true")
chk("N03: zweite Freigabe wird abgewiesen (genau einmal)",a.post(f"/api/admin/mail-ausgang/{mid}/senden").status_code==409)
b2,_=rechnung("v"); sql(f"update belege set status='gestellt', versendet_am=null where id='{b2}'")
job("abrechnungsplaene",lambda: abo.senden(b2)); m2=sql(f"select id from mail_ausgang where status='wartet' and (folge->>'beleg_id')='{b2}'")
chk("N03: Verwerfen",a.post(f"/api/admin/mail-ausgang/{m2}/verwerfen").status_code==200)
chk("N03: verworfene Rechnung gilt nicht als versendet",sql(f"select status||'|'||(versendet_am is null) from belege where id='{b2}'")=="gestellt|true")
# ---- N04: überholte Mahnungen
def mahnung(n):
    bb,kid=rechnung(n); job("mahnungen_automatisch",routes_zahlung.mahnlauf)
    return bb,kid,sql(f"select id from mail_ausgang where status='wartet' and beleg_id='{bb}'")
bp,kp,mp=mahnung("bez")
with db.tx("admin") as cur:
    from app import zahlungen
    cur.execute("select brutto_cent from belege where id=%s",(bp,)); zahlungen.buche(cur,{"id":bp,"art":"rechnung","status":"gestellt","kunden_id":kp,"storno_von":None},cur.fetchone()["brutto_cent"])
n0=sql("select count(*) from mail_verlauf where betreff like 'Zahlungserinnerung%' or betreff like '%Rechnung N%'")
r=a.post(f"/api/admin/mail-ausgang/{mp}/senden"); chk("N04: vollständig bezahlt → Mahnung wird nicht versendet (409)",r.status_code==409 and "bezahlt" in r.text,r.text)
chk("N04: Mail ist 'hinfaellig' mit Begründung im Verlauf",sql(f"select status from mail_ausgang where id={mp}")=="hinfaellig" and "bezahlt" in sql(f"select historie::text from mail_ausgang where id={mp}"))
chk("N04: Mahnstufe blieb 0",sql(f"select mahnstufe from belege where id='{bp}'")=="0")
bt,kt,mt=mahnung("teil")
with db.tx("admin") as cur:
    zahlungen.buche(cur,{"id":bt,"art":"rechnung","status":"gestellt","kunden_id":kt,"storno_von":None},4000)
r=a.post(f"/api/admin/mail-ausgang/{mt}/senden"); chk("N04: Teilzahlung → Mahnung überholt, neuer Restbetrag genannt",r.status_code==409 and "79,00" in r.text,r.text)
chk("N04: Mahnlauf darf nach Teilzahlung neu vormerken (mahn_am frei)",sql(f"select mahn_am is null from belege where id='{bt}'")=="t")
job("mahnungen_automatisch",routes_zahlung.mahnlauf)
chk("N04: neue Mahnung mit aktuellem Betrag vorgemerkt",sql(f"select folge->>'offen_cent' from mail_ausgang where status='wartet' and beleg_id='{bt}'")=="7900")
bs,ks,ms=mahnung("sto"); sql(f"update belege set status='storniert' where id='{bs}'")
r=a.post(f"/api/admin/mail-ausgang/{ms}/senden"); chk("N04: stornierte Rechnung → nicht versendet",r.status_code==409 and "storniert" in r.text,r.text)
bg,kg,mg=mahnung("ok"); r=a.post(f"/api/admin/mail-ausgang/{mg}/senden"); chk("N04: unveränderte Rechnung → Mahnung geht raus, Stufe 1",r.status_code==200 and sql(f"select mahnstufe from belege where id='{bg}'")=="1",r.text)
# ---- N12: unklarer Versand, mehrere Anhänge
b3,_=rechnung("u"); sql(f"update belege set status='gestellt', versendet_am=null where id='{b3}'")
job("abrechnungsplaene",lambda: abo.senden(b3)); mu=sql(f"select id from mail_ausgang where status='wartet' and (folge->>'beleg_id')='{b3}'")
dr=a.get(f"/api/admin/mail-ausgang/{mu}"); d=dr.json()
chk("N12: Detail nennt alle Anhänge mit Name und Typ",len(d["anhaenge"])>=1 and all(x["name"] and x["typ"] for x in d["anhaenge"]),d.get("anhaenge",dr.text))
import base64, json
d=a.get(f"/api/admin/mail-ausgang/{mu}").json(); chk("N12: Rechnung und AGB werden beide gelistet",len(d["anhaenge"])>=2 and d["anhaenge"][1]["name"].startswith("AGB"),d["anhaenge"])
ra=a.get(f"/api/admin/mail-ausgang/{mu}/anhang/1"); chk("N12: zweiter Anhang nach Index abrufbar",ra.status_code==200 and len(ra.content)==d["anhaenge"][1]["groesse"],ra.status_code)
chk("N12: Anhang außerhalb des Bereichs 404",a.get(f"/api/admin/mail-ausgang/{mu}/anhang/9").status_code==404)
sql(f"update mail_ausgang set status='sendet', entschieden_am=now() where id={mu}")
w={x["id"]:x for x in a.get("/api/admin/mail-ausgang").json()["wartend"]}[int(mu)]
chk("N12: frischer Versand erscheint als 'läuft', nicht als unklar",w["laeuft"] and not w["unklar"],w)
chk("N12: laufender Versand lässt sich nicht erneut senden",a.post(f"/api/admin/mail-ausgang/{mu}/senden").status_code==409)
sql(f"update mail_ausgang set entschieden_am=now()-interval '20 minutes' where id={mu}")
w={x["id"]:x for x in a.get("/api/admin/mail-ausgang").json()["wartend"]}[int(mu)]
chk("N12: nach Prozessabbruch (20 Min.) eindeutig 'unklar'",w["unklar"] and not w["laeuft"],w)
r=a.post(f"/api/admin/mail-ausgang/{mu}/senden"); chk("N12: Senden bei unklarem Versand ohne Bestätigung abgewiesen",r.status_code==409 and "unklar" in r.text,r.text)
chk("N12: Klärung ohne Bestätigung abgewiesen",a.post(f"/api/admin/mail-ausgang/{mu}/unklar-klaeren",json={"entscheidung":"angekommen"}).status_code==400)
r=a.post(f"/api/admin/mail-ausgang/{mu}/unklar-klaeren",json={"entscheidung":"nicht_angekommen","bestaetigt":True}); chk("N12: 'nicht angekommen' → wartet wieder",r.status_code==200 and sql(f"select status from mail_ausgang where id={mu}")=="wartet",r.text)
sql(f"update mail_ausgang set status='sendet', entschieden_am=now()-interval '20 minutes' where id={mu}")
r=a.post(f"/api/admin/mail-ausgang/{mu}/unklar-klaeren",json={"entscheidung":"angekommen","bestaetigt":True}); chk("N12: 'angekommen' → gesendet, Folge genau einmal",r.status_code==200 and sql(f"select status from mail_ausgang where id={mu}")=="gesendet" and sql(f"select status from belege where id='{b3}'")=="versendet",r.text)
chk("N12: Historie dokumentiert die Klärungen",sql(f"select jsonb_array_length(historie) from mail_ausgang where id={mu}")!="0")
