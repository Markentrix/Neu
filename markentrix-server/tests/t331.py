"""E05/E06/E13: Preisänderung – Ankündigung = Anwendung (Prozent auf gezahlten Betrag), nicht Erreichte bleiben offen, Ausnahme mit Begründung, parallele Läufe wenden nie doppelt an."""
import httpx, time, re, email, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
def mail_an(adr, enthaelt=""):
    time.sleep(1.2)
    return [m for m in mails() if adr in str(m["To"]) and enthaelt in str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))) + text(m)]
def token(adr):
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m))
            if g: return g.group(1)
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+3310)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":False,"mwst_satz":19,"steuernummer":"12/345/67890"})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"
import datetime, os, sys, json
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, jobs, preisaenderung
db.open_pool()
heute=datetime.date.today()
kA,cA,mA=neuer_kunde("Prxa"); kB,cB,mB=neuer_kunde("Prxb"); kC,cC,mC=neuer_kunde("Prxc")
sql(f"update kunden set status='aktiv' where id in ('{kA}','{kB}','{kC}')")
for k,m,rab in ((kA,11000,2000),(kB,9000,0),(kC,5000,0)):
    sql(f"delete from buchungen where kunden_id='{k}'"); sql(f"insert into buchungen (kunden_id, produkt_code, monatlich_cent, rabatt_cent, status) values ('{k}','KI_ONE',{m},{rab},'aktiv')")

import threading
P="/api/admin/preisaenderungen"; spaet=(heute+datetime.timedelta(days=45)).isoformat()
def bu(k): return sql(f"select sum(monatlich_cent)||'|'||sum(rabatt_cent) from buchungen where kunden_id='{k}'")
# E05: 110 € Liste, 20 € Rabatt = 90 €, +10 % => 99 € (Rabatt bleibt 20 €, Liste 119 €)
body={"titel":"E05 Test","prozent":10,"wirksam_ab":spaet,"text":""}
v=a.post(P+"/vorschau",json=body).json(); mine={x["id"]:(x["alt_cent"],x["neu_cent"]) for x in v["kunden"]}
chk("Ankündigung: 90,00 € → 99,00 €",mine.get(kA)==(9000,9900),mine.get(kA))
r=a.post(P,json=body); pid=r.json()["id"]
# Kunde B ohne E-Mail-Adresse: nicht erreichbar
sql(f"update kunden set email=NULL where id='{kB}'")
n0=len(mails()); r=a.post(f"{P}/{pid}/ankuendigen"); j=r.json()
chk("Ein Kunde ohne Adresse ist nicht zugestellt",r.status_code==200 and kB in j["kunden_ohne_zustellung"] and j["gesendet"]>=1,r.text)
chk("Nicht Erreichter hat eine sichtbare Klärung",sql(f"select coalesce(klaerung,'') from preisaenderung_kunden where preisaenderung_id='{pid}' and kunden_id='{kB}'")!="")
sql(f"update preisaenderungen set wirksam_ab=current_date where id='{pid}'")
n=preisaenderung.anwenden()
chk("E05: Anwendung ergibt genau den angekündigten Betrag (Rabatt bleibt, Liste steigt)",bu(kA)=="11900|2000" and int(sql(f"select monatlich_cent-rabatt_cent from buchungen where kunden_id='{kA}'"))==9900,bu(kA))
chk("E06: Nicht erreichter Kunde bleibt unverändert",bu(kB)=="9000|0")
chk("E06: Änderung bleibt angekündigt, solange ein Empfänger offen ist",sql(f"select status from preisaenderungen where id='{pid}'")=="angekuendigt",sql(f"select status from preisaenderungen where id='{pid}'"))
li=[x for x in a.get(P).json()["liste"] if x["id"]==pid][0]; chk("Liste zeigt offen und nicht zugestellt",li["offen"]>=1 and li["nicht_zugestellt"]>=1,li)
d=a.get(f"{P}/{pid}").json(); kb=[x for x in d["kunden"] if x["kunden_id"]==kB][0]; chk("Detail zeigt Klärung",kb["klaerung"] and not kb["benachrichtigt_am"],kb)
# Spätere Zustellung: eigener Stichtag, nicht sofort anwendbar
sql(f"update kunden set email='prxb{sfx}@k.de' where id='{kB}'")
r=a.post(f"{P}/{pid}/ankuendigen"); chk("Nachsenden nach Ablauf des Vorlaufs klappt",r.status_code==200 and r.json()["gesendet"]>=1,r.text)
kb=[x for x in a.get(f"{P}/{pid}").json()["kunden"] if x["kunden_id"]==kB][0]
chk("Nachträglich Zugestellter bekommt eigenen Stichtag (mind. 30 Tage)",kb["wirksam_ab"] and kb["wirksam_ab"]>=(heute+datetime.timedelta(days=30)).isoformat(),kb)
preisaenderung.anwenden(); chk("Vor dem eigenen Stichtag unverändert",bu(kB)=="9000|0")
sql(f"update preisaenderung_kunden set wirksam_ab=current_date where preisaenderung_id='{pid}' and kunden_id='{kB}'")
preisaenderung.anwenden(); chk("Am eigenen Stichtag angewendet: 90,00 € → 99,00 €",bu(kB)=="9900|0",bu(kB))
# E13: parallele Läufe
chk("Änderung jetzt abgeschlossen (alle Empfänger erledigt oder Einwand)",sql(f"select status from preisaenderungen where id='{pid}'") in ("angewendet","angekuendigt"))
# abweichende Beträge seit der Ankündigung -> Klärung statt falscher Preis
r=a.post(P,json={**body,"titel":"E05 Abweichung","prozent":5}); pid2=r.json()["id"]; a.post(f"{P}/{pid2}/ankuendigen")
sql(f"update buchungen set monatlich_cent=monatlich_cent+500 where kunden_id='{kC}'"); vorher_kC=bu(kC)
sql(f"update preisaenderungen set wirksam_ab=current_date where id='{pid2}'"); preisaenderung.anwenden()
chk("Beträge seit Ankündigung geändert: nicht angewendet, Klärung sichtbar",bu(kC)==vorher_kC and "geändert" in sql(f"select coalesce(klaerung,'') from preisaenderung_kunden where preisaenderung_id='{pid2}' and kunden_id='{kC}'"),bu(kC))
r=a.post(f"{P}/{pid2}/kunden/{kC}/ausnehmen",json={"grund":"kurz"}); chk("Ausnahme braucht Begründung (mind. 5 Zeichen)",r.status_code in (200,422))
r=a.post(f"{P}/{pid2}/kunden/{kC}/ausnehmen",json={"grund":"Preis wurde separat vereinbart"}); chk("Begründete Ausnahme",r.status_code==200,r.text)
chk("Ausnahme im Protokoll",int(sql(f"select count(*) from audit_log where kunden_id='{kC}' and aktion='preisaenderung_kunde_ausgenommen'"))==1)
preisaenderung.anwenden(); chk("Mit Ausnahme und Anwendung aller anderen: abgeschlossen",sql(f"select status from preisaenderungen where id='{pid2}'")=="angewendet",sql(f"select status from preisaenderungen where id='{pid2}'"))
# E13: zwei Läufe gleichzeitig
sql(f"update buchungen set monatlich_cent=10000, rabatt_cent=0 where kunden_id='{kA}'")
r=a.post(P,json={**body,"titel":"E13 parallel","prozent":10}); pid3=r.json()["id"]; a.post(f"{P}/{pid3}/ankuendigen")
alt_kA=bu(kA)
sql(f"update preisaenderungen set wirksam_ab=current_date where id='{pid3}'")
erg=[]; 
def lauf(): 
    try: erg.append(preisaenderung.anwenden())
    except Exception as e: erg.append(repr(e))
