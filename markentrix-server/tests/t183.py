"""Videolink: fester Link je Closer, Überschreiben je Termin, allgemeiner Link; erscheint in Terminmail, Kalendereinladung, Erinnerung, Kalender-Abo und Übergabe."""
import httpx, time, subprocess, email, email.header
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def mail_an(adr):
    time.sleep(1.5); return [m for m in mails() if adr in str(m["To"])]
def volltext(m):
    t=""
    for p in m.walk():
        if p.get_content_type() in ("text/plain","text/calendar"): t+=(p.get_payload(decode=True) or b"").decode(errors="ignore")
    return t
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+1830)
a=httpx.Client(base_url=B,headers=H,timeout=90); a.post("/api/login",json={"email":"chef@test.de","password":PW})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
E={"aktiv":True,"dauer":30,"tage":14,"von":"09:00","bis":"17:00","wochentage":[1,2,3,4,5,6,7],"vorlauf_std":0,"ort":"Telefon oder Videocall","erlaubte_seiten":"markentrix.de","video_link":""}
chk("Buchung einschalten",a.put("/api/admin/einstellungen/buchung",json=E).status_code==200)
def partner(name,rolle):
    p=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} {sfx}","email":f"{name.lower()}{sfx}@v.de","status":"aktiv"}).json(); pid=p["id"]
    l=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":f"{name.lower()}{sfx}@v.de","per_mail":False}).json()["einladungslink"].replace(B,"")
    httpx.post(B+"/api/einladung",headers=H,json={"token":l.split("token=")[1],"password":name+"Passwort123456"})
    c=httpx.Client(base_url=B,headers=H,timeout=90); c.post("/api/login",json={"email":f"{name.lower()}{sfx}@v.de","password":name+"Passwort123456"})
    a.patch(f"/api/admin/vertrieb/partner/{pid}",json={"unterrolle":rolle}); return pid,c
S,cs=partner("Setter","setter"); C,cc=partner("Closer","closer")
chk("Ohne Eintrag ist der Videolink leer",cc.get("/api/vertrieb/videolink").json()["video_link"]=="")
chk("Nur https erlaubt",cc.put("/api/vertrieb/videolink",json={"video_link":"http://x.de/raum"}).status_code==400 and cc.put("/api/vertrieb/videolink",json={"video_link":"javascript:alert(1)"}).status_code==400 and cc.put("/api/vertrieb/videolink",json={"video_link":"https://a.de/ b"}).status_code==400)
LINK_C="https://meet.example.org/closer-"+sfx
chk("Closer speichert seinen Link",cc.put("/api/vertrieb/videolink",json={"video_link":LINK_C}).status_code==200 and cc.get("/api/vertrieb/videolink").json()["video_link"]==LINK_C)
chk("Allgemeiner Link nur https",a.put("/api/admin/einstellungen/buchung",json={**E,"video_link":"ftp://x"}).status_code==400)
def lead(n):
    lid=a.post("/api/admin/leads",json={"firma":f"Video {n} {sfx} GmbH","telefon":f"0511 83{n}{sfx[-4:]}","ort":"Celle","plz":"29221","email":f"video{n}{sfx}@lead.de","ansprechpartner":"Herr Video"}).json()["id"]
    sql(f"insert into lead_gespraechsbogen(lead_id,antworten,geaendert_von) values ('{lid}',jsonb_build_object('verlust','x','W',1,'entscheidung','y'),'test') on conflict do nothing")
    a.patch(f"/api/admin/leads/{lid}",json={"vertriebspartner_id":S}); return lid
