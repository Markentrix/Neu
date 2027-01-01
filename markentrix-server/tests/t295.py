"""Audit F13/F15: Admin-Terminwechsel beachtet Sperren und Closer-Abwesenheit (nur ausdrücklich übersteuerbar); parallele Verschiebungen überlappen nicht."""
import httpx, time, subprocess, threading
from datetime import datetime, timedelta, timezone
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time()))
def z(tage,h,m=0): return (datetime.now(timezone.utc)+timedelta(days=tage)).replace(hour=h,minute=m,second=0,microsecond=0)
def termin(start,closer=None,n=""):
    ende=start+timedelta(minutes=30)
    return sql(f"insert into gespraechstermine (start,ende,name,email,token,closer_id) values ('{start.isoformat()}','{ende.isoformat()}','F13 {n}{sfx}','f13{n}{sfx}@x.de','tok{n}{sfx}',{('%r'%closer) if closer else 'NULL'}) returning id").splitlines()[0]
def verschieben(gid,start,uebersteuern=False):
    return a.post(f"/api/admin/gespraeche/{gid}/verschieben",json={"start":start.isoformat(),"mail":False,"uebersteuern":uebersteuern})
# F13a: Kalender-Sperre
g1=termin(z(20,8),n="a")
sperre=z(22,9)
sql(f"insert into kalender_eintraege (art,titel,start,ende) values ('sperre','Urlaub F13 {sfx}','{sperre.isoformat()}','{(sperre+timedelta(hours=2)).isoformat()}')")
r=verschieben(g1,sperre+timedelta(minutes=15)); chk("F13: Verschieben in Kalender-Sperre wird mit 409 und Hinweis abgelehnt",r.status_code==409 and r.json()["detail"].startswith("Sperre:"),r.text)
r=verschieben(g1,sperre+timedelta(minutes=15),True); chk("F13: ausdrücklich übersteuert geht",r.status_code==200,r.text)
chk("F13: Übersteuerung steht im Protokoll",int(sql("select count(*) from audit_log where aktion='gespraech_verschoben' and details::text like '%blockiert%'"))>=1)
# F13b: Closer abwesend
pid=sql(f"insert into vertriebspartner (name,email,status,unterrolle,abwesend_von,abwesend_bis) values ('Closer F13 {sfx}','c13{sfx}@v.de','aktiv','closer',current_date+30,current_date+40) returning id").splitlines()[0]
sql(f"insert into benutzer (email,name,rolle,vertriebspartner_id,aktiv,passwort_hash) values ('cb13{sfx}@v.de','Closer F13','vertrieb','{pid}',true,'x')")
g2=termin(z(25,8),closer=pid,n="b")
r=verschieben(g2,z(33,8)); chk("F13: Closer abwesend → 409",r.status_code==409 and "Closer" in r.json()["detail"],r.text)
r=verschieben(g2,z(26,8)); chk("F13: Closer anwesend → normal verschiebbar",r.status_code==200,r.text)
# F15: parallele, überlappend beginnende Verschiebungen
g3=termin(z(27,8),n="c"); g4=termin(z(27,12),n="d")
erg=[]
bar=threading.Barrier(2)
def lauf(gid,start):
    c=httpx.Client(base_url=B,headers=H,timeout=60); c.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
    bar.wait(timeout=20)
    erg.append(c.post(f"/api/admin/gespraeche/{gid}/verschieben",json={"start":start.isoformat(),"mail":False}).status_code)
ts=[threading.Thread(target=lauf,args=(g3,z(28,10))),threading.Thread(target=lauf,args=(g4,z(28,10,15)))]
[t.start() for t in ts]; [t.join() for t in ts]
n=sql(f"select count(*) from gespraechstermine where status='gebucht' and id in ('{g3}','{g4}') and start >= '{z(28,10).isoformat()}' and start < '{z(28,11).isoformat()}'")
chk("F15: überlappende parallele Verschiebung: genau eine gelingt",sorted(erg)==[200,409] and n=="1",(erg,n))
