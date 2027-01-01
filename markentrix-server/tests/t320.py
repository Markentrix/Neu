import httpx, time, re, email, subprocess, base64
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
def mail_an(adr, enthaelt=""):
    time.sleep(1.2)
    return [m for m in mails() if adr in str(m["To"]) and enthaelt in str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))) + text(m)]
def token(adr):
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m))
            if g: return g.group(1)
def linktoken(adr):
    time.sleep(1.5)
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"freigabe\?t=([A-Za-z0-9_-]+)",text(m) or "")
            if g: return g.group(1)
import concurrent.futures as cf, pathlib, json, shutil, glob, os
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time()))
def neuer_kunde(name):
    a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True})
    kid=sql(f"select id from kunden where email='{name.lower()}{sfx}@k.de'")
    time.sleep(1.2); httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return kid,c,f"{name.lower()}{sfx}@k.de"

S="/var/tmp/pt/s"; Q="/var/tmp/pt/b/queue"
kid,c,kmail=neuer_kunde("Stand"); P=f"/api/admin/kunden/{kid}"
a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"}); bw=sql(f"select id from buchungen where kunden_id='{kid}'"); sql(f"update buchungen set status='in_einrichtung' where id='{bw}'")
sql(f"insert into kunden_module (kunden_id, modul_code, aktiv) values ('{kid}','website',true) on conflict do nothing")
demo=f"stand{sfx}"; D=pathlib.Path(S)/"demos"/demo; D.mkdir(parents=True,exist_ok=True)
(D/"index.html").write_text("<!doctype html><html><body><h1>Version A</h1></body></html>"); (D/"site.json").write_text(json.dumps({"typ":"demo","name":demo,"kunde":"x"}))
dom=f"stand{sfx}.de"
def entscheide(fid,dec="freigegeben"):
    fl=[f for f in c.get("/api/kunde/freigaben").json() if f["id"]==fid][0]
    return c.post(f"/api/kunde/freigaben/{fid}/entscheiden",json={"entscheidung":dec,"stand_hash":fl["stand_hash"]})
