"""B16: Erledigte Zugangsübergabe wird bei wesentlicher Änderung wieder geöffnet; frühere Nachweise bleiben; dokumentierte Übergabe und bestätigter Entzug sind unterscheidbar."""
import httpx, subprocess, time
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time())+322)
kid=a.post("/api/admin/kunden",json={"firma":f"B322 {sfx}","email":f"b322{sfx}@kunde-extern.de"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
z=a.post(P+"/zugaenge",json={"art":"werbekonto","bezeichnung":"Google Ads Konto Beispiel","eigentuemer":"kunde","berechtigung":"bearbeiten","kostentraeger":"kunde","verantwortlich":"Chef","bei_vertragsende":"behalten"}).json()["id"]
def row(): return a.get(P+"/zugaenge").json()["zugaenge"][0]
r=a.post(f"{P}/zugaenge/{z}/erledigt",json={"art":"dokumentiert","nachweis":"Kunde hat per Mail zugestimmt, Konto bleibt bei uns"}); chk("Übergabe als dokumentiert erledigt",r.status_code==200 and row()["uebergabe_status"]=="erledigt" and row()["erledigt_art"]=="dokumentiert",r.text)
chk("Geheimnis im Nachweis abgewiesen",a.post(f"{P}/zugaenge/{z}/erledigt",json={"nachweis":"passwort: geheim123"}).status_code==400)
# Unwesentliche Änderung öffnet nicht
a.patch(f"{P}/zugaenge/{z}",json={"notiz":"Nur eine Notiz"}); chk("Notiz ändern lässt Erledigung bestehen",row()["uebergabe_status"]=="erledigt")
# Gleicher Wert öffnet nicht
a.patch(f"{P}/zugaenge/{z}",json={"bei_vertragsende":"behalten"}); chk("Gleicher Wert lässt Erledigung bestehen",row()["uebergabe_status"]=="erledigt")
# behalten -> entziehen
a.patch(f"{P}/zugaenge/{z}",json={"bei_vertragsende":"entziehen"}); rr=row()
chk("behalten -> entziehen: Vorgang wieder offen",rr["uebergabe_status"]=="offen" and rr["erledigt_am"] is None and rr["wieder_geoeffnet_am"],rr)
chk("Früherer Nachweis bleibt erhalten",len(rr["uebergabe_nachweise"])==1 and rr["uebergabe_nachweise"][0]["bei_vertragsende"]=="behalten" and rr["uebergabe_nachweise"][0]["nachweis"].startswith("Kunde hat per Mail"),rr["uebergabe_nachweise"])
chk("Zählt wieder als offene Übergabe",a.get(P+"/zugaenge").json()["uebergabe_offen"]==1)
chk("Vertragsende-Prüfung meldet offenen Zugang",any("bergabe" in x or "Zugang" in x or "Zugäng" in x for x in a.get(P+"/vertragsende-pruefung").json()["schritte"]),a.get(P+"/vertragsende-pruefung").json()["schritte"])
r=a.post(f"{P}/zugaenge/{z}/erledigt",json={"art":"technisch_bestaetigt","nachweis":"Zugriff im Werbekonto entfernt, Screenshot liegt in der Ablage"}); rr=row()
chk("Erneut erledigt als technisch bestätigt, Historie behalten",r.status_code==200 and rr["erledigt_art"]=="technisch_bestaetigt" and len(rr["uebergabe_nachweise"])==1,rr)
# Eigentümer ändern öffnet erneut
a.patch(f"{P}/zugaenge/{z}",json={"eigentuemer":"markentrix"}); rr=row(); chk("Eigentumswechsel öffnet erneut, zwei Nachweise",rr["uebergabe_status"]=="offen" and len(rr["uebergabe_nachweise"])==2,rr["uebergabe_nachweise"])
# Noch offene Übergabe: Änderung ändert nichts an der Historie
a.patch(f"{P}/zugaenge/{z}",json={"berechtigung":"lesen"}); chk("Offen bleibt offen, keine zusätzlichen Nachweise",len(row()["uebergabe_nachweise"])==2 and row()["uebergabe_status"]=="offen")
chk("Protokoll der Wiedereröffnung",sql(f"select count(*) from audit_log where aktion='zugang_uebergabe_wieder_geoeffnet' and kunden_id='{kid}'")=="2")
