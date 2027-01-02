"""Nachprüfung 2, Befunde 1-3: Vorgänger je Leistungsperiode, eindeutige Freigabe-Zuordnung (Auftrag, Periode, Liefergegenstand), Altfreigaben ohne Versionsnachweis."""
import httpx, time, subprocess, os, sys, datetime
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db as _db, freigabestand as _fs
_db.open_pool()
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def freigeben(fid):
    sql(f"update kundenfreigaben set status='freigegeben', entschieden_am=now() where id='{fid}'")
    with _db.tx("system") as cur:
        s,h=_fs.aktuell(cur,fid); _fs.festhalten(cur,fid,s,h)
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time())+3340)
def kunde(n): return a.post("/api/admin/kunden",json={"firma":f"{n} {sfx}","email":f"{n.lower()}{sfx}@kunde-extern.de"}).json()["id"]
kid=kunde("P334"); P=f"/api/admin/kunden/{kid}"
def buchen(code,k=None,status="aktiv"):
    k=k or kid; Pk=f"/api/admin/kunden/{k}"
    a.post(Pk+"/buchungen",json={"produkt_code":code}); b=sql(f"select id from buchungen where kunden_id='{k}' and produkt_code='{code}' order by erstellt_am desc limit 1")
    sql(f"update buchungen set status='{status}' where id='{b}'")
    a.post(f"{Pk}/buchungen/{b}/umfang/uebernehmen"); a.put(f"{Pk}/buchungen/{b}/umfang",json={"umfang":"x","grenzen":"y","zuarbeit":"z","zusagen":"w"}); a.post(f"{Pk}/buchungen/{b}/umfang/bestaetigen"); a.post(f"{Pk}/buchungen/{b}/aufgaben-erzeugen")
    return b
def tid(b,s,per=None): return sql(f"select id from aufgaben where buchung_id='{b}' and vorlage_schluessel='{s}' and periode {'is null' if per is None else chr(61)+chr(39)+per+chr(39)} limit 1")
def erledigen(t,**kw): return a.patch(f"/api/admin/aufgaben/{t}",json={"status":"erledigt",**kw})
def lage(t): return {x["id"]:x for x in a.get(P+"/aufgaben-lage").json()}.get(t)
heute=datetime.date.today(); P0=heute.strftime("%Y-%m"); nxt=(heute.replace(day=1)+datetime.timedelta(days=32)).replace(day=1); P1=nxt.strftime("%Y-%m")
def folge(b,schl,per,status="offen"):
    """Aufgabe einer weiteren Periode (so wie der monatliche Lauf sie erzeugt)."""
    sql(f"insert into aufgaben (kunden_id,titel,zustaendig,quelle,auto_schluessel,buchung_id,vorlage_status,vorlage_schluessel,periode,status) select kunden_id,titel,zustaendig,'auto','lv:{b}:{schl}:{per}',buchung_id,vorlage_status,vorlage_schluessel,'{per}','{status}' from aufgaben where buchung_id='{b}' and vorlage_schluessel='{schl}' and periode='{P0}' on conflict do nothing")
    return tid(b,schl,per)
