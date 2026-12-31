"""Audit F05: Vorgemerkte Mahnung zählt die Mahnstufe erst nach Freigabe hoch; Verwerfen lässt sie unverändert."""
import httpx, time, os, sys, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
a.put("/api/admin/einstellungen/zahlung",json={"glaeubiger_id":"DE98ZZZ09999999999","vorab_tage":3,"mahn_aktiv":True,"tage_1":7,"tage_2":21,"tage_3":35})
f=a.get("/api/admin/einstellungen/firma").json(); f["name"]=f["name"] or "Markentrix Test"; f.update({"strasse":"Weg 5","plz":"29221","ort":"Celle","steuernummer":"12/345/67890","email":"info@markentrix.de","inhaber":"Chris Test"}); a.put("/api/admin/einstellungen/firma",json=f)
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, mailfreigabe, routes_zahlung
db.open_pool()
sfx=str(int(time.time()))
def rechnung(n):
    kid=a.post("/api/admin/kunden",json={"firma":f"F05 {n} {sfx}","paket_code":"KI_ONE","email":f"f05{n}{sfx}@kunde-extern.de","ansprechpartner":"Tina Test","strasse":"Weg 1","plz":"29221","ort":"Celle"}).json()["id"]
    sql(f"update kunden set status='aktiv', email='f05{n}{sfx}@kunde-extern.de' where id='{kid}'")
    b=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"rechnung","betreff":"Web","positionen":[{"text":"Leistung","menge":1,"einheit":"","preis_cent":10000}]}).json()["id"]
    r=a.post(f"/api/admin/belege/{b}/ausstellen"); chk("Rechnung ausgestellt",r.status_code==200,r.text)
    sql(f"update belege set faellig_am=current_date-10, mahnstufe=0, mahn_am=null where id='{b}'")
    return b
def lauf():
    tok=mailfreigabe.QUELLE.set("mahnlauf")
    try: routes_zahlung.mahnlauf()
    finally: mailfreigabe.QUELLE.reset(tok)
b1=rechnung("a"); b2=rechnung("b")
lauf()
w={x["id"]:x for x in a.get("/api/admin/mail-ausgang").json()["wartend"]}
m1=sql(f"select id from mail_ausgang where beleg_id='{b1}' and status='wartet'"); m2=sql(f"select id from mail_ausgang where beleg_id='{b2}' and status='wartet'")
chk("F05: Mahnungen warten, kennen Rechnung und Stufe",bool(m1) and bool(m2) and sql(f"select mahnstufe from mail_ausgang where id={m1}")=="1")
chk("F05: Mahnstufe bleibt bis zur Freigabe 0",sql(f"select mahnstufe from belege where id='{b1}'")=="0")
r=a.post(f"/api/admin/mail-ausgang/{m1}/senden"); chk("F05: Freigabe sendet",r.status_code==200,r.text)
chk("F05: nach Freigabe Stufe 1 und mahn_am gesetzt",sql(f"select mahnstufe||'|'||(mahn_am=current_date) from belege where id='{b1}'")=="1|true")
chk("F05: Verwerfen",a.post(f"/api/admin/mail-ausgang/{m2}/verwerfen").status_code==200)
chk("F05: nach Verwerfen bleibt Stufe 0",sql(f"select mahnstufe from belege where id='{b2}'")=="0")
