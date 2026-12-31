"""Anzahlungs-, Teil- und Schlussrechnung, Teilzahlungen, Vertragslaufzeit und Preisänderung am Wartungsplan."""
import httpx, time, subprocess, sys, os
from datetime import date, timedelta
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, planvertrag
db.open_pool()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+9300)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","steuernummer":"12/345/67890","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","kleinunternehmer":False,"mwst_satz":19})
k=a.post("/api/admin/kunden",json={"firma":f"Teil {sfx}","ansprechpartner":"Tina Teil","email":f"teil{sfx}@k.de","telefon":"0511 1","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json(); kid=k["id"]
pos=[{"text":"Website","menge":1,"einheit":"","preis_cent":100000},{"text":"Einrichtung","menge":1,"einheit":"","preis_cent":50000},{"text":"Betreuung","menge":1,"einheit":"Monat","preis_cent":4900,"monatlich":True}]
ang=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"angebot","betreff":"Webprojekt","positionen":pos}).json()["id"]
chk("Entwurf-Angebot: keine Teilrechnung",a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"anzahlung","prozent":30}).status_code==400)
r=a.post(f"/api/admin/belege/{ang}/ausstellen",json={}); chk("Angebot ausstellen",r.status_code==200,r.text)
chk("Nur ausgestellt: noch 400",a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"anzahlung","prozent":30}).status_code==400)
chk("Angenommen",a.post(f"/api/admin/belege/{ang}/angebot-status",json={"status":"angenommen"}).status_code==200)
u=a.get(f"/api/admin/belege/{ang}/abrechnung").json(); chk("Übersicht: Angebot 1.500 EUR netto ohne monatliche",u["angebot_netto_cent"]==150000 and u["rest_netto_cent"]==150000 and not u["rechnungen"],u)
chk("Prozent und Betrag zugleich: 400",a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"anzahlung","prozent":30,"betrag_cent":100}).status_code==400)
chk("Weder noch: 400",a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"teil"}).status_code==400)
chk("Schluss ohne Vorrechnung: 400",a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"schluss"}).status_code==400)
r=a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"anzahlung","prozent":30}); chk("Anzahlung 30 % als Entwurf",r.status_code==200,r.text); an=r.json()["id"]
d=a.get(f"/api/admin/belege/{an}").json()["beleg"]; chk("Anzahlung: 450 EUR netto, 535,50 brutto, Art",d["netto_cent"]==45000 and d["brutto_cent"]==53550 and d["rechnungsart"]=="anzahlung" and d["status"]=="entwurf",d)
chk("Schluss mit Entwurf: 400",a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"schluss"}).status_code==400)
chk("Zu hoher Teilbetrag: 400",a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"teil","betrag_cent":110000}).status_code==400)
chk("Alte Rechnung-daraus-Route gesperrt",a.post(f"/api/admin/belege/{ang}/rechnung").status_code==400)
chk("Anzahlung ausstellen",a.post(f"/api/admin/belege/{an}/ausstellen",json={}).status_code==200)
pdf=a.get(f"/api/admin/belege/{an}/pdf"); chk("PDF Anzahlungsrechnung",pdf.status_code==200 and pdf.content[:4]==b"%PDF")
r=a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"teil","betrag_cent":20000,"text":"Entwurf Design"}); chk("Teilrechnung 200 EUR",r.status_code==200,r.text); tl=r.json()["id"]
chk("Teilrechnung ausstellen",a.post(f"/api/admin/belege/{tl}/ausstellen",json={}).status_code==200)
u=a.get(f"/api/admin/belege/{ang}/abrechnung").json(); chk("Übersicht: 650 EUR berechnet, 850 offen",u["abgerechnet_netto_cent"]==65000 and u["rest_netto_cent"]==85000 and len(u["rechnungen"])==2,u)
r=a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"schluss"}); chk("Schlussrechnung",r.status_code==200,r.text); sl=r.json()["id"]
d=a.get(f"/api/admin/belege/{sl}").json()["beleg"]; chk("Schluss: netto 850, brutto 1.011,50, 4 Positionen",d["netto_cent"]==85000 and d["brutto_cent"]==101150 and len(d["positionen"])==4,(d["netto_cent"],d["brutto_cent"],len(d["positionen"])))
chk("Schluss: Abzüge benennen die Rechnungsnummern",sum(1 for p in d["positionen"] if p["preis_cent"]<0 and "abzüglich" in p["text"])==2,d["positionen"])
chk("Zweite Schluss-Entwurf: 400",a.post(f"/api/admin/belege/{ang}/teilrechnung",json={"art":"schluss"}).status_code==400)
chk("Schluss ausstellen",a.post(f"/api/admin/belege/{sl}/ausstellen",json={}).status_code==200)
pdf=a.get(f"/api/admin/belege/{sl}/pdf"); chk("PDF Schlussrechnung",pdf.status_code==200 and pdf.content[:4]==b"%PDF")
xml=a.get(f"/api/admin/belege/{sl}/xml"); chk("E-Rechnung mit Abzügen",xml.status_code==200 and b"101" in xml.content,(xml.status_code,xml.text[:200]))
# ---------------------------------------------------------------- Teilzahlungen
chk("Zahlung 0: 400",a.post(f"/api/admin/belege/{sl}/zahlungen",json={"betrag_cent":0}).status_code==422)
r=a.post(f"/api/admin/belege/{sl}/zahlungen",json={"betrag_cent":50000,"datum":"2026-12-01","notiz":"Rate 1"}).json(); chk("Teilzahlung: offen, Rest 511,50",r["status"]!="bezahlt" and r["offen_cent"]==51150,r)
chk("Zu viel: 400",a.post(f"/api/admin/belege/{sl}/zahlungen",json={"betrag_cent":51151}).status_code==400)
chk("Als bezahlt mit zu kleinem Betrag: 400",a.post(f"/api/admin/belege/{sl}/bezahlt",json={"betrag_cent":100}).status_code==400)
l=a.get(f"/api/admin/belege/{sl}/zahlungen").json(); chk("Liste",len(l["zahlungen"])==1 and l["offen_cent"]==51150,l)
r=a.post(f"/api/admin/belege/{sl}/zahlungen",json={"betrag_cent":51150,"datum":"2026-12-05"}).json(); chk("Rest gebucht: bezahlt",r["status"]=="bezahlt" and r["offen_cent"]==0,r)
chk("Beleg bezahlt, Datum letzte Zahlung",sql(f"select status||bezahlt_cent||bezahlt_am from belege where id='{sl}'")=="bezahlt1011502026-12-05",sql(f"select status,bezahlt_cent,bezahlt_am from belege where id='{sl}'"))
zid=a.get(f"/api/admin/belege/{sl}/zahlungen").json()["zahlungen"][1]["id"]
r=a.delete(f"/api/admin/belege/{sl}/zahlungen/{zid}").json(); chk("Zahlung zurückgenommen: wieder offen",r["status"]!="bezahlt" and r["offen_cent"]==51150,r)
chk("Zahlung ohne Rechnung 404",a.delete(f"/api/admin/belege/{sl}/zahlungen/00000000-0000-0000-0000-000000000000").status_code==404)
chk("Als bezahlt (Rest) ohne Betrag",a.post(f"/api/admin/belege/{sl}/bezahlt",json={}).status_code==200 and sql(f"select status||bezahlt_cent from belege where id='{sl}'")=="bezahlt101150")
chk("Bezahlte: keine neue Zahlung",a.post(f"/api/admin/belege/{sl}/zahlungen",json={"betrag_cent":100}).status_code==400)
# Kontoabgleich mit Teilbetrag
nr=sql(f"select nummer from belege where id='{an}'")
csv=f"Kontoauszug;;;\nBuchungstag;Valuta;Verwendungszweck;Betrag\n20.12.2026;20.12.2026;Anzahlung {nr};200,00\n"
j=a.post("/api/admin/belege/zahlungsabgleich",json={"csv":csv}).json(); chk("Abgleich: Teilbetrag als abweichend mit Hinweis",len(j["abweichend"])==1 and j["abweichend"][0]["teil"] is True and not j["sicher"],j)
j=a.post("/api/admin/belege/zahlungsabgleich",json={"csv":csv,"anwenden":True}).json(); chk("Ohne Schalter nicht gebucht",j["gebucht"]==0 and sql(f"select count(*) from beleg_zahlungen where beleg_id='{an}'")=="0",j)
j=a.post("/api/admin/belege/zahlungsabgleich",json={"csv":csv,"anwenden":True,"teilzahlungen":True}).json(); chk("Mit Schalter als Teilzahlung gebucht",j["gebucht"]==1 and sql(f"select betrag_cent||quelle from beleg_zahlungen where beleg_id='{an}'")=="20000kontoauszug",j)
j=a.post("/api/admin/belege/zahlungsabgleich",json={"csv":csv,"anwenden":True,"teilzahlungen":True}).json(); chk("Audit F07: derselbe Import bucht die Teilzahlung nicht noch einmal",j["gebucht"]==0 and sql(f"select count(*) from beleg_zahlungen where beleg_id='{an}'")=="1",j)
csv2=csv.replace("200,00","335,50")
j=a.post("/api/admin/belege/zahlungsabgleich",json={"csv":csv2,"anwenden":True}).json(); chk("Restbetrag passt genau: sicher gebucht",j["gebucht"]==1 and sql(f"select status from belege where id='{an}'")=="bezahlt",j)
chk("Stornierte Schlussrechnung zählt nicht mehr",a.post(f"/api/admin/belege/{sl}/stornieren").status_code==200 and not a.get(f"/api/admin/belege/{ang}/abrechnung").json()["schluss_vorhanden"])
# ---------------------------------------------------------------- Vertragslaufzeit und Preisänderung
sql(f"update kunden set status='aktiv' where id='{kid}'")
heute=date.today(); P=f"/api/admin/kunden/{kid}/abrechnungsplaene"
def plan(titel,preis=10000,start=None): return a.post(P,json={"titel":titel,"intervall_monate":1,"aus_buchungen":False,"positionen":[{"text":"Wartung","menge":1,"einheit":"","preis_cent":preis}],"naechste_am":(start or heute).isoformat()}).json()["id"]
p1=plan("Vertrag A")
chk("Vertrag: ohne Beginn 400",a.put(f"/api/admin/abrechnungsplaene/{p1}/vertrag",json={"laufzeit_monate":12}).status_code==400)
chk("Vertrag setzen (12 Monate, ohne Verlängerung)",a.put(f"/api/admin/abrechnungsplaene/{p1}/vertrag",json={"beginn":heute.isoformat(),"laufzeit_monate":12,"verlaengerung":False}).status_code==200)
e=planvertrag.ende({"vertrag_beginn":heute,"laufzeit_monate":12})
chk("Enddatum = letzter Laufzeittag",sql(f"select enddatum from abrechnungsplaene where id='{p1}'")==str(e-timedelta(days=1)),sql(f"select enddatum from abrechnungsplaene where id='{p1}'"))
chk("Plan in der Liste mit Vertragsfeldern",any(x["id"]==p1 and x["laufzeit_monate"]==12 for x in a.get(P).json()["plaene"]))
a.put(f"/api/admin/abrechnungsplaene/{p1}/vertrag",json={"beginn":heute.isoformat(),"laufzeit_monate":12,"verlaengerung":True})
chk("Mit Verlängerung: kein Enddatum",sql(f"select coalesce(enddatum::text,'-') from abrechnungsplaene where id='{p1}'")=="-")
sql(f"update abrechnungsplaene set vertrag_beginn=current_date-interval '13 months' where id='{p1}'")
planvertrag.lauf()
nb=sql(f"select vertrag_beginn from abrechnungsplaene where id='{p1}'"); chk("Abgelaufene Laufzeit automatisch verlängert",date.fromisoformat(nb)>heute-timedelta(days=366) and date.fromisoformat(nb)<=heute,nb)
chk("Verlängerung im Protokoll",int(sql(f"select count(*) from audit_log where aktion='wartungsvertrag_verlaengert' and kunden_id='{kid}'"))==1)
p2=plan("Vertrag B"); a.put(f"/api/admin/abrechnungsplaene/{p2}/vertrag",json={"beginn":heute.isoformat(),"laufzeit_monate":1,"verlaengerung":False})
planvertrag.lauf(); chk("Nahes Ende: Erinnerung einmal vermerkt",sql(f"select ende_erinnert_am from abrechnungsplaene where id='{p2}'")==str(planvertrag.ende({"vertrag_beginn":heute,"laufzeit_monate":1})))
chk("Vertrag entfernen",a.put(f"/api/admin/abrechnungsplaene/{p2}/vertrag",json={}).status_code==200 and sql(f"select coalesce(laufzeit_monate::text,'-') from abrechnungsplaene where id='{p2}'")=="-")
# Preisänderung
p3=plan("Preis A",10000); p4=plan("Preis B",10000); ab=heute+timedelta(days=40)
chk("Stichtag in der Vergangenheit: 400",a.put(f"/api/admin/abrechnungsplaene/{p3}/preisaenderung",json={"ab":(heute-timedelta(days=1)).isoformat(),"prozent":3}).status_code==400)
chk("Mehr als 50 %: 422",a.put(f"/api/admin/abrechnungsplaene/{p3}/preisaenderung",json={"ab":ab.isoformat(),"prozent":60}).status_code==422)
chk("0 %: 400",a.put(f"/api/admin/abrechnungsplaene/{p3}/preisaenderung",json={"ab":ab.isoformat(),"prozent":0}).status_code==400)
chk("Freigabe ohne Vormerkung: 400",a.post(f"/api/admin/abrechnungsplaene/{p3}/preisaenderung/freigeben").status_code==400)
for p in (p3,p4): chk("Preisänderung vormerken",a.put(f"/api/admin/abrechnungsplaene/{p}/preisaenderung",json={"ab":ab.isoformat(),"prozent":3}).status_code==200)
chk("Freigeben (nur p3)",a.post(f"/api/admin/abrechnungsplaene/{p3}/preisaenderung/freigeben").status_code==200)
sql(f"update abrechnungsplaene set naechste_am=current_date where id='{p3}'")
r=a.post(f"/api/admin/abrechnungsplaene/{p3}/jetzt",json={}).json(); n=a.get(f"/api/admin/belege/{r['id']}").json()["beleg"]["netto_cent"]; chk("Vor dem Stichtag: alter Preis",n==10000,n)
sql(f"update abrechnungsplaene set naechste_am=preis_ab where id in ('{p3}','{p4}')")
r=a.post(f"/api/admin/abrechnungsplaene/{p3}/jetzt",json={}).json(); n=a.get(f"/api/admin/belege/{r['id']}").json()["beleg"]["netto_cent"]; chk("Ab Stichtag, freigegeben: +3 % = 103,00",n==10300,n)
r=a.post(f"/api/admin/abrechnungsplaene/{p4}/jetzt",json={}).json(); n=a.get(f"/api/admin/belege/{r['id']}").json()["beleg"]["netto_cent"]; chk("Ohne Freigabe: alter Preis",n==10000,n)
chk("Vormerkung entfernen",a.delete(f"/api/admin/abrechnungsplaene/{p4}/preisaenderung").status_code==200 and sql(f"select coalesce(preis_ab::text,'-') from abrechnungsplaene where id='{p4}'")=="-")
chk("Unbekannter Plan 404",a.put("/api/admin/abrechnungsplaene/00000000-0000-0000-0000-000000000000/vertrag",json={}).status_code==404)