# ================= 1. Vorgänger je Periode
s1=buchen("SOCIAL_START")
chk("Aufgaben der Periode tragen ihre Leistungsperiode",sql(f"select count(*) from aufgaben where buchung_id='{s1}' and vorlage_schluessel like 'socialstart_%' and periode='{P0}'")=="5",sql(f"select string_agg(periode,',') from aufgaben where buchung_id='{s1}'"))
n0=sql(f"select count(*) from aufgaben where buchung_id='{s1}'"); a.post(f"{P}/buchungen/{s1}/aufgaben-erzeugen"); a.post(f"{P}/buchungen/{s1}/aufgaben-erzeugen")
chk("Wiederholte Aufgabenerzeugung erzeugt keine Duplikate",sql(f"select count(*) from aufgaben where buchung_id='{s1}'")==n0)
plan0=tid(s1,"socialstart_plan",P0); inh0=tid(s1,"socialstart_inhalte",P0)
plan1=folge(s1,"socialstart_plan",P1); inh1=folge(s1,"socialstart_inhalte",P1)
chk("Periode 2 angelegt",bool(plan1) and bool(inh1) and plan1!=plan0)
chk("Beide Perioden: Inhalte blockiert, solange der Plan der eigenen Periode offen ist",lage(inh0)["zustand"]=="blockiert" and lage(inh1)["zustand"]=="blockiert",(lage(inh0),lage(inh1)))
chk("Plan Periode 1 erledigen",erledigen(plan0).status_code==200)
chk("Vorperiode erledigt, aktuelle offen: Nachfolger der neuen Periode bleibt blockiert",lage(inh1)["zustand"]=="blockiert" and erledigen(inh1).status_code==409)
chk("Nachfolger der Periode mit erledigtem Vorgänger ist bereit",lage(inh0)["zustand"]=="bereit")
chk("Plan Periode 2 erledigen; dann ist der Nachfolger Periode 2 bereit",erledigen(plan1).status_code==200 and lage(inh1)["zustand"]=="bereit")
# fehlender und abgebrochener Vorgänger
per2=(nxt.replace(day=1)+datetime.timedelta(days=32)).replace(day=1).strftime("%Y-%m")
inh2=folge(s1,"socialstart_inhalte",per2)
r=erledigen(inh2); chk("Fehlender Vorgänger (keine Plan-Aufgabe der Periode) blockiert",r.status_code==409 and "fehlt" in r.text,r.text[:200])
plan2=folge(s1,"socialstart_plan",per2,"abgebrochen")
r=erledigen(inh2); chk("Abgebrochener Vorgänger blockiert",r.status_code==409 and "fehlt" in r.text,r.text[:200])
r=erledigen(inh2,ausnahme_grund="Plan wurde mündlich abgestimmt, Protokoll folgt"); chk("Begründete Ausnahme über das bestehende Verfahren möglich und protokolliert",r.status_code==200 and int(sql(f"select count(*) from audit_log where aktion='aufgabe_ausnahme' and kunden_id='{kid}'"))>=1,r.text[:200])
# andere Buchung
s2=buchen("SOCIAL_START"); plan_b=tid(s2,"socialstart_plan",P0); inh_b=tid(s2,"socialstart_inhalte",P0)
sql(f"update aufgaben set status='erledigt', erledigt_am=now() where buchung_id='{s1}' and vorlage_schluessel='socialstart_plan'")
chk("Aufgaben einer anderen Buchung erfüllen die Voraussetzung nicht",lage(inh_b)["zustand"]=="blockiert",lage(inh_b))
# Bestandsdaten ohne Periode: sichtbar zur Klärung
sql(f"update aufgaben set periode=null where id='{inh_b}'")
l=lage(inh_b); chk("Wiederkehrende Aufgabe ohne bestimmbare Periode: Klärung sichtbar, nicht stillschweigend bereit",l["zustand"]=="blockiert" and any(f["art"]=="klaerung" for f in l["offene_voraussetzungen"]),l)
sql(f"update aufgaben set periode='{P0}', status='erledigt', erledigt_am=now() where id='{inh_b}'")
# einmalige Voraussetzung (Ads-Kette) unverändert
g1=buchen("GOOGLE_ADS_AGENT"); z=tid(g1,"ads_zugaenge"); zi=tid(g1,"ads_ziel")
chk("Einmalige Voraussetzung: blockiert bis erledigt, danach bereit",lage(zi)["zustand"]=="blockiert" and erledigen(z).status_code==200 and lage(zi)["zustand"]=="bereit")
# ================= 2. Freigaben eindeutig
def frei(titel,buchung,**kw): 
    r=a.post(P+"/freigaben-kunden",json={"titel":titel,"art":"social","inhalt":"Inhalt "+titel,"buchung_id":buchung,**kw}); return r.json().get("id"),r
