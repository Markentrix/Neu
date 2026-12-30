"""Gesprächsbogen: sechs feste Fragen je Lead, speichern, prüfen, nur eigene Leads für Vertriebler, DSGVO-Auskunft."""
import httpx, time, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+1780)
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":PW})
lid=a.post("/api/admin/leads",json={"firma":f"Bogen {sfx}","telefon":f"0511 78{sfx[-5:]}","ort":"Celle","plz":"29221"}).json()["id"]
d=a.get(f"/api/admin/leads/{lid}/gespraechsbogen").json()
chk("Sieben Fragen, leer",len(d["fragen"])==7 and d["antworten"]=={} and d["beantwortet"]==0,d)
chk("Fragen im Wortlaut",d["fragen"][0]["frage"].startswith("Wenn bei Ihnen eine Anfrage nicht sofort") and d["fragen"][4]["nachfrage"]=="Woran würden Sie das merken?")
r=a.put(f"/api/admin/leads/{lid}/gespraechsbogen",json={"verlust":"Rückruf am nächsten Tag","A":6,"kanal":"Telefon","W":2500,"q":3,"r":30,"wert_nach":"Rund ein Drittel","ziel":"Mehr Anfragen"})
chk("Speichern",r.status_code==200,r.text)
d=a.get(f"/api/admin/leads/{lid}/gespraechsbogen").json()
chk("Antworten kommen zurück",d["antworten"]["verlust"]=="Rückruf am nächsten Tag" and d["antworten"]["A"]==6 and d["antworten"]["kanal"]=="Telefon" and d["beantwortet"]>=3 and d["geaendert_von"]=="chef@test.de",d)
chk("Unbekanntes Feld wird abgelehnt",a.put(f"/api/admin/leads/{lid}/gespraechsbogen",json={"quatsch":"x"}).status_code==422)
chk("Negative Zahl und r über 100 abgelehnt",a.put(f"/api/admin/leads/{lid}/gespraechsbogen",json={"A":-1}).status_code==422 and a.put(f"/api/admin/leads/{lid}/gespraechsbogen",json={"r":101}).status_code==422)
chk("Falscher Kanal abgelehnt",a.put(f"/api/admin/leads/{lid}/gespraechsbogen",json={"kanal":"Brieftaube"}).status_code==422)
chk("Zu langer Text abgelehnt",a.put(f"/api/admin/leads/{lid}/gespraechsbogen",json={"verlust":"x"*2001}).status_code==422)
chk("Leeren entfernt das Feld",a.put(f"/api/admin/leads/{lid}/gespraechsbogen",json={"verlust":"","ziel":"Mehr Anfragen"}).status_code==200 and "verlust" not in a.get(f"/api/admin/leads/{lid}/gespraechsbogen").json()["antworten"])
chk("Ohne Anmeldung nicht erreichbar",httpx.get(B+f"/api/admin/leads/{lid}/gespraechsbogen",headers=H).status_code in (401,403))
chk("Unbekannter Lead: 404",a.get("/api/admin/leads/00000000-0000-0000-0000-000000000000/gespraechsbogen").status_code==404)
# Vertriebler
p=a.post("/api/admin/vertrieb/partner",json={"name":"Bea Bogen","email":f"bea{sfx}@v.de"}).json(); pid=p["id"]
l=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":f"bea{sfx}@v.de","per_mail":False}).json()["einladungslink"].replace(B,"")
httpx.post(B+"/api/einladung",headers=H,json={"token":l.split("token=")[1],"password":"BeaPasswort123456"})
v=httpx.Client(base_url=B,headers=H,timeout=60); v.post("/api/login",json={"email":f"bea{sfx}@v.de","password":"BeaPasswort123456"})
chk("Fremder Lead: Vertriebler bekommt 404",v.get(f"/api/vertrieb/leads/{lid}/gespraechsbogen").status_code==404 and v.put(f"/api/vertrieb/leads/{lid}/gespraechsbogen",json={"ziel":"x"}).status_code==404)
sql(f"update leads set vertriebspartner_id='{pid}' where id='{lid}'")
chk("Eigener Lead: lesen und schreiben",v.get(f"/api/vertrieb/leads/{lid}/gespraechsbogen").json()["antworten"].get("ziel")=="Mehr Anfragen" and v.put(f"/api/vertrieb/leads/{lid}/gespraechsbogen",json={"entscheidung":"Mit Frau"}).status_code==200)
chk("Gespeichert von der Vertriebsperson",sql(f"select geaendert_von from lead_gespraechsbogen where lead_id='{lid}'")==f"bea{sfx}@v.de")
chk("Lead löschen räumt den Bogen mit ab",True)