# ---- B05: Prüfung mit Leistung und konkreter Freigabe
r=a.post("/api/admin/websites/vorschau-freigabe",json={"kunden_id":kid,"demo_name":demo,"hinweis":""}); chk("Vorschau zur Freigabe gesendet",r.status_code==200,r.text); f1=sql(f"select id from kundenfreigaben where kunden_id='{kid}' and demo_name='{demo}'")
o=a.get(P+"/qualitaet/optionen").json(); chk("B05 Auswahl liefert Leistung und Freigabe mit Status/Version",len(o["leistungen"])==1 and o["freigaben"][0]["status"]=="wartet" and o["freigaben"][0]["version"]>=1,o)
k2=a.post("/api/admin/kunden",json={"firma":f"Fremd {sfx}","email":f"fremd{sfx}@kunde-extern.de"}).json()["id"]; a.post(f"/api/admin/kunden/{k2}/buchungen",json={"produkt_code":"KI_ONE"}); fremd_b=sql(f"select id from buchungen where kunden_id='{k2}'")
fremd_f=a.post(f"/api/admin/kunden/{k2}/freigaben-kunden",json={"titel":"Fremde Freigabe","art":"social","inhalt":"x"}).json()["id"]
r=a.post(P+"/qualitaet",json={"art":"website","titel":"Fremd-Test","freigabe_id":fremd_f}); chk("B05 Freigabe eines anderen Kunden abgewiesen",bool(fremd_f) and r.status_code==400,(fremd_f,r.status_code,r.text))
r=a.post(P+"/qualitaet",json={"art":"website","titel":"Fremd-Test","buchung_id":fremd_b}); chk("B05 Fremde Leistung abgewiesen",bool(fremd_b) and r.status_code==400,(fremd_b,r.status_code,r.text))
# Veröffentlichung ohne Prüfung gesperrt (Website in Einrichtung, Auftrag offen)
a.post(P+"/umsetzung/anlegen")
r=a.post("/api/admin/websites/demo-zu-live",json={"demo":demo,"domain":dom,"kunden_id":kid,"trotzdem":True}); chk("B14 Live ohne Qualitätsprüfung gesperrt",r.status_code==409 and "Qualitätsprüfung" in r.text,r.text)
chk("Nichts zum Server-Dienst abgelegt",len(glob.glob(Q+f"/auftrag-*.json"))==0 or all(dom not in open(x).read() for x in glob.glob(Q+"/auftrag-*.json")))
r=entscheide(f1); chk("Kunde gibt Vorschau frei (Stand festgehalten)",r.status_code==200 and sql(f"select stand_hash is not null and freigegebener_stand ? 'demo' from kundenfreigaben where id='{f1}'")=="t",r.text)
q=a.post(P+"/qualitaet",json={"art":"website","titel":"Prüfung Start","buchung_id":bw,"freigabe_id":f1}).json()["id"]
for pk in ("mobil","formulare","links","umfang"): a.put(f"{P}/qualitaet/{q}/punkt",json={"schluessel":pk,"status":"ok"})
chk("B05 Punkt 'Freigabe' automatisch ok, Prüfung regulär bestanden (ohne Ausnahme)",a.post(f"{P}/qualitaet/{q}/abschliessen").json().get("status")=="bestanden")
ql=[x for x in a.get(P+"/qualitaet").json() if x["id"]==q][0]; chk("B14 Gültigkeit: verwendbar",ql["gueltigkeit"]["verwendbar"] and ql["status"]=="bestanden",ql["gueltigkeit"])
# ---- B13: Live verwendet freigegebenen Stand
r=a.post("/api/admin/websites/demo-zu-live",json={"demo":demo,"domain":dom,"kunden_id":kid}); chk("Live mit freigegebenem Stand und gültiger Prüfung erlaubt",r.status_code==200,r.text)
chk("Auftrag für Server-Dienst angelegt",any(dom in open(x).read() for x in glob.glob(Q+"/auftrag-*.json")))
for x in glob.glob(Q+"/auftrag-*.json"): os.unlink(x)
for x in glob.glob(S+"/live/.upload-*"): shutil.rmtree(x,ignore_errors=True)
# Demo nachträglich geändert -> Freigabe und Prüfung überholt
(D/"index.html").write_text("<!doctype html><html><body><h1>Version B heimlich geändert</h1></body></html>")
r=a.post("/api/admin/websites/demo-zu-live",json={"demo":demo,"domain":dom,"kunden_id":kid,"trotzdem":True}); chk("B13 Geänderte Demo: alte Freigabe ungültig, auch mit 'trotzdem' gesperrt",r.status_code==409 and "geändert" in r.text,r.text)
ql=[x for x in a.get(P+"/qualitaet").json() if x["id"]==q][0]; chk("B14 Prüfung überholt, Historie 'bestanden' bleibt",ql["status"]=="bestanden" and not ql["gueltigkeit"]["verwendbar"] and "Überholt" in ql["gueltigkeit"]["grund"],ql["gueltigkeit"])
ok=a.post(P+"/qualitaet",json={"art":"website","titel":"Neu","freigabe_id":f1}); chk("B14 Neue Prüfung möglich, alte unverändert",ok.status_code==200 and sql(f"select status from qualitaetspruefungen where id='{q}'")=="bestanden")
# Neue Version freigeben -> wieder live möglich
r=a.post("/api/admin/websites/vorschau-freigabe",json={"kunden_id":kid,"demo_name":demo,"hinweis":"neuer Stand"}); f2=sql(f"select id from kundenfreigaben where kunden_id='{kid}' and demo_name='{demo}' order by angefragt_am desc limit 1")
r=entscheide(f2); chk("Neue Freigabe zum neuen Stand",r.status_code==200,r.text)
r=a.post("/api/admin/websites/demo-zu-live",json={"demo":demo,"domain":dom,"kunden_id":kid}); chk("B14 Neue Freigabe, aber letzte Prüfung noch offen: weiter gesperrt",r.status_code==409 and "offen" in r.text,r.text)
q2=sql(f"select id from qualitaetspruefungen where kunden_id='{kid}' and titel='Neu'"); a.put(f"{P}/qualitaet/{q2}/verknuepfung",json={"buchung_id":bw,"freigabe_id":f2})
chk("B05 Korrekturweg: Verknüpfung nachträglich gesetzt",sql(f"select freigabe_id from qualitaetspruefungen where id='{q2}'")==f2)
for pk in ("mobil","formulare","links","umfang"): a.put(f"{P}/qualitaet/{q2}/punkt",json={"schluessel":pk,"status":"ok"})
chk("Zweite Prüfung bestanden",a.post(f"{P}/qualitaet/{q2}/abschliessen").json().get("status")=="bestanden")
r=a.post("/api/admin/websites/demo-zu-live",json={"demo":demo,"domain":dom,"kunden_id":kid}); chk("Mit neuer Freigabe und neuer Prüfung wieder live erlaubt",r.status_code==200,r.text)
# Rückweg
chk("Rückweg auf bekannte Version vorhanden",a.post("/api/admin/websites/zurueck",json={"art":"live","name":dom}).status_code==200)
for x in glob.glob(Q+"/auftrag-*.json"): os.unlink(x)
for x in glob.glob(S+"/live/.upload-*"): shutil.rmtree(x,ignore_errors=True)
