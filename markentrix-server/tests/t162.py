"""Umsatzsteuer-Voranmeldung als Auswertung."""
import httpx, time, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time()))
kid=a.post("/api/admin/kunden",json={"firma":f"UStKunde {sfx}","paket_code":"KI_ONE"}).json()["id"]
J=2031
def beleg(nr,datum,netto,satz,status="versendet",bezahlt="null",klein="false"):
    ust=round(netto*satz/100); sql(f"insert into belege (art,nummer,kunden_id,status,datum,netto_cent,ust_satz,ust_cent,brutto_cent,kleinunternehmer,bezahlt_am) values ('rechnung','UST{sfx}{nr}','{kid}','{status}','{datum}',{netto},{satz},{ust},{netto+ust},{klein},{bezahlt})")
beleg(1,"2031-01-15",100000,19); beleg(2,"2031-02-10",50000,7); beleg(3,"2031-03-31",20000,19,"bezahlt","'2031-04-05'"); beleg(4,"2031-04-01",99999,19); beleg(5,"2031-02-01",10000,0,klein="true")
sql(f"insert into belege (art,nummer,kunden_id,status,datum,netto_cent,ust_satz,ust_cent,brutto_cent) values ('rechnung','UST{sfx}E','{kid}','entwurf','2031-01-20',777,19,148,925)")
sql("insert into ausgaben (datum,lieferant,netto_cent,ust_satz,ust_cent,brutto_cent) values ('2031-02-05','Test AG',30000,19,5700,35700),('2031-05-05','Spaeter AG',10000,19,1900,11900)")
d=a.get("/api/admin/ustva",params={"jahr":J,"art":"quartal","nr":1}).json()
chk("Kz81: 2 Rechnungen, 120000 netto, 22800 Steuer",d["kz81"]["anzahl"]==2 and d["kz81"]["netto"]==120000 and d["kz81"]["ust"]==22800,d["kz81"])
chk("Kz86: 3500 Steuer",d["kz86"]["netto"]==50000 and d["kz86"]["ust"]==3500,d["kz86"])
chk("Entwurf und anderes Quartal zählen nicht",d["kz81"]["anzahl"]==2)
chk("Kleinunternehmer steuerfrei mit Hinweis",d["steuerfrei"] and d["steuerfrei"][0]["netto"]==10000 and any("Kleinunternehmer" in x for x in d["hinweise"]),d["hinweise"])
chk("Vorsteuer nur aus dem Zeitraum",d["vorsteuer_cent"]==5700,d["vorsteuer"])
chk("Zahllast = Umsatzsteuer minus Vorsteuer",d["umsatzsteuer_cent"]==26300 and d["zahllast_cent"]==20600,(d["umsatzsteuer_cent"],d["zahllast_cent"]))
chk("Vorbehalt vorhanden",ustva_ok:="keine Steuerberatung" in d["vorbehalt"])
m=a.get("/api/admin/ustva",params={"jahr":J,"art":"monat","nr":2}).json(); chk("Monat Februar",m["kz86"]["ust"]==3500 and m["kz81"] is None,m)
dez=a.get("/api/admin/ustva",params={"jahr":J,"art":"monat","nr":12}); chk("Dezember (Jahreswechsel) rechnet",dez.status_code==200 and dez.json()["bis"]=="2032-01-01",dez.text)
q4=a.get("/api/admin/ustva",params={"jahr":J,"art":"quartal","nr":4}).json(); chk("Quartal 4 endet am 1.1. des Folgejahres",q4["bis"]=="2032-01-01")
i=a.get("/api/admin/ustva",params={"jahr":J,"art":"quartal","nr":2,"ist":"true"}).json(); chk("Ist-Versteuerung: bezahlt im April zählt in Q2",i["kz81"] and i["kz81"]["netto"]==20000 and i["ist"],i)
i1=a.get("/api/admin/ustva",params={"jahr":J,"art":"quartal","nr":1,"ist":"true"}).json(); chk("Ist-Versteuerung Q1: nichts bezahlt",i1["kz81"] is None)
chk("Quartal 5: 422",a.get("/api/admin/ustva",params={"jahr":J,"art":"quartal","nr":5}).status_code==422)
chk("Monat 13: 422",a.get("/api/admin/ustva",params={"jahr":J,"art":"monat","nr":13}).status_code==422)
chk("Falsche Art: 422",a.get("/api/admin/ustva",params={"jahr":J,"art":"woche","nr":1}).status_code==422)
chk("Jahr unsinnig: 422",a.get("/api/admin/ustva",params={"jahr":1,"art":"monat","nr":1}).status_code==422)
chk("Ohne Anmeldung gesperrt",httpx.get(B+"/api/admin/ustva?jahr=2031").status_code in (401,403))
sql(f"delete from belege where nummer like 'UST{sfx}%'"); sql("delete from ausgaben where lieferant in ('Test AG','Spaeter AG')")
