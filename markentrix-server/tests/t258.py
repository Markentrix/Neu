"""Rechte-Matrix: Wer darf welche Funktion der Closer-Abläufe? Ohne Anmeldung nichts, Setter/Closer nicht in den Admin-Bereich, kein Zugriff auf fremde Leads, nie ein 500."""
import httpx, time, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+9900)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
def partner(name,rolle):
    adr=f"{name}{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} Test","email":adr,"status":"aktiv"}).json()["id"]
    sql(f"update vertriebspartner set unterrolle='{rolle}', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
    t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"}); c=httpx.Client(base_url=B,headers=H,timeout=90)
    assert c.post("/api/login",json={"email":adr,"password":"CloserPasswort2026x"}).status_code==200
    return pid,c
S,cS=partner("rsetter","setter"); C1,c1=partner("rcloserA","closer"); C2,c2=partner("rcloserB","closer")
anon=httpx.Client(base_url=B,headers=H,timeout=30)
lid=a.post("/api/admin/leads",json={"firma":f"Rechte Lead {sfx}","telefon":f"0517{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
assert a.put(f"/api/admin/leads/{lid}/closer",json={"closer_id":C1}).status_code==200
NIL="00000000-0000-0000-0000-000000000000"
def code(c,m,u,**k): 
    r=c.request(m,u,**k); return r.status_code
NEIN=(401,403)
# Nur Administration
ADMIN=[("GET",f"/api/admin/vertrieb/leads/{lid}/closer-wechsel",{}),("POST",f"/api/admin/vertrieb/leads/{lid}/closer-zurueck",{}),("GET","/api/admin/vertrieb/closer-auswertung",{}),
       ("GET","/api/admin/einstellungen/closer-verteilung",{}),("PUT","/api/admin/einstellungen/closer-verteilung",{"json":{"aktiv":True,"stunden":6,"stunden_dringend":2}}),
       ("POST","/api/admin/vertrieb/sperrliste",{"json":{"email":f"nie{sfx}@x.de","grund":"manuell"}})]
for m,u,k in ADMIN:
    for n,c in (("ohne Anmeldung",anon),("Setter",cS),("Closer",c1)):
        chk(f"Admin-Funktion {m} {u.split('/api/')[1][:50]} ist {n} verboten",code(c,m,u,**k) in NEIN,code(c,m,u,**k))
chk("Admin darf Einstellungen lesen",a.get("/api/admin/einstellungen/closer-verteilung").status_code==200)
chk("Sperrliste blieb unverändert (kein Eintrag durch Nicht-Admins)",sql(f"select count(*) from sperrliste where wert like '%nie{sfx}%'")=="0")
# Nur Vertrieb (Anmeldung nötig)
VERTRIEB=[("GET","/api/vertrieb/abwesenheit",{}),("PUT","/api/vertrieb/abwesenheit",{"json":{"abwesend_von":None,"abwesend_bis":None}}),("GET","/api/vertrieb/sperrzeiten",{}),("PUT","/api/vertrieb/sperrzeiten",{"json":{"sperrzeiten":[]}}),
          ("POST",f"/api/vertrieb/leads/{lid}/abschluss-melden",{"json":{"hinweis":"x"}}),("POST",f"/api/vertrieb/leads/{lid}/closer-abgeben",{"json":{"grund":"zeit"}}),("POST",f"/api/vertrieb/leads/{lid}/neu-terminieren",{})]
for m,u,k in VERTRIEB:
    chk(f"Ohne Anmeldung verboten: {m} {u.split('/api/')[1][:45]}",code(anon,m,u,**k) in NEIN,code(anon,m,u,**k))
# Fremde Leads: Closer B darf nicht an den Lead von Closer A
for m,u,k in (("POST",f"/api/vertrieb/leads/{lid}/closer-abgeben",{"json":{"grund":"zeit"}}),("POST",f"/api/vertrieb/leads/{lid}/abschluss-melden",{"json":{"hinweis":"x"}}),("POST",f"/api/vertrieb/leads/{lid}/neu-terminieren",{})):
    r=c2.request(m,u,**k); chk(f"Fremder Closer: {m} {u.split('/leads/')[1][37:]} abgelehnt",r.status_code in (403,404),r.status_code)
chk("Lead gehört weiter Closer A",sql(f"select closer_id from leads where id='{lid}'")==C1)
chk("Setter kann Lead nicht abgeben (nicht sein Closer-Lead)",cS.post(f"/api/vertrieb/leads/{lid}/closer-abgeben",json={"grund":"zeit"}).status_code in (403,404))
chk("Unbekannte Lead-ID: 404 statt 500",c1.post(f"/api/vertrieb/leads/{NIL}/closer-abgeben",json={"grund":"zeit"}).status_code==404)
chk("Kaputte Lead-ID: kein 500",c1.post("/api/vertrieb/leads/kaputt/closer-abgeben",json={"grund":"zeit"}).status_code in (400,404,422))
chk("Unbekannter Grund: 400",c1.post(f"/api/vertrieb/leads/{lid}/closer-abgeben",json={"grund":"xxx"}).status_code==400)
chk("Eigene Abwesenheit und Sperrzeiten lesbar",c1.get("/api/vertrieb/abwesenheit").status_code==200 and c1.get("/api/vertrieb/sperrzeiten").status_code==200)
# Öffentliche Verschiebe-Seite: nur mit gültigem Termin-Link, nie ein Serverfehler
for u in ("/api/public/buchung/verschieben?t=kurz","/api/public/buchung/verschieben?t="+"x"*50,"/api/public/buchung/verschieben?t="+"x"*200):
    chk(f"Verschieben GET {u[-12:]}: kein 500, kein Termin preisgegeben",anon.get(u).status_code<500 and "Herr Test" not in anon.get(u).text)
r=anon.post("/api/public/buchung/verschieben",data={"t":"x"*50,"start":"2030-01-01T10:00:00+01:00"}); chk("Verschieben POST mit falschem Link: Hinweisseite, nichts geändert",r.status_code==200 and "nicht mehr aktiv" in r.text,r.text[:200])
r=anon.post("/api/public/buchung/verschieben",data={"t":"x"*50,"start":"kaputt"}); chk("Verschieben POST mit kaputter Zeit: kein 500",r.status_code<500,r.status_code)
r=anon.post("/api/public/buchung/verschieben",data={"t":"kurz","start":"2030-01-01T10:00:00+01:00"}); chk("Verschieben POST mit zu kurzem Link: ungültig",r.status_code==200 and "ungültig" in r.text,r.text[:200])
chk("Öffentliche Slots ohne Anmeldung erreichbar",anon.get("/api/public/buchung/slots").status_code==200)
# Kein Serverfehler in der ganzen Matrix für Admin
for m,u,k in ADMIN[:3]: chk(f"Admin {m} {u.split('/api/')[1][:40]} ohne 500",a.request(m,u,**k).status_code<500)
