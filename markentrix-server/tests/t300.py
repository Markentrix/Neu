"""B03/B04: Onboarding je Leistungsumfang (Website / Ads / kombiniert) und Vertragsänderung nach Kundenwerdung (Zusatzbuchung, Teilstorno)."""
import httpx, time, subprocess, json
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
ADMPW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":ADMPW})
sfx=str(int(time.time()))[-7:]
def kunde(n,paket):
    r=a.post("/api/admin/kunden",json={"firma":f"Umfang {n} {sfx}","ansprechpartner":"Tina Test","email":f"um{n}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":paket,"einladen":False})
    assert r.status_code==200,r.text; kid=r.json()["id"]
    assert a.post(f"/api/admin/kunden/{kid}/startpaket").status_code==200
    return kid
def punkte(kid): return {p["code"] for p in a.get(f"/api/admin/kunden/{kid}/onboarding").json()["punkte"]}
def aufgaben(kid): return {r.split("|")[0] for r in sql(f"select auto_schluessel from aufgaben where kunden_id='{kid}' and auto_schluessel like 'start:%'").splitlines()}
def module(kid): return set(sql(f"select modul_code from kunden_module where kunden_id='{kid}' and aktiv").splitlines())
WEB_ONLY={"domain","dns","website","google_profil"}; KI_ONLY={"wissen","agent"}
# --- B03: Website-Kunde
kw=kunde("web","STUFE_AUFTRITT"); pw=punkte(kw)
chk("Website-Kunde: Website-Schritte da, keine KI-Schritte",WEB_ONLY<=pw and not (KI_ONLY&pw),sorted(pw))
chk("Website-Kunde: Startaufgabe Domain vorhanden",f"start:{kw}:domain" in aufgaben(kw),aufgaben(kw))
# --- B03: Ads-Kunde
ka=kunde("ads","GOOGLE_ADS_AGENT"); pa=punkte(ka)
chk("Ads-Kunde: keine Website- oder KI-Schritte",not (WEB_ONLY&pa) and not (KI_ONLY&pa),sorted(pa))
chk("Ads-Kunde: Kernschritte (Vertrag, AVV, Briefing, Zugänge, Rechnung) da",{"vertrag","avv","briefing","konten","rechnung"}<=pa,sorted(pa))
chk("Ads-Kunde: keine Domain-Startaufgabe",f"start:{ka}:domain" not in aufgaben(ka),aufgaben(ka))
# --- B03: kombiniert (zweite Buchung nach Kundenanlage)
kc=kunde("kombi","GOOGLE_ADS_AGENT")
r=a.post(f"/api/admin/kunden/{kc}/buchungen",json={"produkt_code":"STUFE_AUFTRITT","beginn":"2027-02-01"}); chk("Zusatzbuchung Website angelegt",r.status_code==200,r.text)
pc=punkte(kc)
chk("Kombiniert: Website-Schritte kommen mit der Zusatzbuchung dazu",WEB_ONLY<=pc,sorted(pc))
a.post(f"/api/admin/kunden/{kc}/startpaket")
chk("Kombiniert: Domain-Startaufgabe nach erneutem Startpaket",f"start:{kc}:domain" in aufgaben(kc),aufgaben(kc))
# Wiederaufnahme: erledigte Punkte bleiben erledigt
a.patch(f"/api/admin/kunden/{kc}/onboarding/briefing",json={"erledigt":True})
a.post(f"/api/admin/kunden/{kc}/startpaket")
chk("Wiederaufnahme: erledigter Punkt bleibt erledigt",sql(f"select erledigt from onboarding_punkte where kunden_id='{kc}' and code='briefing'")=="t")
# --- B04: Teilstorno – Website-Buchung kündigen
bid=sql(f"select id from buchungen where kunden_id='{kc}' and produkt_code='STUFE_AUFTRITT'")
r=a.patch(f"/api/admin/buchungen/{bid}",json={"status":"gekuendigt","ende":"2027-03-31"}); chk("Teilstorno: Buchung gekündigt",r.status_code==200,r.text)
chk("Teilstorno: Module bleiben bis Vertragsende aktiv (keine stille Abschaltung)",{"website","werbung_berichte"}<=module(kc),sorted(module(kc)))
chk("Teilstorno: Ads-Buchung unberührt",sql(f"select status from buchungen where kunden_id='{kc}' and produkt_code='GOOGLE_ADS_AGENT'")!="gekuendigt")
t=sql(f"select titel from aufgaben where kunden_id='{kc}' and auto_schluessel='teilstorno:{bid}'")
chk("Teilstorno: Admin-Aufgabe nennt die frei werdenden Module",t.startswith("Teilstorno STUFE_AUFTRITT") and "website" in t and "werbung_berichte" not in t,t)
a.patch(f"/api/admin/buchungen/{bid}",json={"status":"gekuendigt"})
chk("Teilstorno: Aufgabe nicht doppelt",sql(f"select count(*) from aufgaben where auto_schluessel='teilstorno:{bid}'")=="1")
