"""B03: bestätigte Änderung -> Umfang übernommen UND Folgeschritte (Preis, Aufgaben, Termin) als verbindliche Aufgaben; Liste mit Fortschritt; Wiederholung ohne Doppelwirkung."""
import httpx, subprocess, time, concurrent.futures as cf
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time()))
kid=a.post("/api/admin/kunden",json={"firma":f"B317 {sfx}","email":f"b317{sfx}@kunde-extern.de"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"}); bw=sql(f"select id from buchungen where kunden_id='{kid}'")
a.post(f"{P}/buchungen/{bw}/umfang/uebernehmen"); a.put(f"{P}/buchungen/{bw}/umfang",json={"umfang":"Onepager","grenzen":"Keine Shop-Funktion","zuarbeit":"Logo","zusagen":"4 Wochen"}); a.post(f"{P}/buchungen/{bw}/umfang/bestaetigen")
preis_vor=sql(f"select monatlich_cent||'/'||projekt_cent from buchungen where id='{bw}'"); prov_vor=sql("select count(*) from provisionen")
r=a.post(f"{P}/buchungen/{bw}/aenderungen",json={"art":"zusatz","beschreibung":"Zusätzliche Unterseite Team","neue_werte":{"umfang":"Teamseite"},"preis_einmalig_cent":15000,"aufgaben_wirkung":"Eine Aufgabe Teamseite","termin_wirkung":"Live eine Woche später"})
aid=r.json()["aenderung"]["id"]
l=a.get(P+"/aenderungen").json(); e=[x for x in l if x["id"]==aid][0]
chk("Liste zeigt Änderung mit Status, Inhalt und nächster Aktion",e["status"]=="entwurf" and e["beschreibung"] and "Kundenbestätigung" in e["naechste_aktion"],e)
chk("Zusätzliche Anwendung ohne Bestätigung verweigert",a.post(f"{P}/aenderungen/{aid}/anwenden").status_code==409)
r=a.post(f"{P}/aenderungen/{aid}/zur-bestaetigung"); chk("Zur Kundenbestätigung senden",r.status_code==200,r.text); fid=r.json().get("freigabe_id")
e=[x for x in a.get(P+"/aenderungen").json() if x["id"]==aid][0]; chk("Status zur_bestaetigung, Freigabe wartet",e["status"]=="zur_bestaetigung" and e["freigabe_status"]=="wartet",e)
# Kunde bestätigt (Freigabe in der Datenbank entschieden, wie über Portal)
sql(f"update kundenfreigaben set status='freigegeben', entschieden_am=now(), entschieden_name='Tina Test' where id='{fid}'")
e=[x for x in a.get(P+"/aenderungen").json() if x["id"]==aid][0]; chk("Nach Kundenentscheidung: nächste Aktion 'anwenden'","anwenden" in e["naechste_aktion"],e["naechste_aktion"])
def anw(_): return httpx.Client(base_url=B,headers=H,cookies=a.cookies,timeout=60).post(f"{P}/aenderungen/{aid}/anwenden").status_code
with cf.ThreadPoolExecutor(4) as ex: st=list(ex.map(anw,range(4)))
chk("Parallel genau einmal angewendet",st.count(200)==1 and all(s in (200,409) for s in st),st)
chk("Umfang Version 2",sql(f"select version from buchung_umfang where buchung_id='{bw}'")=="2")
chk("Drei Folgeaufgaben (Preis, Aufgaben, Termin), keine Duplikate",sql(f"select count(*) from aufgaben where auto_schluessel like 'aend:{aid}:%'")=="3")
chk("Preis/Provision/Buchungspreis nicht automatisch geändert",sql(f"select monatlich_cent||'/'||projekt_cent from buchungen where id='{bw}'")==preis_vor and sql("select count(*) from provisionen")==prov_vor)
e=[x for x in a.get(P+"/aenderungen").json() if x["id"]==aid][0]
chk("Status nicht pauschal 'fertig': Umsetzung offen",e["status"]=="angewendet" and e["umsetzung"]["offen"]==3 and not e["umsetzung"]["vollstaendig"] and "Folgeschritte" in e["naechste_aktion"],e["umsetzung"])
ak=a.get(P+"/auftragsakte").json()
chk("Auftragsakte/Aufgaben erreichbar", a.get(P+"/auftragsakte").status_code==200)
# Aufgabe erledigen -> Fortschritt
sql(f"update aufgaben set status='erledigt' where auto_schluessel='aend:{aid}:preis'")
e=[x for x in a.get(P+"/aenderungen").json() if x["id"]==aid][0]; chk("Fortschritt 1 von 3 erledigt",e["umsetzung"]["erledigt"]==1 and e["umsetzung"]["offen"]==2)
# Wiederholung erzeugt nichts neu
a.post(f"{P}/aenderungen/{aid}/anwenden"); chk("Wiederholung ohne neue Aufgaben",sql(f"select count(*) from aufgaben where auto_schluessel like 'aend:{aid}:%'")=="3")
# Änderung ohne Preis/Termin -> keine unnötigen Schritte
r=a.post(f"{P}/buchungen/{bw}/aenderungen",json={"art":"zusatz","beschreibung":"Kleine Textänderung","neue_werte":{"zusagen":"Zusatz"}}); a2=r.json()["aenderung"]["id"]
a.post(f"{P}/aenderungen/{a2}/bestaetigen",json={"nachweis":"Mail von Herrn Test vom 02.01.2027, zugestimmt"}); r=a.post(f"{P}/aenderungen/{a2}/anwenden")
chk("Ohne Auswirkungen keine Folgeschritte",r.status_code==200 and r.json()["umsetzung"]["vollstaendig"] and sql(f"select count(*) from aufgaben where auto_schluessel like 'aend:{a2}:%'")=="0",r.text)
# Beendigung mit Wunschdatum
ende="2027-06-30"
r=a.post(f"{P}/buchungen/{bw}/aenderungen",json={"art":"beendigung","beschreibung":"Kunde beendet zum 30.06.","wirksam_ab":ende}); a3=r.json()["aenderung"]["id"]
a.post(f"{P}/aenderungen/{a3}/bestaetigen",json={"nachweis":"Kündigung per Mail vom 02.01.2027 liegt vor"}); a.post(f"{P}/aenderungen/{a3}/anwenden")
chk("Beendigung mit Datum wirkt erst zum Enddatum",sql(f"select ende_geplant::text||'|'||status from buchungen where id='{bw}'")==f"{ende}|beauftragt",sql(f"select coalesce(ende_geplant::text,'-')||'|'||status||'|'||(select status||wirksam_ab::text from buchung_aenderungen where id='{a3}') from buchungen where id='{bw}'"))
