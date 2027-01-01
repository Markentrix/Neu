"""B09/B10: Umsetzung je Auftrag, paralleler zweiter Auftrag, Wiedereröffnung nur mit Begründung, Verantwortliche nur Volladmins, verwaiste Zuständigkeit sichtbar."""
import httpx, time, re, email, subprocess, concurrent.futures as cf
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
def token(adr):
    time.sleep(1.5)
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m) or "")
            if g: return g.group(1)
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":PW})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+318)
kid=a.post("/api/admin/kunden",json={"firma":f"B318 {sfx}","email":f"b318{sfx}@kunde-extern.de"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"}); a.post(P+"/buchungen",json={"produkt_code":"KI_ONE"})
bw=sql(f"select id from buchungen where kunden_id='{kid}' and produkt_code='WEB_LANDING'"); bk=sql(f"select id from buchungen where kunden_id='{kid}' and produkt_code='KI_ONE'")
sql(f"update buchungen set status='aktiv' where kunden_id='{kid}'")
def par(_): return httpx.Client(base_url=B,headers=H,cookies=a.cookies,timeout=60).post(P+"/umsetzung/anlegen").status_code
with cf.ThreadPoolExecutor(4) as ex: st=list(ex.map(par,range(4)))
chk("Parallel angelegt: genau ein Auftrag",all(s==200 for s in st) and sql(f"select count(*) from umsetzungsuebergaben where kunden_id='{kid}'")=="1",st)
# B10: Mitarbeiter mit Einschränkung und weiterer Volladmin
a.post("/api/admin/mitarbeiter",json={"email":f"e318{sfx}@t.de","name":"Eva Eingeschraenkt","rechte":["kunden","leads","nachrichten"]}); httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"e318{sfx}@t.de"),"password":"MaxPasswort1234"})
eva=sql(f"select id from benutzer where email='e318{sfx}@t.de'")
r=a.post(P+"/umsetzung/zuweisen",json={"benutzer_id":eva}); chk("B10 Zuweisung an eingeschränkten Admin abgewiesen",r.status_code==400,r.text)
e=httpx.Client(base_url=B,headers=H); e.post("/api/login",json={"email":f"e318{sfx}@t.de","password":"MaxPasswort1234"})
r=e.post(P+"/umsetzung/uebernehmen"); chk("B10 Eingeschränkter Admin kann nicht übernehmen",r.status_code in (400,403),r.text)
chk("B10 Kein Verantwortlicher gesetzt",sql(f"select coalesce(verantwortlich_id::text,'-') from umsetzungsuebergaben where kunden_id='{kid}'")=="-")
r=a.post(P+"/umsetzung/uebernehmen"); chk("B10 Volladmin übernimmt",r.status_code==200 and r.json()["uebergabe"]["verantwortlich_id"],r.text)
a1=r.json()["uebergabe"]["id"]
# Aufgaben Leistung 1
a.post(f"{P}/buchungen/{bw}/aufgaben-erzeugen"); chk("Aufgaben erzeugt",int(sql(f"select count(*) from aufgaben where buchung_id='{bw}'"))>0)
# Abschluss 1. Auftrag, zweiter paralleler Auftrag
r=a.post(P+"/umsetzung/abschliessen"); chk("Erster Auftrag abgeschlossen",r.status_code==200 and r.json()["uebergabe"]["status"]=="abgeschlossen",r.text)
chk("Anlegen ohne 'neu' gibt den vorhandenen Auftrag zurück",a.post(P+"/umsetzung/anlegen").json()["uebergabe"]["id"]==a1)
chk("Weiterer Auftrag ohne Titel abgewiesen",a.post(P+"/umsetzung/anlegen",json={"neu":True}).status_code==400)
r=a.post(P+"/umsetzung/anlegen",json={"neu":True,"titel":"Relaunch Website"}); chk("Zweiter Auftrag nach Abschluss",r.status_code==200 and r.json()["uebergabe"]["auftrag_nr"]==2,r.text); a2=r.json()["uebergabe"]["id"]
r=a.post(P+"/umsetzung/anlegen",json={"neu":True,"titel":"Anzeigen parallel"}); chk("Dritter, paralleler Auftrag möglich",r.status_code==200 and r.json()["uebergabe"]["auftrag_nr"]==3,r.text); a3=r.json()["uebergabe"]["id"]
chk("Drei Aufträge nebeneinander, Historie von 1 unverändert",sql(f"select string_agg(auftrag_nr||status,',' order by auftrag_nr) from umsetzungsuebergaben where kunden_id='{kid}'")=="1abgeschlossen,2offen,3offen")
# Verantwortliche je Auftrag
ch2=sql("select id from benutzer where email='chef@test.de'")
r=a.post(P+f"/umsetzung/zuweisen?auftrag={a2}",json={"benutzer_id":ch2}); chk("Auftrag 2 zugewiesen",r.status_code==200,r.text)
chk("Auftrag 3 ohne Verantwortlichen, Auftrag 1 unverändert",sql(f"select coalesce(verantwortlich_id::text,'-') from umsetzungsuebergaben where id='{a3}'")=="-" and sql(f"select status from umsetzungsuebergaben where id='{a1}'")=="abgeschlossen")
# Leistung einem Auftrag zuordnen: Aufgaben folgen dessen Verantwortlichem
r=a.post(P+f"/umsetzung/leistungen?auftrag={a2}",json={"buchung_id":bk}); chk("Leistung Auftrag 2 zugeordnet",r.status_code==200 and sql(f"select umsetzung_id from buchungen where id='{bk}'")==a2,r.text)
# Rückfragen je Auftrag
r=a.post(P+f"/umsetzung/rueckfragen?auftrag={a3}",json={"frage":"Welche Kampagne ist gemeint?","an_typ":"admin"}); chk("Rückfrage an Auftrag 3",r.status_code==200,r.text)
chk("Rückfrage blockiert nur Auftrag 3",a.get(P+f"/umsetzung?auftrag={a2}").json()["offene_rueckfragen"]==0 and a.get(P+f"/umsetzung?auftrag={a3}").json()["offene_rueckfragen"]==1)
# Wiedereröffnung
chk("Wiedereröffnung ohne Begründung abgewiesen",a.post(P+f"/umsetzung/wiedereroeffnen?auftrag={a1}",json={"grund":"kurz"}).status_code==422)
r=a.post(P+f"/umsetzung/wiedereroeffnen?auftrag={a1}",json={"grund":"Kunde reklamiert Fehler im Impressum der Website"}); chk("Wiedereröffnung mit Begründung",r.status_code==200 and r.json()["uebergabe"]["status"]!="abgeschlossen",r.text)
chk("Wiedereröffnung protokolliert",sql(f"select count(*) from audit_log where aktion='umsetzung_wiedergeoeffnet' and kunden_id='{kid}'")!="0")
chk("Nicht abgeschlossener Auftrag nicht wiederöffenbar",a.post(P+f"/umsetzung/wiedereroeffnen?auftrag={a3}",json={"grund":"Unnötig, aber lang genug"}).status_code==409)
# B10 verwaist: Verantwortlichen nachträglich einschränken / deaktivieren
sql(f"update benutzer set aktiv=false where email='e318{sfx}@t.de'")
sql(f"update umsetzungsuebergaben set verantwortlich_id='{eva}', verantwortlich_name='Eva Eingeschraenkt' where id='{a3}'")
ak=a.get(P+"/auftragsakte").json(); chk("B10 Verwaister Verantwortlicher als Blockade in der Akte",any(h["code"]=="verantwortlicher_verwaist" for h in ak["hinweise"]),ak["hinweise"])
sql(f"update benutzer set aktiv=true where email='e318{sfx}@t.de'")
ak=a.get(P+"/auftragsakte").json(); chk("B10 Auch bei aktivem, aber eingeschränktem Admin verwaist",any(h["code"]=="verantwortlicher_verwaist" for h in ak["hinweise"]))
r=a.post(P+f"/umsetzung/uebernehmen?auftrag={a3}"); chk("Kontrollierte Übernahme durch Volladmin beendet die Blockade",r.status_code==200 and not any(h["code"]=="verantwortlicher_verwaist" for h in a.get(P+"/auftragsakte").json()["hinweise"]))