sf0=tid(s1,"socialstart_freigabe",P0); sf1=folge(s1,"socialstart_freigabe",P1)
sql(f"update aufgaben set status='offen', erledigt_am=null where buchung_id='{s1}' and vorlage_schluessel='socialstart_inhalte'")
for t in (tid(s1,"socialstart_inhalte",P0),tid(s1,"socialstart_inhalte",P1)): erledigen(t)
chk("Freigabe-Aufgabe ohne Freigabe blockiert",erledigen(sf0).status_code==409)
# Website-Freigabe erfüllt keine Ads-Freigabe
w=buchen("WEB_LANDING","" or None,"aktiv"); fw,_=frei("Entwurf Website",w,art="website"); freigeben(fw)
for x in ("ads_einrichtung","ads_zugaenge"): pass
erledigen(zi); erledigen(tid(g1,"ads_einrichtung"))
r=erledigen(tid(g1,"ads_freigabe")); chk("Website-Freigabe erfüllt keine Ads-Freigabe",r.status_code==409 and "Kundenfreigabe" in r.text,r.text[:200])
# Freigabe für Auftrag A erfüllt Auftrag B nicht
fa,_=frei("Beiträge A",s1); freigeben(fa)
r=erledigen(tid(s2,"socialstart_freigabe",P0)); chk("Freigabe für Auftrag A erfüllt Auftrag B nicht",r.status_code==409,r.text[:200])
# Periode
fa0=sql(f"select periode from kundenfreigaben where id='{fa}'"); chk("Freigabe erhält die Leistungsperiode des wiederkehrenden Auftrags",fa0==P0,fa0)
chk("Periode 1 erledigen (passende unveränderte Freigabe)",erledigen(sf0).status_code==200)
r=erledigen(sf1); chk("Freigabe der Periode 1 erfüllt die Periode 2 nicht",r.status_code==409,r.text[:200])
# Inhalt A erfüllt Inhalt B nicht (Liefergegenstand)
sql(f"insert into aufgaben (kunden_id,titel,quelle,auto_schluessel,buchung_id,vorlage_status,vorlage_schluessel,periode) select kunden_id,'Zweiter Inhalt','auto','lv:{s1}:zweit:{P0}',buchung_id,vorlage_status,vorlage_schluessel,periode from aufgaben where id='{sf0}'")
sfB=sql(f"select id from aufgaben where auto_schluessel='lv:{s1}:zweit:{P0}'")
fA,_=frei("Inhalt A",s1,aufgabe_id=sf0); freigeben(fA)
sql(f"update kundenfreigaben set aufgabe_id='{sf0}' where id='{fa}'")   # Altfreigabe A ist an Inhalt A gebunden
r=erledigen(sfB); chk("Freigabe für Inhalt A erfüllt Inhalt B nicht (Liefergegenstand)",r.status_code==409,r.text[:200])
r=a.post(P+"/freigaben-kunden",json={"titel":"x","art":"social","aufgabe_id":sfB,"buchung_id":g1}); chk("Aufgabe und Leistung müssen zusammenpassen (serverseitig)",r.status_code==400,r.text[:200])
# Geänderte Inhalte benötigen neue Freigabe
sql(f"update kundenfreigaben set inhalt='geändert nach Freigabe' where id='{fA}'")
with _db.tx("system") as cur: ok,grund=_fs.gueltig(cur,fA)
chk("Geänderter Inhalt: Freigabe gilt nicht mehr",not ok and "Neue Freigabe" in grund,grund)
# Fremder Kunde
k2=kunde("Q334"); b2=buchen("SOCIAL_START",k2)
r=a.post(f"/api/admin/kunden/{k2}/freigaben-kunden",json={"titel":"x","art":"social","aufgabe_id":sf0}); chk("Fremde Aufgabe eines anderen Kunden abgewiesen",r.status_code==400,r.text[:200])
r=a.post(f"/api/admin/kunden/{k2}/freigaben-kunden",json={"titel":"x","art":"social","buchung_id":s1}); chk("Fremder Auftrag abgewiesen",r.status_code==400,r.text[:200])
chk("Freigabe eines Kunden schaltet den anderen nicht frei",erledigen(tid(b2,"socialstart_freigabe",P0)).status_code==409)
# ================= 3. Altfreigaben
sf_alt=tid(s2,"socialstart_freigabe",P0)
sql(f"update aufgaben set status='offen', erledigt_am=null where id='{sf_alt}'")
sql(f"insert into kundenfreigaben (kunden_id,titel,art,inhalt,status,entschieden_am,buchung_id,periode,angefragt_von) values ('{kid}','Altbestand ohne Stand','social','alt','freigegeben',now(),'{s2}','{P0}','alt')")
r=erledigen(sf_alt); chk("Altfreigabe ohne gespeicherten Stand schaltet keine Leistung frei",r.status_code==409 and "erneute Freigabe" in r.text,r.text[:300])
chk("Historie bleibt erhalten (Datensatz unverändert freigegeben, ohne Stand)",sql(f"select status||'|'||coalesce(stand_hash,'-') from kundenfreigaben where titel='Altbestand ohne Stand'")=="freigegeben|-")
sql(f"insert into kundenfreigaben (kunden_id,titel,art,inhalt,status,entschieden_am,angefragt_von) values ('{kid}','Alt ohne Auftrag','social','x','freigegeben',now(),'alt')")
bl=a.get("/api/admin/blockaden").json()["liste"]; chk("Bestandsfreigaben ohne Stand/Auftrag erscheinen zur Klärung",sum(1 for b in bl if b["kunden_id"]==kid and b["code"]=="freigabe_klaerung")>=2,[b["text"] for b in bl if b["kunden_id"]==kid])
# fehlende Demo-Bindung
fd=sql(f"insert into kundenfreigaben (kunden_id,titel,art,inhalt,status,entschieden_am,demo_name,stand_hash,freigegebener_stand,angefragt_von) values ('{kid}','Alt Demo','website','x','freigegeben',now(),'demo-gibt-es-nicht-{sfx}','abc','{{}}'::jsonb,'alt') returning id")
with _db.tx("system") as cur: ok,grund=_fs.gueltig(cur,fd.split()[0])
chk("Fehlende Demo-Bindung gilt nicht als Nachweis für aktuelle Demo-Dateien",not ok and "Demo" in grund,grund)
# Begründete Ausnahme
r=erledigen(sf_alt,ausnahme_grund="Kunde hat telefonisch freigegeben, Notiz im Protokoll"); chk("Bewusste Einzelentscheidung mit Begründung und Protokoll",r.status_code==200 and sql(f"select ausnahme_von from aufgaben where id='{sf_alt}'")=="chef@test.de")
# Neue ordnungsgemäße Freigabe funktioniert
sql(f"update aufgaben set status='offen', erledigt_am=null, ausnahme_grund=null where id='{sf_alt}'")
fn,_=frei("Neu ordentlich",s2); freigeben(fn)
r=erledigen(sf_alt); chk("Neue ordnungsgemäße Freigabe funktioniert",r.status_code==200,r.text+sql(f"select id,status,periode,buchung_id='{s2}',stand_hash is not null from kundenfreigaben where id='{fn}'"))
