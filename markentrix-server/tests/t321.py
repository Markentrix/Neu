"""B12: Geldart je Rechnungsposition bleibt beim Erfassen, Speichern, Bearbeiten, Umwandeln (Angebot->Rechnung), Stornieren und in wiederkehrenden Rechnungen erhalten; Auswertung stimmt ab; Altbestand bleibt 'nicht zuordenbar'."""
import httpx, subprocess, time
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","steuernummer":"12/345/67890","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","kleinunternehmer":False,"mwst_satz":19})
sfx=str(int(time.time())+321)
kid=a.post("/api/admin/kunden",json={"firma":f"B321 {sfx}","email":f"b321{sfx}@kunde-extern.de","ansprechpartner":"Tina Test","strasse":"Weg 1","plz":"29221","ort":"Celle"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
POS=[{"text":"Konzept und Umsetzung","menge":1,"einheit":"","preis_cent":100000,"geldart":"honorar"},{"text":"Anzeigenbudget Januar","menge":1,"einheit":"","preis_cent":50000,"geldart":"werbebudget"},
     {"text":"Domain","menge":1,"einheit":"","preis_cent":2000,"geldart":"fremdkosten"},{"text":"Sonstiges ohne Angabe","menge":1,"einheit":"","preis_cent":3000}]
def ga(): return a.get("/api/admin/geldarten").json()
vor=ga()
r=a.post(P+"/belege",json={"art":"angebot","betreff":"B321","positionen":[{**POS[0],"geldart":"schrott"}]}); chk("Unbekannte Geldart abgewiesen (400)",r.status_code==400,r.text)
r=a.post(P+"/belege",json={"art":"angebot","betreff":"Angebot B321","positionen":POS}); chk("Angebot mit Geldarten erfasst",r.status_code==200,r.text); bid=r.json()["id"]
def pos(b): return a.get(f"/api/admin/belege/{b}").json()["beleg"]["positionen"]
chk("Gespeichert: Geldart je Position erhalten, Position ohne Angabe bleibt ohne",[p.get("geldart") for p in pos(bid)]==["honorar","werbebudget","fremdkosten",None],pos(bid))
b=a.get(f"/api/admin/belege/{bid}").json()["beleg"]
r=a.put(f"/api/admin/belege/{bid}",json={"art":"angebot","betreff":"Angebot B321 bearbeitet","positionen":pos(bid),"einleitung":b.get("einleitung") or "","schluss":b.get("schluss") or ""}); chk("Bearbeiten (Speichern mit vorhandenen Positionen)",r.status_code==200,r.text)
chk("Nach Bearbeiten unverändert",[p.get("geldart") for p in pos(bid)]==["honorar","werbebudget","fremdkosten",None])
ps=pos(bid); ps[3]["geldart"]="honorar"; ps[2].pop("geldart")
r=a.put(f"/api/admin/belege/{bid}",json={"art":"angebot","betreff":"Angebot B321 bearbeitet","positionen":ps}); chk("Geldart ändern/entfernen möglich",r.status_code==200 and [p.get("geldart") for p in pos(bid)]==["honorar","werbebudget",None,"honorar"],(r.text,pos(bid)))
ps=pos(bid); ps[3].pop("geldart"); ps[2]["geldart"]="fremdkosten"; a.put(f"/api/admin/belege/{bid}",json={"art":"angebot","betreff":"Angebot B321 bearbeitet","positionen":ps})
r=a.post(f"/api/admin/belege/{bid}/ausstellen"); chk("Angebot ausgestellt",r.status_code==200,r.text)
r=a.post(f"/api/admin/belege/{bid}/rechnung"); chk("Umwandlung Angebot -> Rechnung",r.status_code==200,r.text); rid=r.json()["id"]
chk("Umgewandelt: Geldarten erhalten, keine erfundene Geldart",[p.get("geldart") for p in pos(rid)]==["honorar","werbebudget","fremdkosten",None],pos(rid))
r=a.post(f"/api/admin/belege/{rid}/ausstellen"); chk("Rechnung ausgestellt",r.status_code==200,r.text)
g=ga(); d=lambda k: g["davon_nach_geldart"][k]-vor["davon_nach_geldart"][k]
chk("Auswertung: Honorar 1000 €, Werbebudget 500 €, Fremdkosten 20 €, nicht zuordenbar 30 €",(d("honorar"),d("werbebudget"),d("fremdkosten"),d("nicht_zuordenbar"))==(100000,50000,2000,3000),(d("honorar"),d("werbebudget"),d("fremdkosten"),d("nicht_zuordenbar")))
chk("Summen stimmen ab (Rechnungsbetrag = Summe der Geldarten + nicht zuordenbar, Abweichung unverändert)",g["rechnungsbetrag_netto"]["cent"]-vor["rechnungsbetrag_netto"]["cent"]==155000 and g["davon_nach_geldart"]["abweichung_zum_rechnungsbetrag"]==vor["davon_nach_geldart"]["abweichung_zum_rechnungsbetrag"],g["davon_nach_geldart"])
# Storno
r=a.post(f"/api/admin/belege/{rid}/stornieren"); chk("Storno",r.status_code==200,r.text)
st=sql(f"select id from belege where storno_von='{rid}'"); chk("Storno-Beleg behält Geldarten (negativ)",bool(st) and [p.get("geldart") for p in pos(st)]==["honorar","werbebudget","fremdkosten",None] and pos(st)[0]["preis_cent"]==-100000,pos(st) if st else "kein Storno-Beleg")
g=ga(); chk("Nach Storno: Auswertung gleicht sich wieder aus",g["davon_nach_geldart"]["honorar"]==vor["davon_nach_geldart"]["honorar"],g["davon_nach_geldart"])
# wiederkehrender Plan
r=a.post(P+"/abrechnungsplaene",json={"titel":"Plan B321","intervall_monate":1,"aus_buchungen":False,"positionen":[{"text":"Betreuung","menge":1,"einheit":"","preis_cent":9900,"geldart":"honorar"},{"text":"Werbebudget laufend","menge":1,"einheit":"","preis_cent":30000,"geldart":"werbebudget"}],"naechste_am":time.strftime("%Y-%m-%d")})
chk("Plan mit Geldarten angelegt",r.status_code==200,r.text)
pl=sql(f"select positionen->0->>'geldart'||','||(positionen->1->>'geldart') from abrechnungsplaene where kunden_id='{kid}'"); chk("Plan speichert Geldart",pl=="honorar,werbebudget",pl)
sql(f"update kunden set status='aktiv' where id='{kid}'")
import sys; sys.path.insert(0,"/home/claude/neu/markentrix-server/portal")
from app import db, abo
db.open_pool()
with db.tx("system") as cur:
    cur.execute("SELECT * FROM abrechnungsplaene WHERE kunden_id=%s",(kid,)); plan=cur.fetchone()
    e=abo.erzeugen(cur,plan,jetzt=True)
rb=sql(f"select id from belege where plan_id='{plan['id']}' order by erstellt_am desc limit 1")
chk("Wiederkehrende Rechnung erzeugt, Geldarten erhalten",bool(rb) and [p.get("geldart") for p in pos(rb)]==["honorar","werbebudget"],pos(rb) if rb else e)
# Altbestand: Position ohne Geldart bleibt ohne; Speichern ohne Geldart erfindet keine
r=a.post(P+"/belege",json={"art":"rechnung","betreff":"Alt","positionen":[{"text":"Alte Leistung","menge":1,"einheit":"","preis_cent":1234}]}); alt=r.json()["id"]
chk("Position ohne Geldart bleibt ohne (nicht zuordenbar statt geschätzt)",pos(alt)[0].get("geldart") is None)
