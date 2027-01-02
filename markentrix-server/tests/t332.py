"""Leistungsabläufe Google Ads und Social Media: Aufgabenkette, Voraussetzungen je Leistung, zweiter paralleler Auftrag, Freigabe je Leistung und Version."""
import httpx, time, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
import os, sys
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db as _db, freigabestand as _fs
_db.open_pool()
def freigeben(fid):
    """Wie die Kundenentscheidung: Status freigegeben und den freigegebenen Stand festhalten (ohne Stand gilt eine Freigabe nicht mehr als Nachweis)."""
    sql(f"update kundenfreigaben set status='freigegeben', entschieden_am=now() where id='{fid}'")
    with _db.tx("system") as cur:
        s,h=_fs.aktuell(cur,fid); _fs.festhalten(cur,fid,s,h)

sfx=str(int(time.time())+3320)
kid=a.post("/api/admin/kunden",json={"firma":f"E332 {sfx}","email":f"e332{sfx}@kunde-extern.de"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
def buchen(code,status="in_einrichtung"):
    n=sql(f"select count(*) from buchungen where kunden_id='{kid}'"); a.post(P+"/buchungen",json={"produkt_code":code})
    b=sql(f"select id from buchungen where kunden_id='{kid}' and produkt_code='{code}' order by erstellt_am desc limit 1")
    sql(f"update buchungen set status='{status}' where id='{b}'")
    a.post(f"{P}/buchungen/{b}/umfang/uebernehmen"); a.put(f"{P}/buchungen/{b}/umfang",json={"umfang":"x","grenzen":"y","zuarbeit":"z","zusagen":"w"}); a.post(f"{P}/buchungen/{b}/umfang/bestaetigen"); a.post(f"{P}/buchungen/{b}/aufgaben-erzeugen")
    return b
def tasks(b): return sql(f"select string_agg(vorlage_schluessel,',' order by erstellt_am) from aufgaben where buchung_id='{b}'")
def tid(b,s): return sql(f"select id from aufgaben where buchung_id='{b}' and vorlage_schluessel='{s}' limit 1")
def erledigen(b,s,**kw): return a.patch(f"/api/admin/aufgaben/{tid(b,s)}",json={"status":"erledigt",**kw})
# ---- Google Ads
g1=buchen("GOOGLE_ADS_AGENT"); t=tasks(g1 or "")
chk("Google Ads: Einrichtungskette von Zugängen bis Start",bool(t) and all(x in t for x in ("ads_zugaenge","ads_ziel","ads_einrichtung","ads_freigabe","ads_start")) and "ads_ueberwachung" not in t,t)
r=erledigen(g1,"ads_ziel"); chk("Fehlende Kundenunterlagen/Zugänge: Zielsetzung blockiert",r.status_code==409 and "Vorgängeraufgabe" in r.text,r.text[:200])
chk("Zugänge abschließen",erledigen(g1,"ads_zugaenge").status_code==200)
chk("Dann Zielsetzung möglich",erledigen(g1,"ads_ziel").status_code==200)
chk("Einrichtung",erledigen(g1,"ads_einrichtung").status_code==200)
r=erledigen(g1,"ads_start"); chk("Start ohne Freigabe blockiert (Vorgänger offen)",r.status_code==409,r.text[:200])
r=erledigen(g1,"ads_freigabe"); chk("Freigabe-Aufgabe ohne Kundenfreigabe blockiert",r.status_code==409 and "Kundenfreigabe" in r.text,r.text[:200])
# Zweiter paralleler Auftrag desselben Kunden
g2=buchen("GOOGLE_ADS_AGENT"); chk("Zweiter Ads-Auftrag erhält eigene Aufgabenkette",bool(g2) and g2!=g1 and "ads_zugaenge" in tasks(g2) and tid(g1,"ads_zugaenge")!=tid(g2,"ads_zugaenge"),(g1,g2))
r=a.post(P+"/freigaben-kunden",json={"titel":"Anzeigen Kampagne 1","art":"text","inhalt":"Headline A","buchung_id":g1}); chk("Freigabe zu Auftrag 1 angefragt",r.status_code==200,r.text)
f1=sql(f"select id from kundenfreigaben where kunden_id='{kid}' and buchung_id='{g1}' order by angefragt_am desc limit 1")
chk("Freigabe mit fremdem Kunden-Auftrag abgewiesen",a.post(P+"/freigaben-kunden",json={"titel":"x","art":"text","buchung_id":"00000000-0000-0000-0000-000000000000"}).status_code in (400,404,422))
r=erledigen(g1,"ads_freigabe"); chk("Wartende Freigabe reicht nicht",r.status_code==409,r.text[:200])
sql(f"update kundenfreigaben set status='abgelehnt', entschieden_am=now() where id='{f1}'")
r=a.post(f"/api/admin/freigaben-kunden/{f1}/neue-version",json={"inhalt":"Headline B"}); chk("Nach „Änderung gewünscht“ neue Version",r.status_code==200,r.text)
f2=sql(f"select id from kundenfreigaben where vorgaenger_id='{f1}'"); chk("Neue Version behält die Leistung",sql(f"select buchung_id from kundenfreigaben where id='{f2}'")==g1)
r=erledigen(g1,"ads_freigabe"); chk("Abgelehnte alte Version zählt nicht",r.status_code==409,r.text[:200])
freigeben(f2)
r=erledigen(g2,"ads_freigabe"); chk("Freigabe von Auftrag 1 erfüllt die Voraussetzung von Auftrag 2 nicht",r.status_code==409,r.text[:200])
r=erledigen(g1,"ads_freigabe"); chk("Freigegebene neue Version erfüllt Auftrag 1",r.status_code==200,r.text[:200])
chk("Start nach Freigabe",erledigen(g1,"ads_start").status_code==200)
sql(f"update buchungen set status='aktiv' where id='{g1}'"); a.post(f"{P}/buchungen/{g1}/aufgaben-erzeugen")
chk("Nach dem Start: Überwachung und Ergebnisbericht laufen mit",all(x in tasks(g1) for x in ("ads_ueberwachung","ads_bericht")),tasks(g1))
# ---- Social Media
s1=buchen("SOCIAL_MEDIA","aktiv"); t=tasks(s1 or "")
chk("Social Media: Redaktionsplan, Inhalte, Freigabe, Veröffentlichung, Auswertung",bool(t) and all(x in t for x in ("social_plan","social_inhalte","social_freigabe","social_veroeffentlichung","social_auswertung")),t)
l1=buchen("LOCAL_VISIBILITY","aktiv"); chk("Andere Sichtbarkeits-Leistung bekommt keine Social-Aufgaben",bool(l1) and "social_plan" not in tasks(l1) and "einrichtung" in tasks(l1),tasks(l1))
r=erledigen(s1,"social_veroeffentlichung"); chk("Veröffentlichung ohne Freigabe blockiert",r.status_code==409,r.text[:200])
chk("Redaktionsplan",erledigen(s1,"social_plan").status_code==200); chk("Inhalte",erledigen(s1,"social_inhalte").status_code==200)
r=erledigen(s1,"social_freigabe"); chk("Freigabe-Aufgabe ohne Kundenfreigabe blockiert",r.status_code==409,r.text[:200])
a.post(P+"/freigaben-kunden",json={"titel":"Beiträge Juli","art":"social","buchung_id":s1}); fs=sql(f"select id from kundenfreigaben where kunden_id='{kid}' and buchung_id='{s1}' limit 1")
freigeben(fs)
chk("Freigabe je Leistung erfüllt Social-Freigabe",erledigen(s1,"social_freigabe").status_code==200)
chk("Veröffentlichung",erledigen(s1,"social_veroeffentlichung").status_code==200)
# Teilkündigung: Ads-Auftrag enden lassen, Social läuft weiter
sql(f"update buchungen set status='gekuendigt' where id='{g2}'")
chk("Nach Teilkündigung bleibt die andere Leistung bearbeitbar",erledigen(s1,"social_auswertung").status_code==200)
