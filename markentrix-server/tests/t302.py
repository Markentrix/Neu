"""N02: Rückbuchung einer Provision – Gesamtgrenze über Monate, Wiederholung und Parallelaufruf (echtes PostgreSQL)."""
import httpx, time, subprocess, threading
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
ADMPW=open("/var/tmp/pt/adminpw").read().strip()
def client():
    c=httpx.Client(base_url=B,headers=H); c.post("/api/login",json={"email":"chef@test.de","password":ADMPW}); return c
a=client(); sfx=str(int(time.time()))[-6:]
for rid in (1,4): a.post(f"/api/admin/provisionsregeln/{rid}/freigeben")
pid=a.post("/api/admin/vertrieb/partner",json={"name":"Paula Rueck","firma":"PR","email":f"pr{sfx}@x.de","status":"aktiv"}).json()["id"]
kid=a.post("/api/admin/kunden",json={"firma":f"Rueck Kunde {sfx}","paket_code":"KI_ONE"}).json()["id"]
a.put(f"/api/admin/kunden/{kid}/partner",json={"partner_id":pid})
bb=a.post(f"/api/admin/kunden/{kid}/buchungen",json={"produkt_code":"KI_ONE","beginn":"2026-08-01"}).json(); a.patch(f"/api/admin/buchungen/{bb['id']}",json={"status":"aktiv"})
a.post("/api/admin/vertrieb/provisionen/berechnen",json={"monat":"2026-09","vorschau":False})
prid=a.get(f"/api/admin/vertrieb/partner/{pid}").json()["provisionen"][0]["id"]
sql(f"update provisionen set status='ausgezahlt', betrag_cent=20000 where id='{prid}'")
R=lambda m,c=a: c.post(f"/api/admin/vertrieb/provisionen/{prid}/rueckbuchung",json={"monat":m}).status_code
chk("Januar: Rückbuchung klappt",R("2027-01")==200)
chk("Wiederholung im selben Monat: 409",R("2027-01")==409)
chk("Februar: zweite Rückbuchung abgelehnt (409)",R("2027-02")==409)
chk("Summe der Rückbuchungen = 200 €, nicht 400 €",sql(f"select sum(betrag_cent) from provisionen where ursprung_id='{prid}'")=="-20000")
# Datenbank-Schutz direkt (ohne Anwendungsprüfung)
out=subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"insert into provisionen (vertriebspartner_id,kunden_id,buchung_id,regel_id,monat,vertragsmonat,basis_cent,prozent,betrag_cent,art,ursprung_id) select vertriebspartner_id,kunden_id,buchung_id,regel_id,'2027-05-01',vertragsmonat,basis_cent,prozent,-100,'rueckbuchung',id from provisionen where id='{prid}'\""],capture_output=True,text=True)
chk("Datenbank-Trigger weist Mehrfachabzug ab","übersteigt" in out.stderr,out.stderr)
# Parallel: neue Provision, zwei Monate gleichzeitig
a.post("/api/admin/vertrieb/provisionen/berechnen",json={"monat":"2026-10","vorschau":False})
pr2=[x["id"] for x in a.get(f"/api/admin/vertrieb/partner/{pid}").json()["provisionen"] if x["id"]!=prid and x["art"]=="laufend"]
chk("Zweite Provision zum Parallelversuch vorhanden",len(pr2)>=1,pr2)
p2=pr2[0]; sql(f"update provisionen set status='ausgezahlt', betrag_cent=30000 where id='{p2}'")
res=[]
def lauf(m): c=client(); res.append(c.post(f"/api/admin/vertrieb/provisionen/{p2}/rueckbuchung",json={"monat":m}).status_code)
ts=[threading.Thread(target=lauf,args=(m,)) for m in ("2027-03","2027-04","2027-03","2027-04")]
[t.start() for t in ts]; [t.join() for t in ts]
chk("Parallel: genau eine Rückbuchung gelingt",sorted(res)==[200,409,409,409],res)
chk("Parallel: Summe -300 €",sql(f"select sum(betrag_cent) from provisionen where ursprung_id='{p2}'")=="-30000")
chk("Prüfansicht meldet saubere Daten leer",sql("select count(*) from v_provision_mehrfachrueckbuchung")=="0")
