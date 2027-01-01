"""B01/B02/B06/B08: geplantes Vertragsende, Rechnungspläne, eigener Aufgabenjob, Stapel über 500 Buchungen (echte PostgreSQL, Direktaufruf der Jobs)."""
import httpx, subprocess, time, sys, os, concurrent.futures as cf
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sys.path.insert(0,"/home/claude/neu/markentrix-server/portal"); os.environ.setdefault("DATABASE_URL","")
from datetime import date, timedelta
sfx=str(int(time.time()))
kid=a.post("/api/admin/kunden",json={"firma":f"B316 {sfx}","email":f"b316{sfx}@kunde-extern.de"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
a.post(P+"/buchungen",json={"produkt_code":"KI_ONE"}); a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"})
bk=sql(f"select id from buchungen where kunden_id='{kid}' and produkt_code='KI_ONE'"); bw=sql(f"select id from buchungen where kunden_id='{kid}' and produkt_code='WEB_LANDING'")
sql(f"update buchungen set status='aktiv' where kunden_id='{kid}'"); sql(f"update kunden set status='aktiv' where id='{kid}'")
a.post(f"{P}/buchungen/{bk}/aufgaben-erzeugen")
# Rechnungsplan mit festen Positionen und einer aus Buchungen
a.post(P+"/abrechnungsplaene",json={"titel":"Fest A","intervall_monate":1,"aus_buchungen":False,"positionen":[{"text":"Wartung","menge":1,"einheit":"","preis_cent":5000}],"naechste_am":(date.today()+timedelta(days=40)).isoformat()})
a.post(P+"/abrechnungsplaene",json={"titel":"Aus Buchungen","intervall_monate":1,"aus_buchungen":True,"positionen":[],"naechste_am":(date.today()+timedelta(days=40)).isoformat()})
# B01: Kündigung zum künftigen Datum
ende=(date.today()+timedelta(days=60)).isoformat()
r=a.post(f"{P}/buchungen/{bk}/beenden",json={"grund":"Kündigung zum Quartalsende","ende":ende,"bestaetigt":True}); j=r.json()
chk("B01 Künftige Kündigung wird erklärt, nicht sofort wirksam",r.status_code==200 and j["wirksam"] is False and j["beendet"] is False,r.text)
chk("B01 Status bleibt aktiv, Ende nur geplant",sql(f"select status||'|'||coalesce(ende::text,'')||'|'||ende_geplant from buchungen where id='{bk}'")==f"aktiv||{ende}")
chk("B01 Aufgaben der Leistung bleiben offen",int(sql(f"select count(*) from aufgaben where buchung_id='{bk}' and status='offen' and auto_schluessel like 'lv:%'"))>0)
from app import db, auftragsumfang as au, abo
db.open_pool()
def plan_pos():
    with db.tx("system") as cur:
        cur.execute("select * from abrechnungsplaene where kunden_id=%s and aus_buchungen",(kid,)); pl=cur.fetchone(); return abo._positionen(cur,pl)
sql(f"update buchungen set monatlich_cent=4900 where id='{bk}'")
chk("B01 Bis zum Ende zählt die Leistung zur Abrechnung aus Buchungen",any("ONE" in p["text"] for p in plan_pos()),plan_pos())
# Wiederholung
r=a.post(f"{P}/buchungen/{bk}/beenden",json={"grund":"Kündigung zum Quartalsende","ende":ende,"bestaetigt":True}); chk("B01 Wiederholung unschädlich",r.status_code==200 and sql(f"select count(*) from aufgaben where buchung_id='{bk}' and auto_schluessel like 'planende:%'")=="1",r.text)
# B02: Folgeschritt
chk("B02 Aufgabe für festen Rechnungsplan mit Verantwortlichem/Frist",sql(f"select count(*) from aufgaben where buchung_id='{bk}' and auto_schluessel like 'planende:%' and zustaendig is not null and faellig_am='{ende}'")=="1")
chk("B02 Aus Buchungen erzeugter Plan braucht keine Aufgabe (automatisch angepasst)","Aus Buchungen" in j["abrechnung"]["automatisch_angepasst"] and "Aus Buchungen" not in j["abrechnung"]["manuell_zu_pruefen"],j["abrechnung"])
chk("B02 Feste Plan-Positionen unverändert",sql(f"select positionen->0->>'preis_cent' from abrechnungsplaene where kunden_id='{kid}' and titel='Fest A'")=="5000")
ak=a.get(P+"/auftragsakte").json(); chk("B02 Akte zeigt offenen Abrechnungsschritt",any(h["code"]=="kuendigung_geplant" and "offen" in h["text"] for h in ak["hinweise"]),ak["hinweise"])
v=a.get(P+"/vertragsende-pruefung").json(); chk("B02 Vertragsende-Prüfung nennt offenen Abrechnungsschritt",any("Abrechnungsschritt" in s for s in v["schritte"]),v["schritte"])
# Teilkündigung: andere Leistung unverändert
chk("Andere Leistung unberührt",sql(f"select status||coalesce(ende_geplant::text,'') from buchungen where id='{bw}'")=="aktiv")
chk("B01 Vor dem Ende: Lauf ändert nichts",au.enden_vollziehen()==0 and sql(f"select status from buchungen where id='{bk}'")=="aktiv")
# Zeit vorspulen: Ende auf gestern (Berliner Datum)
gestern=(au.heute_berlin()-timedelta(days=1)).isoformat()
sql(f"update buchungen set ende_geplant='{gestern}' where id='{bk}'")
def lauf(_): return au.enden_vollziehen()
with cf.ThreadPoolExecutor(5) as ex: n=list(ex.map(lauf,range(5)))
chk("B01 Nach dem Ende: genau einmal wirksam (parallel, PostgreSQL)",sum(n)==1 and sql(f"select status||'|'||ende from buchungen where id='{bk}'")==f"gekuendigt|{gestern}",n)
chk("B01 Aufgaben der Leistung geschlossen, Vermerk vorhanden",sql(f"select count(*) from aufgaben where buchung_id='{bk}' and status='offen' and auto_schluessel like 'lv:%'")=="0" and int(sql(f"select count(*) from aufgaben where buchung_id='{bk}' and abgebrochen_grund like 'Leistung beendet%'"))>0)
chk("B02 Folgeaufgabe Rechnungsplan bleibt offen (falsche Abschlussmeldung verhindert)",sql(f"select status from aufgaben where buchung_id='{bk}' and auto_schluessel like 'planende:%'")=="offen")
chk("Nach Wirksamkeit entfällt die Leistung aus der Abrechnung aus Buchungen",not any("ONE" in p["text"] for p in plan_pos()),plan_pos())
chk("Weiterlaufende Leistung bleibt aktiv",sql(f"select status from buchungen where id='{bw}'")=="aktiv")
# Tagesgrenze: Ende = heute (Berlin) ist noch nicht wirksam
bt=sql(f"select id from buchungen where kunden_id='{kid}' and produkt_code='WEB_LANDING'")
sql(f"update buchungen set ende_geplant='{au.heute_berlin().isoformat()}' where id='{bt}'"); chk("Tagesgrenze: am Endtag noch aktiv",au.enden_vollziehen()==0 and sql(f"select status from buchungen where id='{bt}'")=="aktiv")
sql(f"update buchungen set ende_geplant=null where id='{bt}'")
# B06/B08: Stapel über 500 Buchungen
sql("delete from aufgaben where auto_schluessel like 'lv:%'"); sql("update buchungen set aufgaben_lauf_am=null")
sql(f"""insert into kunden (firma,email,status) select 'B316 Masse '||g||'-{sfx}','m'||g||'{sfx}@kunde-extern.de','aktiv' from generate_series(1,520) g""")
sql(f"""insert into buchungen (kunden_id,produkt_code,status,beginn) select id,'KI_ONE','aktiv',current_date from kunden where firma like 'B316 Masse %-{sfx}'""")
gesamt=int(sql("select count(*) from buchungen b join kunden k on k.id=b.kunden_id where b.status in ('beauftragt','in_einrichtung','aktiv') and k.status in ('onboarding','aktiv')"))
chk("Testbestand über 500 berechtigte Buchungen",gesamt>500,gesamt)
r1=au.lauf(); chk("B08 Erster Stapel begrenzt",r1["verarbeitet"]<=au.STAPEL and r1["noch_offen"]>0,r1)
def l(_): return au.lauf()["verarbeitet"]
with cf.ThreadPoolExecutor(4) as ex: rs=list(ex.map(l,range(4)))
tot=r1["verarbeitet"]+sum(rs)
for _ in range(10):
    r=au.lauf()
    tot+=r["verarbeitet"]
    if r["noch_offen"]==0: break
chk("B08 Parallel/Wiederholt: jede Buchung genau einmal je Tag verarbeitet",tot==gesamt,(tot,gesamt))
miss=sql("select count(*) from buchungen b join kunden k on k.id=b.kunden_id join produkte p on p.code=b.produkt_code where b.status='aktiv' and k.status='aktiv' and p.kategorie='ki' and not exists (select 1 from aufgaben a where a.buchung_id=b.id)")
chk("B08 Keine KI-Buchung ohne Aufgaben",miss=="0",miss)
chk("B08 Keine Duplikate",sql("select count(*)-count(distinct auto_schluessel) from aufgaben where auto_schluessel like 'lv:%'")=="0")
n0=sql("select count(*) from aufgaben where auto_schluessel like 'lv:%'"); au.lauf(); chk("B08 Weiterer Lauf am selben Tag erzeugt nichts Neues",sql("select count(*) from aufgaben where auto_schluessel like 'lv:%'")==n0)
# B06: Job läuft ohne SMTP und unabhängig vom Umfragejob
from app import jobs
chk("B06 Leistungsaufgaben laufen vor der SMTP-Prüfung im Tick","leistungsaufgaben" in open("/home/claude/neu/markentrix-server/portal/app/jobs.py").read().split("def tick")[1].split("if not mailer.konfiguriert")[0])
chk("B06 Umfragejob erzeugt keine Leistungsaufgaben mehr","auftragsumfang" not in open("/home/claude/neu/markentrix-server/portal/app/jobs.py").read().split("def umfragen_anlegen")[1].split("\ndef ")[0])
sql("update buchungen set aufgaben_lauf_am=null"); sql("delete from aufgaben where auto_schluessel like 'lv:%'")
orig=jobs.projektumfrage.lauf
def kaputt(): raise RuntimeError("Umfrage kaputt")
jobs.projektumfrage.lauf=kaputt
try:
    try: jobs.umfragen_anlegen({})
    except Exception: pass
    jobs._lauf(jobs.leistungsaufgaben,{})
finally: jobs.projektumfrage.lauf=orig
chk("B06 Fehler im Umfragejob verhindert Leistungsaufgaben nicht",int(sql("select count(*) from aufgaben where auto_schluessel like 'lv:%'"))>0)
sql(f"delete from kunden where firma like 'B316 Masse %-{sfx}'")
