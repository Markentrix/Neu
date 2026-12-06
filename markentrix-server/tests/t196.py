"""Wissen für die KI: speichern, lesen, Grenzen, Rechte; der Inhalt landet im Prompt von Lead-Leitfaden und Closer-Leitfäden."""
import httpx, time, json, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
sfx=str(int(time.time())+196)
a.put("/api/admin/einstellungen/ki",json={"api_key":"sk-test","modell":"claude-sonnet-5-5","tageslimit":50,"preis_ein_eur":3,"preis_aus_eur":15})
def letzte(): return json.load(open("/var/tmp/pt/mock_last.json"))["body"]

# --- ohne Wissen: kein Block
a.put("/api/admin/einstellungen/wissen",json={})
w=a.get("/api/admin/einstellungen/wissen").json()
chk("Leer: alle Felder da, keine Einwände",set(w)>={"ueber","leistungen","referenzen","ton","tabus","termin","einwaende"} and w["einwaende"]==[] and w["ueber"]=="",w)
lid=a.post("/api/admin/leads",json={"firma":f"Wissen Lead {sfx}","telefon":f"0511 96{sfx[-6:]}","ort":"Celle","plz":"29221","email":f"wl{sfx}@l.de","ansprechpartner":"Herr W"}).json()["id"]
r=a.post(f"/api/admin/leads/{lid}/skript"); chk("Leitfaden ohne Wissen klappt",r.status_code==200,r.text)
chk("Ohne Wissen steht kein Firmenwissen im Prompt","<firmenwissen>" not in str(letzte().get("system")),str(letzte().get("system"))[-300:])

# --- mit Wissen
inh={"ueber":f"Markentrix aus Celle, Marker-UEBER-{sfx}","leistungen":"Website\nAnfragen-Automatik","referenzen":"ElbDetail","ton":"ehrlich und kurz","termin":"15 Minuten am Dienstag","tabus":"keine Preise",
     "einwaende":[{"einwand":"Zu teuer","antwort":f"Marker-ANTWORT-{sfx}: erst Bedarf klären."},{"einwand":"","antwort":""}]}
r=a.put("/api/admin/einstellungen/wissen",json=inh); chk("Speichern klappt",r.status_code==200,r.text)
w=a.get("/api/admin/einstellungen/wissen").json()
chk("Gespeichert, leere Einwand-Zeile entfällt",w["ueber"]==inh["ueber"] and len(w["einwaende"])==1 and w["einwaende"][0]["einwand"]=="Zu teuer",w)
r=a.post(f"/api/admin/leads/{lid}/skript"); chk("Lead-Leitfaden mit Wissen klappt",r.status_code==200,r.text)
sysp=str(letzte().get("system"))
chk("Lead-Leitfaden: Firmenwissen und Einwand-Antwort stehen im Prompt",f"Marker-UEBER-{sfx}" in sysp and f"Marker-ANTWORT-{sfx}" in sysp and "<firmenwissen>" in sysp and "keine Preise" in sysp,sysp[-400:])
# Closer-Leitfaden
vp=a.post("/api/admin/vertrieb/partner",json={"name":f"Wissen Vertr {sfx}","email":f"wv{sfx}@v.de","status":"aktiv","einladen":False}).json()["id"]
a.patch(f"/api/admin/leads/{lid}",json={"vertriebspartner_id":vp,"closer_id":vp})
r=a.post(f"/api/admin/leads/{lid}/leitfaden/erst"); chk("Closer-Leitfaden klappt",r.status_code==200,r.text)
sysp=str(letzte().get("system"))
chk("Closer-Leitfaden: Firmenwissen steht im Prompt",f"Marker-ANTWORT-{sfx}" in sysp and "Erstgespräch-Coach" in sysp,sysp[-300:])

# --- Grenzen und Rechte
chk("Zu viele Einwände: 422",a.put("/api/admin/einstellungen/wissen",json={"einwaende":[{"einwand":"x","antwort":"y"}]*21}).status_code==422)
chk("Zu langer Text: 422",a.put("/api/admin/einstellungen/wissen",json={"ueber":"x"*2600}).status_code==422)
chk("Ohne Anmeldung: 401",httpx.Client(base_url=B,headers=H).get("/api/admin/einstellungen/wissen").status_code==401)
v=httpx.Client(base_url=B,headers=H)
chk("Kein Zugriff für Nicht-Admins (Vertrieb ohne Login: 401/403)",v.put("/api/admin/einstellungen/wissen",json={}).status_code in (401,403))
n=subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"select count(*) from audit_log where aktion='einstellungen_wissen' and zeit>now()-interval '10 minutes'\""],capture_output=True,text=True).stdout.strip()
chk("Änderungen stehen im Protokoll",int(n or 0)>=2,n)
a.put("/api/admin/einstellungen/wissen",json={})