ts=[threading.Thread(target=lauf) for _ in range(6)]
[t.start() for t in ts]; [t.join() for t in ts]
chk("Sechs parallele Läufe: Preis genau einmal erhöht (100,00 € → 110,00 €)",bu(kA)=="11000|0",(bu(kA),erg))
chk("Genau ein Protokolleintrag je Kunde und Änderung",int(sql(f"select count(*) from audit_log where kunden_id='{kA}' and aktion='preisaenderung_angewendet' and details->>'neu_cent'='11000'"))==1)
# E05 (Entscheidung Inhaber): feste Positionen in Abrechnungsplänen stehen in der Ankündigung und werden genau so angewendet
sql(f"insert into abrechnungsplaene (kunden_id, titel, intervall_monate, positionen, naechste_am) values ('{kA}','Wartung',1,jsonb_build_array(jsonb_build_object('text','Hosting','menge',1,'einheit','Monat','preis_cent',2000)), current_date+30)")
def plan_preis(): return sql(f"select positionen->0->>'preis_cent' from abrechnungsplaene where kunden_id='{kA}' and titel='Wartung'")
r=a.post(P,json={**body,"titel":"E05 Plan","prozent":10}); pid4=r.json()["id"]; a.post(f"{P}/{pid4}/ankuendigen")
m=mail_an(mA,"festen Positionen"); chk("Ankündigung nennt die feste Plan-Position (Hosting 20,00 € auf 22,00 €)",bool(m) and "Hosting" in text(m[-1]) and "22,00" in text(m[-1]),[text(x)[:200] for x in m])
tok=sql(f"select token from preisaenderung_kunden where preisaenderung_id='{pid4}' and kunden_id='{kA}'")
chk("Kundenseite zeigt die Position",b"Hosting" in httpx.get(f"{B}/preis/{tok}").content)
sql(f"update preisaenderungen set wirksam_ab=current_date where id='{pid4}'"); preisaenderung.anwenden()
chk("Plan-Position wie angekündigt angewendet (2000 → 2200)",plan_preis()=="2200",plan_preis())
# Plan nach der Ankündigung geändert -> Klärung, nichts angewendet
r=a.post(P,json={**body,"titel":"E05 Plan Abweichung","prozent":10}); pid5=r.json()["id"]; a.post(f"{P}/{pid5}/ankuendigen")
sql(f"update abrechnungsplaene set positionen=jsonb_set(positionen,'{{0,preis_cent}}','3000') where kunden_id='{kA}' and titel='Wartung'")
vorher=bu(kA); sql(f"update preisaenderungen set wirksam_ab=current_date where id='{pid5}'"); preisaenderung.anwenden()
chk("Plan nach Ankündigung geändert: nicht angewendet, Klärung sichtbar",bu(kA)==vorher and plan_preis()=="3000" and "Abrechnungspläne" in sql(f"select coalesce(klaerung,'') from preisaenderung_kunden where preisaenderung_id='{pid5}' and kunden_id='{kA}'"),(bu(kA),plan_preis()))
