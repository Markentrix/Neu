"""Einarbeitungs-Prüfung (Wissenstest, Probeanruf, Startsperre) und Auswertung nach Ansprache."""
import httpx, time, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+5300)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"pruef{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":"Pruef Test","email":adr,"status":"aktiv","vertrag_erforderlich":False}).json()["id"]
l=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":l,"password":"TeamPasswort2026xx"}); c=httpx.Client(base_url=B,headers=H,timeout=90)
assert c.post("/api/login",json={"email":adr,"password":"TeamPasswort2026xx"}).status_code==200
c.post("/api/vertrieb/verpflichtung",json={"name":"Pruef Test","akzeptiert":True})
subprocess.run(["su","postgres","-c",f"psql -q -h /var/tmp/pgtest -p 54329 markentrix -c \"update vertriebspartner set eignung_erforderlich=false where id='{pid}'\""],capture_output=True)
d=c.get("/api/vertrieb/pruefung").json()
chk("Standard aus, keine Fragen",d["aktiv"] is False and d["fragen"]==[],d)
chk("Abgeben ohne Einschalten 404",c.post("/api/vertrieb/pruefung",json={"antworten":[1]*10}).status_code==404)
chk("Kein Admin-Zugriff für Vertriebler",c.get("/api/admin/pruefung").status_code in (401,403))
chk("Einschalten",a.put("/api/admin/pruefung",json={"aktiv":True,"bestehen_prozent":80,"probeanruf_pflicht":True}).status_code==200)
d=c.get("/api/vertrieb/pruefung").json()
chk("Fragen ohne Lösung",d["aktiv"] and len(d["fragen"])==10 and all(set(f)=={"id","frage","antworten"} for f in d["fragen"]),d)
# Startsperre aus -> Prüfung wirkt nicht
chk("Ohne Startsperre keine Sperre",c.get("/api/vertrieb/leads").status_code==200)
sr=a.get("/api/admin/einstellungen/spielregeln").json(); sr["pflicht_start"]=True; pp=a.put("/api/admin/einstellungen/spielregeln",json=sr); chk("Startsperre einschalten",pp.status_code==200 and a.get("/api/admin/einstellungen/spielregeln").json()["pflicht_start"] is True,(pp.text,))
c.post("/api/vertrieb/einarbeitung/spielregeln-gelesen")
r=c.get("/api/vertrieb/leads"); chk("Startsperre + Prüfung offen: 403",r.status_code==403 and "Wissenstest" in r.text,(r.status_code,r.text[:200],c.get("/api/vertrieb/einarbeitung").json()))
e=c.get("/api/vertrieb/einarbeitung").json(); chk("Checkliste zeigt Prüfungsschritte",any(x["code"]=="wissenstest" for x in e["punkte"]) and any(x["code"]=="probeanruf" for x in e["punkte"]),e)
r=c.post("/api/vertrieb/pruefung",json={"antworten":[0]*10}).json(); chk("Schlechte Antworten: nicht bestanden",r["bestanden"] is False and len(r["falsch"])>=5 and "richtig" in r,r)
r=c.post("/api/vertrieb/pruefung",json={"antworten":[1,2,0,0,2,1,0,1,0,1]}).json(); chk("Richtige Antworten: bestanden",r["bestanden"] is True and r["prozent"]==100,r)
r=c.get("/api/vertrieb/leads"); chk("Noch Probeanruf offen: 403",r.status_code==403 and "Probeanruf" in r.text,r.text)
chk("Abnehmen",a.post(f"/api/admin/pruefung/{pid}/probeanruf").status_code==200)
r=c.get("/api/vertrieb/leads"); chk("Nach Abnahme frei",r.status_code==200,r.text)
u=[p for p in a.get("/api/admin/pruefung").json()["partner"] if p["id"]==pid][0]; chk("Admin sieht Stand",u["wissenstest_versuche"]==2 and u["probeanruf_abgenommen_am"],u)
chk("Zurücksetzen",a.post(f"/api/admin/pruefung/{pid}/zuruecksetzen").status_code==200 and c.get("/api/vertrieb/leads").status_code==403)
sr["pflicht_start"]=False; a.put("/api/admin/einstellungen/spielregeln",json=sr); a.put("/api/admin/pruefung",json={"aktiv":False,"bestehen_prozent":80,"probeanruf_pflicht":False})
# --- Auswertung nach Ansprache
v=a.get("/api/admin/vertrieb/auswertung").json()
chk("Auswertung nach Ansprache-Grundlage und Erstkontakt",isinstance(v.get("je_grundlage"),list) and isinstance(v.get("je_erstkontakt"),list),list(v))
