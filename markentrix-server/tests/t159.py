"""Provisionsabrechnung: Vertriebler sieht die PDF erst nach Freigabe durch den Admin."""
import httpx, time, re, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time()))
pid=a.post("/api/admin/vertrieb/partner",json={"name":"Frieda Freigabe","email":f"ff{sfx}@v.de"}).json()["id"]
lk=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":f"ff{sfx}@v.de","per_mail":False}).json()["einladungslink"].replace(B,"")
httpx.post(B+"/api/einladung",headers=H,json={"token":re.search(r"token=([A-Za-z0-9_-]+)",lk).group(1),"password":"FriedaPasswort123456"})
v=httpx.Client(base_url=B,headers=H); v.post("/api/login",json={"email":f"ff{sfx}@v.de","password":"FriedaPasswort123456"})
kid=a.post("/api/admin/kunden",json={"firma":f"Freigabekunde {sfx}","paket_code":"KI_ONE"}).json()["id"]
kn=sql(f"select kundennummer from kunden where id='{kid}'")
sql(f"insert into provisionen (vertriebspartner_id,kunden_id,monat,vertragsmonat,basis_cent,prozent,betrag_cent,art,status) values ('{pid}','{kid}','2026-10-01',1,10000,10,1000,'laufend','berechnet')")
chk("Keine Freigabe: Vertriebler bekommt 403",v.get("/api/vertrieb/abrechnung/2026-10").status_code==403)
chk("Vertriebler-Liste leer",v.get("/api/vertrieb/abrechnungen").json()==[])
l=a.get(f"/api/admin/vertrieb/{pid}/abrechnungen").json(); chk("Admin sieht Monat ungeprüft",len(l)==1 and l[0]["summe"]==1000 and not l[0]["freigegeben_am"],l)
chk("Admin darf die PDF immer öffnen",a.get(f"/api/admin/vertrieb/{pid}/abrechnung/2026-10").content[:4]==b"%PDF")
chk("Freigabe ohne Provisionen: 400",a.post(f"/api/admin/vertrieb/{pid}/abrechnung/2026-05/freigabe").status_code==400)
chk("Freigabe falscher Monat: 400",a.post(f"/api/admin/vertrieb/{pid}/abrechnung/2026-13/freigabe").status_code==400)
chk("Freigabe unbekannter Vertriebler: 404",a.post("/api/admin/vertrieb/00000000-0000-0000-0000-000000000000/abrechnung/2026-10/freigabe").status_code==404)
chk("Vertriebler darf nicht selbst freigeben",v.post(f"/api/admin/vertrieb/{pid}/abrechnung/2026-10/freigabe").status_code in (401,403))
r=a.post(f"/api/admin/vertrieb/{pid}/abrechnung/2026-10/freigabe"); chk("Freigabe",r.status_code==200 and r.json()["summe_cent"]==1000,r.text)
r=v.get("/api/vertrieb/abrechnung/2026-10"); chk("Nach Freigabe: PDF für Vertriebler",r.status_code==200 and r.content[:4]==b"%PDF",r.status_code)
l=v.get("/api/vertrieb/abrechnungen").json(); chk("Vertriebler-Liste zeigt Monat",len(l)==1 and l[0]["summe_cent"]==1000,l)
sql(f"insert into provisionen (vertriebspartner_id,kunden_id,monat,vertragsmonat,basis_cent,prozent,betrag_cent,art,status) values ('{pid}','{kid}','2026-10-01',0,5000,10,500,'verlaengerung','berechnet')")
l=a.get(f"/api/admin/vertrieb/{pid}/abrechnungen").json(); chk("Nachträgliche Änderung wird markiert",l[0]["geaendert"] and l[0]["summe"]==1500,l)
chk("Erneute Freigabe aktualisiert Summe",a.post(f"/api/admin/vertrieb/{pid}/abrechnung/2026-10/freigabe").json()["summe_cent"]==1500 and not a.get(f"/api/admin/vertrieb/{pid}/abrechnungen").json()[0]["geaendert"])
chk("Zurückziehen",a.delete(f"/api/admin/vertrieb/{pid}/abrechnung/2026-10/freigabe").status_code==200 and v.get("/api/vertrieb/abrechnung/2026-10").status_code==403)
chk("Zurückziehen ohne Freigabe: 404",a.delete(f"/api/admin/vertrieb/{pid}/abrechnung/2026-10/freigabe").status_code==404)
chk("Protokoll enthält Freigabe",int(sql("select count(*) from audit_log where aktion in ('abrechnung_freigegeben','abrechnung_zurueckgezogen')"))>=3)
# Audit F11: freigegebener Stand bleibt unveränderlich, auch bei gleicher Summe mit anderer Zusammensetzung
def _txt(b):
    open("/var/tmp/pt/f11.pdf","wb").write(b); return subprocess.run(["pdftotext","-layout","/var/tmp/pt/f11.pdf","-"],capture_output=True,text=True).stdout
chk("F11: Neu freigeben (Version 2)",a.post(f"/api/admin/vertrieb/{pid}/abrechnung/2026-10/freigabe").status_code==200)
vor=_txt(v.get("/api/vertrieb/abrechnung/2026-10").content)
sql(f"update provisionen set betrag_cent=900 where vertriebspartner_id='{pid}' and art='laufend' and monat='2026-10-01'")
sql(f"update provisionen set betrag_cent=600 where vertriebspartner_id='{pid}' and art='verlaengerung' and monat='2026-10-01'")
l=a.get(f"/api/admin/vertrieb/{pid}/abrechnungen").json()
chk("F11: gleiche Summe, andere Zusammensetzung wird als geändert erkannt",l[0]["summe"]==1500 and l[0]["geaendert"],l)
nach=_txt(v.get("/api/vertrieb/abrechnung/2026-10").content)
chk("F11: Vertriebler-PDF bleibt der freigegebene Stand",vor==nach and "10,00" in nach and "9,00" not in nach,nach[:400])
chk("F11: Admin-PDF zeigt den aktuellen Stand",("9,00" in _txt(a.get(f"/api/admin/vertrieb/{pid}/abrechnung/2026-10").content)))
chk("F11: Erneut freigeben erhöht die Version",a.post(f"/api/admin/vertrieb/{pid}/abrechnung/2026-10/freigabe").status_code==200 and sql(f"select version from abrechnung_freigaben where vertriebspartner_id='{pid}'")=="2" and "9,00" in _txt(v.get("/api/vertrieb/abrechnung/2026-10").content))
