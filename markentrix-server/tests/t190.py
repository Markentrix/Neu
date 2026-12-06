"""Vertriebler entfernen: ohne Aufbewahrungsdaten vollständig löschen, mit Provisionen nur beenden und sperren (Daten bleiben)."""
import httpx, time, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time()))

def neu(name):
    r=a.post("/api/admin/vertrieb/partner",json={"name":name,"firma":"Firma X","email":f"{name.split()[0].lower()}{sfx}@v.de","telefon":"0511 99","status":"aktiv","einladen":True})
    return r.json()["id"]
def lead(pid):
    r=a.post("/api/admin/leads",json={"firma":f"Lead von {pid[:6]} {sfx}","ansprechpartner":"Ansprech","email":f"l{pid[:6]}{sfx}@l.de","telefon":f"0511 {abs(hash(pid))%9000000+1000000}","quelle":"manuell"})
    lid=r.json().get("id") or r.json().get("lead",{}).get("id")
    a.patch(f"/api/admin/leads/{lid}",json={"vertriebspartner_id":pid}); return lid

# --- A: nichts, was bleiben muss -> vollständig löschen
pa=neu("Anton Ohneprovision"); la=lead(pa)
p=a.get(f"/api/admin/vertrieb/partner/{pa}/loeschpruefung").json()
chk("Prüfung A: wird vollständig gelöscht",p["art"]=="geloescht" and p["behalten"]=={} and p["leads"]==1,p)
r=a.delete(f"/api/admin/vertrieb/partner/{pa}"); chk("A: Löschen klappt",r.status_code==200 and r.json()["art"]=="geloescht",r.text)
chk("A: Vertriebler ist weg",sql(f"select count(*) from vertriebspartner where id='{pa}'")=="0")
chk("A: Zugang ist weg",sql(f"select count(*) from benutzer where vertriebspartner_id='{pa}'")=="0")
chk("A: Lead bleibt, Zuordnung entfällt",sql(f"select count(*) from leads where id='{la}' and vertriebspartner_id is null")=="1")
chk("A: zweites Löschen -> 404",a.delete(f"/api/admin/vertrieb/partner/{pa}").status_code==404)

# --- B: Provision vorhanden -> beenden und sperren, Daten bleiben
pb=neu("Berta Mitprovision"); lb=lead(pb)
k=a.post("/api/admin/kunden",json={"firma":f"Provkunde {sfx}","ansprechpartner":"Pia Prov","email":f"pp{sfx}@k.de","telefon":"0511 123456","strasse":"Weg 1","plz":"29221","ort":"Celle","branche":"Kfz","paket_code":"KI_ONE","einladen":False}).json()["id"]
a.put(f"/api/admin/kunden/{k}/partner",json={"partner_id":pb})
sql(f"insert into provisionen (vertriebspartner_id, kunden_id, monat, vertragsmonat, basis_cent, prozent, betrag_cent) values ('{pb}','{k}','2026-12-01',1,10000,10,1000)")
p=a.get(f"/api/admin/vertrieb/partner/{pb}/loeschpruefung").json()
chk("Prüfung B: Provisionen bleiben, wird nur beendet",p["art"]=="beendet" and p["behalten"].get("Provisionen")==1,p)
r=a.delete(f"/api/admin/vertrieb/partner/{pb}"); chk("B: Beenden klappt",r.status_code==200 and r.json()["art"]=="beendet",r.text)
chk("B: Vertriebler bleibt als beendet",sql(f"select status from vertriebspartner where id='{pb}'")=="beendet")
chk("B: Kontaktdaten sind geleert",sql(f"select coalesce(email,'')||coalesce(telefon,'')||coalesce(notiz,'') from vertriebspartner where id='{pb}'")=="")
chk("B: Zugang ist weg",sql(f"select count(*) from benutzer where vertriebspartner_id='{pb}'")=="0")
chk("B: Provision bleibt erhalten",sql(f"select count(*) from provisionen where vertriebspartner_id='{pb}'")=="1")
chk("B: Kundenzuordnung bleibt (laufende Provision)",sql(f"select count(*) from kunden where id='{k}' and vertriebspartner_id='{pb}'")=="1")
chk("B: offener Lead geht zurück",sql(f"select count(*) from leads where id='{lb}' and vertriebspartner_id is null")=="1")
chk("B: im Protokoll vermerkt",int(sql("select count(*) from audit_log where aktion in ('partner_geloescht','partner_beendet_gesperrt')") or 0)>=2)

# --- ohne Anmeldung / als Vertriebler nicht erlaubt
chk("ohne Anmeldung nicht erlaubt",httpx.delete(B+f"/api/admin/vertrieb/partner/{pb}",headers=H).status_code in (401,403))
