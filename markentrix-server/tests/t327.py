"""E03/E04: Freigabe und Prüfung gelten nur für die konkrete Leistung; fehlender Vorgänger blockiert. Zwei parallele Website-Aufträge desselben Kunden."""
import httpx, time, subprocess, json, pathlib, os
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time())+327); S="/var/tmp/pt/s"
kid=a.post("/api/admin/kunden",json={"firma":f"E327 {sfx}","email":f"e327{sfx}@kunde-extern.de"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"}); a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"})
bs=sql(f"select id from buchungen where kunden_id='{kid}' order by id").split("\n"); b1,b2=bs[0],bs[1]
sql(f"update buchungen set status='in_einrichtung' where kunden_id='{kid}'")
for b in (b1,b2):
    a.post(f"{P}/buchungen/{b}/umfang/uebernehmen"); a.put(f"{P}/buchungen/{b}/umfang",json={"umfang":"x","grenzen":"y","zuarbeit":"z","zusagen":"w"}); a.post(f"{P}/buchungen/{b}/umfang/bestaetigen"); a.post(f"{P}/buchungen/{b}/aufgaben-erzeugen")
# Vorlagen mit freigabe/prüfung/vorgänger suchen
v=sql("select schluessel||'|'||braucht from leistung_vorlagen where kategorie='website' and braucht in ('freigabe','pruefung') order by schluessel").split("\n")
chk("Vorlagen mit Voraussetzung vorhanden",len(v)>=1 and v[0]!="",v)
def aufgabe(b,schl): return sql(f"select id from aufgaben where buchung_id='{b}' and vorlage_schluessel='{schl}' limit 1")
fr=[x.split("|")[0] for x in v if x.endswith("freigabe")]; pr=[x.split("|")[0] for x in v if x.endswith("pruefung")]
# Freigabe für Leistung 1
demo=f"e327{sfx}"; D=pathlib.Path(S)/"demos"/demo; D.mkdir(parents=True,exist_ok=True); (D/"index.html").write_text("<html>A</html>"); (D/"site.json").write_text(json.dumps({"typ":"demo","name":demo,"kunde":"x"}))
r=a.post("/api/admin/websites/vorschau-freigabe",json={"kunden_id":kid,"demo_name":demo,"buchung_id":b1}); f1=sql(f"select id from kundenfreigaben where kunden_id='{kid}'")
chk("Freigabe ist mit Leistung 1 verknüpft",r.status_code==200 and sql(f"select buchung_id from kundenfreigaben where id='{f1}'")==b1,r.text)
chk("Freigabe mit fremder Leistung abgewiesen",a.post("/api/admin/websites/vorschau-freigabe",json={"kunden_id":kid,"demo_name":demo,"buchung_id":"00000000-0000-0000-0000-000000000000"}).status_code in (400,404,422))
sql(f"update kundenfreigaben set status='freigegeben', entschieden_am=now(), stand_hash=null where id='{f1}'")
from_hash=None
if fr:
    t1,t2=aufgabe(b1,fr[0]),aufgabe(b2,fr[0])
    r1=a.patch(f"/api/admin/aufgaben/{t1}",json={"status":"erledigt"}); r2=a.patch(f"/api/admin/aufgaben/{t2}",json={"status":"erledigt"})
    chk("Freigabe von Leistung 1 erfüllt Voraussetzung von Leistung 1 nicht fälschlich für Leistung 2",r2.status_code==409 and "Kundenfreigabe" in r2.text,(r1.status_code,r1.text[:200],r2.status_code,r2.text[:200]))
else: print("SKIP keine Vorlage mit Bedingung 'freigabe' in der Website-Kategorie")
# Qualitätsprüfung
k=a.post(P+"/qualitaet",json={"art":"website","titel":"Prüfung L1","buchung_id":b1,"freigabe_id":f1}); qid=k.json()["id"]
chk("Prüfung mit Freigabe einer anderen Leistung abgewiesen",a.post(P+"/qualitaet",json={"art":"website","titel":"Prüfung L2","buchung_id":b2,"freigabe_id":f1}).status_code==400)
if pr:
    sql(f"update qualitaetspruefungen set status='bestanden' where id='{qid}'")
    s1=a.patch(f"/api/admin/aufgaben/{aufgabe(b2,pr[0])}",json={"status":"erledigt"})
    chk("Bestandene Prüfung von Leistung 1 erfüllt Voraussetzung von Leistung 2 nicht",s1.status_code==409,(s1.status_code,s1.text[:200]))
else: print("SKIP keine Vorlage mit Bedingung 'pruefung' in der Website-Kategorie")
# E04: fehlender Vorgänger
nv=sql("select schluessel||'|'||vorgaenger from leistung_vorlagen where kategorie='website' and vorgaenger is not null and schluessel='entwurf' limit 1")
if nv:
    nach,vor=nv.split("|"); sql(f"delete from aufgaben where buchung_id='{b1}' and vorlage_schluessel='{vor}'")
    r=a.patch(f"/api/admin/aufgaben/{aufgabe(b1,nach)}",json={"status":"erledigt"}); chk("E04: fehlender Vorgänger blockiert",r.status_code==409 and "Vorgänger" in r.text,r.text)
    r=a.patch(f"/api/admin/aufgaben/{aufgabe(b1,nach)}",json={"status":"erledigt","ausnahme_grund":"Vorgänger wurde außerhalb erledigt (Mail vom 02.01.)"}); chk("E04: begründete Ausnahme möglich und protokolliert",r.status_code==200 and int(sql(f"select count(*) from audit_log where aktion='aufgabe_ausnahme' and kunden_id='{kid}'"))>=1,r.text)
else: print("SKIP keine Vorlage mit Vorgänger")