lid=lead(1)
assert a.put(f"/api/admin/leads/{lid}/closer",json={"closer_id":C}).status_code==200
sl=cs.get(f"/api/vertrieb/leads/{lid}/slots").json()["tage"]; start=sl[2]["slots"][3]["start"]
r=cs.post(f"/api/vertrieb/leads/{lid}/termin",json={"start":start,"zugestimmt":True}); chk("Setter bucht den Termin",r.status_code==200,r.text)
m=mail_an(f"video1{sfx}@lead.de")
chk("Kunde bekommt den Link des Closers in der Mail",m and LINK_C in volltext(m[-1]),[volltext(x)[:300] for x in m])
chk("Kalendereinladung enthält den Link",m and "LOCATION:" in volltext(m[-1]) and LINK_C.replace(",","") in volltext(m[-1]).split("LOCATION:")[1])
gid=sql(f"select id from gespraechstermine where lead_id='{lid}' and status='gebucht'")
ab=cc.get("/api/vertrieb/kalender-link/neu") if False else cc.post("/api/vertrieb/kalender-link/neu").json()["link"]["https"]
ics=httpx.get(ab).text
chk("Kalender-Abo des Closers zeigt den Link",LINK_C in ics,ics[:600])
u=cc.get(f"/api/vertrieb/leads/{lid}/uebergabe").json() if cc.get(f"/api/vertrieb/leads/{lid}/uebergabe").status_code==200 else {}
chk("Übergabe zeigt den Link",u.get("videolink")==LINK_C,u)
# Überschreiben je Termin
LINK_T="https://meet.example.org/nur-dieser-"+sfx
chk("Per Termin überschreiben",a.put(f"/api/admin/gespraeche/{gid}/videolink",json={"video_link":LINK_T}).json().get("wirksam")==LINK_T)
chk("Termin-Link geht nicht ohne https",a.put(f"/api/admin/gespraeche/{gid}/videolink",json={"video_link":"meet.example.org"}).status_code==400)
chk("Kalender zeigt jetzt den Termin-Link",LINK_T in httpx.get(ab).text and LINK_C not in httpx.get(ab).text)
chk("Closer darf den Termin-Link nicht über die Admin-Route setzen",cc.put(f"/api/admin/gespraeche/{gid}/videolink",json={"video_link":LINK_T}).status_code in (401,403))
# Verschieben: Mail mit neuem Link
n0=len(mail_an(f"video1{sfx}@lead.de")); neu=sl[3]["slots"][2]["start"]
r=a.post(f"/api/admin/gespraeche/{gid}/verschieben",json={"start":neu,"mail":True}); chk("Verschieben",r.status_code==200,r.text)
m=mail_an(f"video1{sfx}@lead.de"); chk("Verschiebe-Mail enthält den Termin-Link",len(m)>n0 and LINK_T in volltext(m[-1]),volltext(m[-1])[:300] if m else "")
# Erinnerung
sql(f"update gespraechstermine set start=now()+interval '90 minutes', ende=now()+interval '2 hours', erinnert_2=false, erinnert_24=false where id='{gid}'")
import os, sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db, jobs
from app.db import tx
db.open_pool()
n0=len(mail_an(f"video1{sfx}@lead.de"))
with tx("system") as cur: _c=jobs.einstellungen_lesen(cur)
jobs.gespraech_erinnerungen(_c)
m=mail_an(f"video1{sfx}@lead.de"); chk("Erinnerung enthält den Termin-Link",len(m)>n0 and LINK_T in volltext(m[-1]),volltext(m[-1])[:300] if m else "")
# Fallback: Termin-Link leeren -> Closer-Link; Closer-Link leeren -> allgemeiner Link
a.put(f"/api/admin/gespraeche/{gid}/videolink",json={"video_link":""}); chk("Ohne Termin-Link gilt der Closer-Link",LINK_C in httpx.get(ab).text)
cc.put("/api/vertrieb/videolink",json={"video_link":""}); a.put("/api/admin/einstellungen/buchung",json={**E,"video_link":"https://meet.example.org/allgemein-"+sfx})
chk("Ohne Closer-Link gilt der allgemeine Link",("allgemein-"+sfx) in httpx.get(ab).text)
a.put("/api/admin/einstellungen/buchung",json=E); chk("Ganz ohne Link steht keiner im Kalender","Videolink" not in httpx.get(ab).text)
# Website-Buchung ohne Closer: kein Link, wenn keiner hinterlegt
d=httpx.Client(base_url=B,headers=H).get("/api/public/buchung/slots").json()["tage"]; s2=d[4]["slots"][1]["start"]
r=httpx.post(B+"/api/public/buchung",headers=H,json={"start":s2,"name":"Web Video","email":f"web{sfx}@lead.de","einwilligung":True}); chk("Website-Buchung",r.status_code==200,r.text)
m=mail_an(f"web{sfx}@lead.de"); chk("Ohne Link steht kein Videolink in der Mail",m and "Videolink" not in volltext(m[-1]))
