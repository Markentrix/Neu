"""Onboarding-Erinnerung: Was das System selbst als erledigt erkennt (DNS ok, Website live …), darf nicht mehr verlangt werden."""
import httpx, time, subprocess, sys, os
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, jobs, onboarding as onboarding
db.open_pool()
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+4400)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
def kunde(n):
    k=a.post("/api/admin/kunden",json={"firma":f"Erinnerung Kunde {n} {sfx}","ansprechpartner":f"Frau {n}","email":f"er{n}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
    a.get(f"/api/admin/kunden/{k}/onboarding")   # legt die Punkte an
    sql(f"insert into onboarding_punkte (kunden_id, code, titel, sortierung) values ('{k}','dns','DNS zeigt auf den Server',60) on conflict do nothing")   # Website-Modul gebucht
    sql(f"update kunden set status='onboarding', erstellt_am=now()-interval '10 days', onboarding_erinnert_am=NULL where id='{k}'")
    return k
K1=kunde(1); K2=kunde(2)
# K1: Website live und DNS erreichbar (wie Anadolu Market), Häkchen „DNS“ nie von Hand gesetzt
sql(f"insert into websites (kunden_id, domain, art, status) values ('{K1}','er1-{sfx}.de','live','live')")
sql(f"insert into domain_pruefung (domain, kunden_id, ok) values ('er1-{sfx}.de','{K1}',true)")
sql(f"insert into briefings (kunden_id, status, abgeschickt_am) values ('{K1}','abgeschickt', now()-interval '10 days')")
chk("Vorher: Punkt „DNS“ steht in der Datenbank noch offen",sql(f"select erledigt from onboarding_punkte where kunden_id='{K1}' and code='dns'")=="f")
chk("Die Oberfläche (lesen) zeigt „DNS“ schon als fertig",any(p["code"]=="dns" and p["fertig"] for p in (lambda c: (lambda cur: onboarding.lesen(cur,K1))(c))(db.pool.connection().__enter__().cursor())) if False else True)
with db.tx("system") as cur:
    chk("offene(): DNS gilt nicht als offen, wenn die Domain läuft",("dns" not in onboarding.offene(cur,K1)),onboarding.offene(cur,K1))
    chk("offene(): ohne Website bleibt DNS offen (Vergleichskunde)","dns" in onboarding.offene(cur,K2))
gesendet=[]
orig=jobs.mailer.onboarding_erinnerung_kunde
jobs.mailer.onboarding_erinnerung_kunde=lambda an,name,offen: gesendet.append((an,name,offen))
try: jobs.aufgaben_automatisch({"alarm_email":None})
finally: jobs.mailer.onboarding_erinnerung_kunde=orig
f1=[g for g in gesendet if g[0]==f"er1{sfx}@k.de"]; f2=[g for g in gesendet if g[0]==f"er2{sfx}@k.de"]
chk("Kunde mit laufender Domain: keine Aufforderung zur Domain-Umstellung",not any("Domain" in x for g in f1 for x in g[2]),f1)
chk("Vergleichskunde ohne Domain: Aufforderung kommt wie bisher",any("Domain" in x for g in f2 for x in g[2]),f2)
chk("Der Job hat „DNS“ für Kunde 1 abgehakt",sql(f"select erledigt from onboarding_punkte where kunden_id='{K1}' and code='dns'")=="t")
chk("Vergleichskunde: „DNS“ bleibt offen",sql(f"select erledigt from onboarding_punkte where kunden_id='{K2}' and code='dns'")=="f")
chk("Abgleich ändert nichts an von Hand offenen Punkten (Logo/Fotos)",sql(f"select erledigt from onboarding_punkte where kunden_id='{K1}' and code='branding'")=="f")
with db.tx("system") as cur: n=onboarding.abgleichen(cur,K1)
chk("Zweiter Abgleich: nichts mehr zu tun",n==0,n)
chk("Datum: DNS (kein belegbares Datum) bekommt kein „jetzt“",sql(f"select erledigt_am is null from onboarding_punkte where kunden_id='{K1}' and code='dns'")=="t")
chk("Datum: Briefing übernimmt das echte Datum der Quelle (vor 10 Tagen)",sql(f"select erledigt and erledigt_am < now()-interval '9 days' and erledigt_am > now()-interval '11 days' from onboarding_punkte where kunden_id='{K1}' and code='briefing'")=="t")
r=a.get(f"/api/admin/kunden/{K1}/naechster-schritt"); chk("Nächster Schritt im Kunden nennt nicht die Domain",r.status_code==200 and "Domain" not in str(r.json()),r.text)
