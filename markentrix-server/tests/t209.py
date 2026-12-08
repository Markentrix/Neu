"""Praktikant/Testvertriebler: Handelsvertretervertrag optional (vertrag_erforderlich)."""
import httpx, time
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3900)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
def neu(name,**k):
    adr=f"{name}{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} {sfx}","email":adr,"status":"aktiv",**k}).json()["id"]
    tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"PraktPasswort2026xx"})
    v=httpx.Client(base_url=B,headers=H,timeout=90); assert v.post("/api/login",json={"email":adr,"password":"PraktPasswort2026xx"}).status_code==200; v.post("/api/vertrieb/verpflichtung",json={"name":"Test Person","akzeptiert":True})
    return pid,v
sp=a.get("/api/admin/einstellungen/spielregeln").json()
def setz(an): return a.put("/api/admin/einstellungen/spielregeln",json={**{k:sp[k] for k in ("ablauf","sagen","datenschutz","nach_termin","hilfe","erreichbar","video_link")},"pflicht_start":an}).status_code==200
pid,v=neu("prakt"); pid2,v2=neu("vollv")
chk("Standard: Vertrag nötig",a.get(f"/api/admin/vertrieb/partner/{pid}").json()["partner"]["vertrag_erforderlich"] is True)
chk("Admin schaltet Praktikant um",a.patch(f"/api/admin/vertrieb/partner/{pid}",json={"vertrag_erforderlich":False}).status_code==200 and a.get(f"/api/admin/vertrieb/partner/{pid}").json()["partner"]["vertrag_erforderlich"] is False)
codes=lambda c:[x["code"] for x in c.get("/api/vertrieb/einarbeitung").json()["punkte"]]
chk("Praktikant: Vertrag nicht in der Checkliste",("vertrag" not in codes(v)) and ("vertrag" in codes(v2)),(codes(v),codes(v2)))
chk("Praktikant: keine Bankverbindung für die Provision nötig",("iban" not in codes(v)) and ("iban" in codes(v2)),(codes(v),codes(v2)))
setz(True)
for c in (v,v2): c.post("/api/vertrieb/einarbeitung/spielregeln-gelesen")
import subprocess
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
sql(f"update vertriebspartner set eignung_erforderlich=false where id in ('{pid}','{pid2}')")
chk("Praktikant ohne Vertrag ist freigeschaltet (Sperre an)",v.get("/api/vertrieb/leads").status_code==200,v.get("/api/vertrieb/leads").text)
r=v2.get("/api/vertrieb/leads"); chk("Vertriebler mit Pflicht bleibt gesperrt",r.status_code==403 and "Handelsvertretervertrag" in r.text,r.text)
n=a.post("/api/admin/vertrieb/partner",json={"name":f"Neu Prakt {sfx}","status":"aktiv","vertrag_erforderlich":False}); chk("Beim Anlegen wählbar",n.status_code==200 and a.get(f"/api/admin/vertrieb/partner/{n.json()['id']}").json()["partner"]["vertrag_erforderlich"] is False)
u=a.get("/api/admin/vertraege/uebersicht") if False else None
setz(False)
