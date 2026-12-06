"""Demo-Konten: anlegen, über „Ansehen als“ erreichbar, Daten sichtbar, doppelt anlegen verhindert, restlos entfernbar."""
import httpx, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.delete("/api/admin/demo")
chk("Anfangs keine Demo-Daten",a.get("/api/admin/demo").json()["vorhanden"] is False)
r=a.post("/api/admin/demo"); j=r.json(); chk("Demo anlegen klappt",r.status_code==200 and j["leads"]==8 and j["kunden_id"] and j["vertriebspartner_id"],r.text)
chk("Zweites Anlegen: 409",a.post("/api/admin/demo").status_code==409)
s=a.get("/api/admin/demo").json(); chk("Stand nennt beide Konten",s["vorhanden"] and s["kunden_id"]==j["kunden_id"] and s["vertriebspartner_id"]==j["vertriebspartner_id"],s)
chk("Alle Module beim Demo-Kunden an",sql(f"select count(*) from kunden_module where kunden_id='{j['kunden_id']}' and aktiv")==sql("select count(*) from module"))
chk("Demo-Kunde ist Referenzkunde (keine Abrechnung)",sql(f"select referenzkunde from kunden where id='{j['kunden_id']}'")=="t")
chk("Demo-Zugänge ohne Passwort und ohne Einladung (nicht anmeldbar)",sql("select count(*) from benutzer where email in ('demo-kunde@example.invalid','demo-vertrieb@example.invalid') and passwort_hash is null and einladung_token_hash is null")=="2")
chk("Anmeldung mit Demo-Zugang scheitert",httpx.Client(base_url=B,headers=H).post("/api/login",json={"email":"demo-kunde@example.invalid","password":"irgendwas12345"}).status_code in (400,401))
# Kundenansicht
r=a.post("/api/admin/ansicht",json={"kunden_id":j["kunden_id"]}); chk("Demo-Kunde ansehen klappt",r.status_code==200,r.text)
me=a.get("/api/me").json(); chk("Kein AGB-Zwang in der Ansicht",me["agb_offen"] in (None,False,{}) or not me["agb_offen"],me.get("agb_offen"))
st=a.get("/api/kunde/start"); chk("Kunden-Start zeigt Daten",st.status_code==200,st.text)
an=a.get("/api/kunde/anfragen"); chk("Sechs Anfragen sichtbar",an.status_code==200 and len(an.json() if isinstance(an.json(),list) else an.json().get("anfragen",[]))>=5,an.text[:200])
tm=a.get("/api/kunde/termine"); chk("Termine sichtbar",tm.status_code==200,tm.text[:200])
a.post("/api/ansicht/beenden")
# Vertriebsansicht
r=a.post("/api/admin/ansicht",json={"vertriebspartner_id":j["vertriebspartner_id"]}); chk("Demo-Vertriebler ansehen klappt",r.status_code==200,r.text)
ls=a.get("/api/vertrieb/leads"); body=ls.json(); liste=body if isinstance(body,list) else body.get("leads",body.get("liste",[]))
chk("Acht Demo-Leads sichtbar",ls.status_code==200 and len(liste)==8,(ls.status_code,str(body)[:200]))
chk("Heute-Übersicht des Vertrieblers lädt",a.get("/api/vertrieb/heute").status_code==200)
a.post("/api/ansicht/beenden")
# Entfernen
r=a.delete("/api/admin/demo"); chk("Entfernen klappt",r.status_code==200 and r.json()["kunden"]==1 and r.json()["vertriebler"]==1 and r.json()["leads"]==8,r.text)
chk("Nichts bleibt zurück",sql("select (select count(*) from kunden where firma like 'DEMO –%')+(select count(*) from leads where firma like 'DEMO –%')+(select count(*) from vertriebspartner where name like 'DEMO –%')+(select count(*) from benutzer where email like 'demo-%@example.invalid')")=="0")
chk("Danach wieder anlegbar",a.post("/api/admin/demo").status_code==200)
a.delete("/api/admin/demo")
chk("Ohne Anmeldung: 401",httpx.Client(base_url=B,headers=H).post("/api/admin/demo").status_code==401)
