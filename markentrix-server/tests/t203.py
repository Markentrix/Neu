"""Spielregeln: Admin pflegt Texte, Vertriebler liest und bestätigt, Einarbeitungs-Checkliste (Spielregeln, Übungsmodus), Willkommensmail nennt die Erreichbarkeit."""
import httpx, time, subprocess, email
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m): return "".join(x.get_payload(decode=True).decode("utf8","replace") for x in m.walk() if x.get_content_type()=="text/plain")
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3300)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
adr=f"regel{sfx}@v.de"
p=a.post("/api/admin/vertrieb/partner",json={"name":f"Regel Test {sfx}","email":adr,"status":"aktiv"}).json(); pid=p["id"]
tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
d=a.get("/api/admin/einstellungen/spielregeln").json()
chk("Admin sieht fünf Startblöcke",all(d[k] for k in ("ablauf","sagen","datenschutz","nach_termin","hilfe")) and d["erreichbar"]=="" and "Preise am Telefon" in d["sagen"],d)
r=a.put("/api/admin/einstellungen/spielregeln",json={**{k:d[k] for k in ("ablauf","sagen","datenschutz","nach_termin","hilfe")},"hilfe":"","erreichbar":"Mo bis Fr 9 bis 17 Uhr","video_link":"http://unsicher"})
chk("Videolink ohne https abgelehnt",r.status_code==400)
r=a.put("/api/admin/einstellungen/spielregeln",json={**{k:d[k] for k in ("ablauf","sagen","datenschutz","nach_termin")},"hilfe":"","erreichbar":"Mo bis Fr 9 bis 17 Uhr","video_link":"https://example.com/einfuehrung"})
chk("Speichern klappt",r.status_code==200,r.text)
httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"RegelPasswort123456"}); time.sleep(2)
v=httpx.Client(base_url=B,headers=H,timeout=90); assert v.post("/api/login",json={"email":adr,"password":"RegelPasswort123456"}).status_code==200
s=v.get("/api/vertrieb/spielregeln").json()
chk("Vertriebler sieht die Blöcke ohne den geleerten",[b["code"] for b in s["bloecke"]]==["ablauf","sagen","datenschutz","nach_termin"] and s["erreichbar"].startswith("Mo bis Fr") and s["video_link"].startswith("https://") and not s["gelesen"],s)
chk("Admin-Route für Vertriebler gesperrt",v.get("/api/admin/einstellungen/spielregeln").status_code==403)
chk("Ohne Login: 401",httpx.Client(base_url=B,headers=H).get("/api/vertrieb/spielregeln").status_code==401)
def pk(c): return {x["code"]:x["erledigt"] for x in c.get("/api/vertrieb/einarbeitung").json()["punkte"]}
chk("Checkliste zeigt Spielregeln und Übung als offen",pk(v).get("spielregeln") is False and pk(v).get("uebung") is False,pk(v))
chk("Spielregeln bestätigen",v.post("/api/vertrieb/einarbeitung/spielregeln-gelesen").status_code==200 and pk(v)["spielregeln"] is True and v.get("/api/vertrieb/spielregeln").json()["gelesen"] is True)
v.post("/api/vertrieb/verpflichtung",json={"name":"Regel Test","akzeptiert":True})
chk("Übung bestätigen",v.post("/api/vertrieb/einarbeitung/uebung-gemacht").status_code==200 and pk(v)["uebung"] is True)
ap={x["code"]:x["erledigt"] for x in a.get(f"/api/admin/vertrieb/partner/{pid}/einarbeitung").json()["punkte"]}
chk("Admin sieht denselben Stand",ap.get("spielregeln") is True and ap.get("uebung") is True,ap)
m=[x for x in mails() if adr in str(x["To"]) and "ersten Schritte" in str(x["Subject"] or "")]
chk("Willkommensmail nennt die Erreichbarkeit",len(m)==1 and "Mo bis Fr 9 bis 17 Uhr" in text(m[0]),m and text(m[0])[-300:])
