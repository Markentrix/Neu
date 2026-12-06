"""Ablauf nach der Terminbuchung: Closer-Zuteilung benachrichtigt (Glocke + Mail), Nachlauf nach dem Gespräch (Push nach 1 Stunde, nach 24 Stunden Wiedervorlage), Absage meldet auch dem Closer, E-Mail-Hinweis."""
import httpx, time, subprocess, sys, os, email, email.header, datetime
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+2400)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
def partner(name):
    p=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} {sfx}","email":f"{name.lower()}{sfx}@v.de","status":"aktiv"}).json(); pid=p["id"]
    l=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":f"{name.lower()}{sfx}@v.de","per_mail":False}).json()["einladungslink"].replace(B,"")
    httpx.post(B+"/api/einladung",headers=H,json={"token":l.split("token=")[1],"password":name+"Passwort123456"})
    c=httpx.Client(base_url=B,headers=H,timeout=90); assert c.post("/api/login",json={"email":f"{name.lower()}{sfx}@v.de","password":name+"Passwort123456"}).status_code==200
    return pid,c
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
S,cs=partner("Setterin"); C,cc=partner("Closerin")
def lead(tag,**kw):
    d={"firma":f"Nachlauf{tag} {sfx}","telefon":f"0511 77{ord(tag)}{sfx[-4:]}","ort":"Celle","plz":"29221","email":f"nl{tag}{sfx}@lead.de","ansprechpartner":"Frau Test"}; d.update(kw)
    r=a.post("/api/admin/leads",json=d); assert r.status_code==200,r.text; return r.json()["id"]
l1=lead("a",vertriebspartner_id=S)
def glocke(pid,teil): return int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{pid}' and n.titel like '{teil}%' and n.url like '%{l1}%'") or 0)
# ---- Closer zuteilen
r=a.put(f"/api/admin/leads/{l1}/closer",json={"closer_id":C}); chk("Closer zuteilen klappt",r.status_code==200,r.text)
time.sleep(1.5)
chk("Closer bekommt eine Meldung „Neuer Lead für dich“",glocke(C,"Neuer Lead für dich")==1)
chk("Setter erfährt, wer übernimmt",glocke(S,"Closer zugeteilt")==1)
chk("Closer bekommt eine Mail",any(f"closerin{sfx}@v.de" in str(m["To"]) and "Neuer Lead für dich" in str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))) for m in mails()))
r=a.put(f"/api/admin/leads/{l1}/closer",json={"closer_id":None}); chk("Zuteilung aufheben klappt ohne Meldung",r.status_code==200 and glocke(C,"Neuer Lead für dich")==1)
a.put(f"/api/admin/leads/{l1}/closer",json={"closer_id":C})
# ---- Nachlauf
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import gespraechsnachlauf, push, db
db.open_pool()
gesendet=[]
push.senden=lambda ids,titel,text,url="/",tag=None,sofort=False: gesendet.append((list(ids),titel,text,url,tag))
sql(f"update leads set status='termin' where id='{l1}'")
gid=sql(f"insert into gespraechstermine (start, ende, name, email, telefon, lead_id, token, gebucht_von) values (now()-interval '90 minutes', now()-interval '60 minutes','Frau Test','nla{sfx}@lead.de','0511 1','{l1}','tok{sfx}nachlauf0123456789','x') returning id").split("\n")[0]
gespraechsnachlauf.gespraech_nachlauf({})
chk("1 Stunde danach: Push „Wie lief das Gespräch?“ an Setter und Closer",len(gesendet)==1 and gesendet[0][1].startswith("Wie lief") and len(gesendet[0][0])==2,gesendet)
gespraechsnachlauf.gespraech_nachlauf({}); chk("… nur einmal",len(gesendet)==1)
chk("Lead bleibt noch auf „Termin“",sql(f"select status from leads where id='{l1}'")=="termin")
sql(f"update gespraechstermine set start=now()-interval '26 hours', ende=now()-interval '25 hours' where id='{gid}'")
gespraechsnachlauf.gespraech_nachlauf({})
chk("Nach 24 Stunden: zweiter Push „Gespräch ohne Ergebnis“",len(gesendet)==2 and gesendet[1][1].startswith("Gespräch ohne"),gesendet)
chk("Lead steht auf Wiedervorlage heute und nicht mehr auf „Termin“",sql(f"select status||' '||wiedervorlage_am from leads where id='{l1}'")=="antwort "+datetime.date.today().isoformat())
chk("Verlauf nennt das fehlende Ergebnis",int(sql(f"select count(*) from lead_aktivitaeten where lead_id='{l1}' and inhalt like 'Zum Gespräch wurde kein Ergebnis%'"))==1)
gespraechsnachlauf.gespraech_nachlauf({}); chk("Danach Ruhe",len(gesendet)==2)
# Ergebnis festgehalten -> kein Nachlauf
l2=lead("b",vertriebspartner_id=S)
sql(f"update leads set status='angebot' where id='{l2}'")
sql(f"insert into gespraechstermine (start, ende, name, email, telefon, lead_id, token, gebucht_von) values (now()-interval '2 hours', now()-interval '90 minutes','x','nlb{sfx}@lead.de','0511 2','{l2}','tok{sfx}nachlauf2223456789','x')")
gespraechsnachlauf.gespraech_nachlauf({}); chk("Lead schon weiterbewegt: kein Nachlauf",len(gesendet)==2)
# ---- Absage meldet auch dem Closer
l3=lead("c",vertriebspartner_id=S); a.put(f"/api/admin/leads/{l3}/closer",json={"closer_id":C})
sql(f"insert into gespraechstermine (start, ende, name, email, telefon, lead_id, token, gebucht_von) values (now()+interval '2 days', now()+interval '2 days 30 minutes','Frau C','nlc{sfx}@lead.de','0511 3','{l3}','tok{sfx}absage123456789012','x')")
vor=int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{C}' and n.titel='Gespräch abgesagt'"))
r=httpx.post(B+"/api/public/buchung/absagen",headers=H,data={"t":f"tok{sfx}absage123456789012"}); time.sleep(1.5)
nach=int(sql(f"select count(*) from benachrichtigungen n join benutzer b on b.id=n.benutzer_id where b.vertriebspartner_id='{C}' and n.titel='Gespräch abgesagt'"))
chk("Absage durch den Interessenten: Closer wird benachrichtigt",r.status_code==200 and nach==vor+1,(r.status_code,vor,nach))
# ---- E-Mail-Hinweis
l4=lead("d",vertriebspartner_id=S); sql(f"update leads set email=NULL where id='{l4}'")
j=cs.get(f"/api/vertrieb/leads/{l4}/slots").json(); chk("Lead ohne E-Mail: Slots melden email_ok=false",j.get("email_ok") is False,j)
j=cs.get(f"/api/vertrieb/leads/{l1}/slots").json(); chk("Lead mit E-Mail: email_ok=true",j.get("email_ok") is True,j)
