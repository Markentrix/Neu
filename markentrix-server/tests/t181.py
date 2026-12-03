"""Closer-Zubehör: Termine im Kalender und in „Heute“ des Closers, Zugriffsanzeige, KI-Leitfäden (1. Gespräch, Abschluss), Verdienst je Kunde für Setter und Closer."""
import httpx, time, subprocess, re
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+1810)
a=httpx.Client(base_url=B,headers=H,timeout=90); a.post("/api/login",json={"email":"chef@test.de","password":PW})
def partner(name,rolle):
    pid=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} {sfx}","email":f"{name.lower()}{sfx}@v.de","status":"aktiv"}).json()["id"]
    l=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":f"{name.lower()}{sfx}@v.de","per_mail":False}).json()["einladungslink"].replace(B,"")
    httpx.post(B+"/api/einladung",headers=H,json={"token":l.split("token=")[1],"password":name+"Passwort123456"})
    c=httpx.Client(base_url=B,headers=H,timeout=90); c.post("/api/login",json={"email":f"{name.lower()}{sfx}@v.de","password":name+"Passwort123456"})
    a.patch(f"/api/admin/vertrieb/partner/{pid}",json={"unterrolle":rolle}); return pid,c
S,cs=partner("Setter","setter"); C,cc=partner("Closer","closer"); X,cx=partner("Fremd","beides")
lid=a.post("/api/admin/leads",json={"firma":f"Closerfall {sfx} GmbH","telefon":f"0511 81{sfx[-5:]}","ort":"Celle","plz":"29221","email":f"cf{sfx}@lead.de","ansprechpartner":"Herr Closerfall"}).json()["id"]
a.patch(f"/api/admin/leads/{lid}",json={"vertriebspartner_id":S}); a.put(f"/api/admin/leads/{lid}/closer",json={"closer_id":C})
cs.put(f"/api/vertrieb/leads/{lid}/gespraechsbogen",json={"u_gesehen":"Seite lädt langsam","u_zitate":"Abends geht keiner ran","u_einwaende":"Zu teuer","ziel":"Mehr Anfragen","ziel_nach":"Mehr Termine","entscheidung":"Mit Frau"})
# Zugriff
u=cc.get(f"/api/vertrieb/leads/{lid}/uebergabe").json()
chk("Übergabe nennt, wer Zugriff hat",u["zugriff"][0].startswith("Setter: Setter") and any(x.startswith("Closer: Closer") for x in u["zugriff"]) and "Markentrix-Administration" in u["zugriff"],u["zugriff"])
# Termin im Kalender des Closers
sql(f"insert into gespraechstermine (name,email,telefon,start,ende,status,token,lead_id) values ('Herr Closerfall','cf{sfx}@lead.de','0511 1',now()+interval '2 days',now()+interval '2 days 30 minutes','gebucht','tk{sfx}','{lid}')")
chk("„Heute“ des Closers zeigt den Termin",any(str(t["lead_id"])==lid for t in cc.get("/api/vertrieb/heute").json()["termine"]))
chk("„Heute“ des Setters zeigt ihn ebenfalls",any(str(t["lead_id"])==lid for t in cs.get("/api/vertrieb/heute").json()["termine"]))
chk("Fremder sieht den Termin nicht",not any(str(t["lead_id"])==lid for t in cx.get("/api/vertrieb/heute").json()["termine"]))
lk=cc.post("/api/vertrieb/kalender-link/neu").json()["link"]; url=lk["https"]
pfad=url[url.index("/api"):] if "/api" in url else url
ics=httpx.get(B+pfad,timeout=30) if pfad.startswith("/") else httpx.get(url,timeout=30)
chk("Kalender-Abo des Closers enthält den Termin",ics.status_code==200 and f"Closerfall {sfx}" in ics.text,(ics.status_code,lk))
# Leitfäden
chk("Ohne Leitfäden: leer",cc.get(f"/api/vertrieb/leads/{lid}/leitfaeden").json()=={"setter":None,"erst":None,"abschluss":None})
r=cc.post(f"/api/vertrieb/leads/{lid}/leitfaden/erst"); chk("Ohne KI-Schlüssel: verständlicher Fehler",r.status_code==400 and "Schlüssel" in r.text,r.text)
a.put("/api/admin/einstellungen/ki",json={"api_key":"sk-test","modell":"claude-sonnet-5-5","tageslimit":50,"preis_ein_eur":3,"preis_aus_eur":15})
r=cc.post(f"/api/vertrieb/leads/{lid}/leitfaden/erst"); j=r.json().get("inhalt",{})
chk("Leitfaden 1. Gespräch: Fragen, Kundenfragen, Brücke zum 2. Termin",r.status_code==200 and len(j["fragen"])==5 and len(j["kundenfragen"])==5 and j["bruecke"] and j["zweiter_termin"] and j["nicht_sagen"],r.text)
r=cs.post(f"/api/vertrieb/leads/{lid}/leitfaden/setter"); j=r.json().get("inhalt",{})
chk("Setter bekommt einen Anruf-Leitfaden: 6 Fragen, Antworten, Einwände, Überzeugung, Termin",r.status_code==200 and len(j["fragen"])==6 and len(j["kundenfragen"])==5 and len(j["einwaende"])==4 and j["ueberzeugung"] and j["termin"] and j["nicht_sagen"],r.text)
r=cc.post(f"/api/vertrieb/leads/{lid}/leitfaden/abschluss"); j=r.json().get("inhalt",{})
chk("Leitfaden Abschluss: Aufbau, Überzeugung, Psychologie, Vertragsschritte",r.status_code==200 and len(j["aufbau"])>=5 and len(j["ueberzeugung"])==4 and len(j["psychologie"])==4 and j["vertragsschritte"] and j["tabus"],r.text)
import json
mk=json.load(open("/var/tmp/pt/mock_last.json")); gesendet=mk["body"]["messages"][0]["content"]
chk("Die KI bekommt Zitate, Ziel und Einwände des Leads",all(x in gesendet for x in ("Abends geht keiner ran","Mehr Anfragen","Zu teuer")),gesendet[:300])
chk("Ohne E-Mail und Telefon an die KI",f"cf{sfx}@lead.de" not in gesendet and "0511 81" not in gesendet)
d=cc.get(f"/api/vertrieb/leads/{lid}/leitfaeden").json(); chk("Beide gespeichert",d["erst"] and d["abschluss"] and d["erst"]["erstellt_von"]==f"closer{sfx}@v.de")
chk("Unbekannte Art: 404",cc.post(f"/api/vertrieb/leads/{lid}/leitfaden/quatsch").status_code==404)
chk("Fremder: 404",cx.post(f"/api/vertrieb/leads/{lid}/leitfaden/erst").status_code==404 and cx.get(f"/api/vertrieb/leads/{lid}/leitfaeden").status_code==404)
chk("Setter darf auch lesen, Admin erzeugen",cs.get(f"/api/vertrieb/leads/{lid}/leitfaeden").status_code==200 and a.post(f"/api/admin/leads/{lid}/leitfaden/erst").status_code==200)
# Verdienst
sql("update provisionsregeln set status='freigegeben' where art='laufend'")
r=a.post(f"/api/admin/leads/{lid}/zu-kunde",json={"paket_code":"KI_ONE","beginn":"2026-08-01"}); kid=sql(f"select kunden_id from leads where id='{lid}'")
sql(f"update buchungen set status='aktiv' where kunden_id='{kid}'")
def meins(c): return [k for k in c.get("/api/vertrieb/start").json()["kunden"] if k["firma"].startswith("Closerfall")][0]
s=meins(cs); chk("Setter sieht Rolle und Schätzung, noch nichts verdient",s["rolle"]=="Setter" and s["verdient_cent"]==0 and s["erwartet_monat_cent"] and s["erwartet_monat_cent"]>0,s)
voll=s["erwartet_monat_cent"]
chk("Closer sieht denselben Kunden",meins(cc)["rolle"]=="Closer" and meins(cc)["erwartet_monat_cent"]==voll)
a.put("/api/admin/vertrieb/rollen-einstellung",json={"aufteilung_aktiv":True,"setter_anteil":25,"leiter_aktiv":False,"leiter_prozent":5})
s2=meins(cs); c2=meins(cc); chk("Mit Aufteilung: Setter 25 %, Closer 75 % der Schätzung",abs(s2["erwartet_monat_cent"]-voll*0.25)<=1 and abs(c2["erwartet_monat_cent"]-voll*0.75)<=1 and s2["erwartet_monat_cent"]+c2["erwartet_monat_cent"]==voll,(s2,c2))
a.post("/api/admin/vertrieb/provisionen/berechnen",json={"monat":"2026-10","vorschau":False})
s3=meins(cs); chk("Nach der Berechnung: „Bisher verdient“ stimmt mit den Provisionszeilen überein",s3["verdient_cent"]>0 and str(s3["verdient_cent"])==sql(f"select sum(betrag_cent) from provisionen where vertriebspartner_id='{S}' and kunden_id='{kid}'"),s3)
chk("Der Setter sieht nur seinen eigenen Anteil",s3["verdient_cent"]<meins(cc)["verdient_cent"])
a.put("/api/admin/vertrieb/rollen-einstellung",json={"aufteilung_aktiv":False,"setter_anteil":25,"leiter_aktiv":False,"leiter_prozent":5})
