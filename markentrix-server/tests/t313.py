import httpx, time, re, email, subprocess, io, sys, json, datetime, base64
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
import concurrent.futures as cf
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time()))
def neuer_kunde(name):
    a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True})
    kid=sql(f"select id from kunden where email='{name.lower()}{sfx}@k.de'")
    time.sleep(1.2); httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return kid,c,f"{name.lower()}{sfx}@k.de"
kid,c,kmail=neuer_kunde("Frei")
P=f"/api/admin/kunden/{kid}"
# ---- A06: Freigabe an Version und Stand gebunden
r=a.post(P+"/freigaben-kunden",json={"titel":"Anzeige Januar","art":"social","inhalt":"Version eins"}); f1=r.json()["id"]
fl=[f for f in c.get("/api/kunde/freigaben").json() if f["id"]==f1][0]
chk("Kunde erhält Stand-Kennung der wartenden Freigabe",bool(fl.get("stand_hash")),fl)
chk("Falsche Stand-Kennung wird abgewiesen",c.post(f"/api/kunde/freigaben/{f1}/entscheiden",json={"entscheidung":"freigegeben","stand_hash":"x"*64}).status_code==409)
chk("Status blieb 'wartet'",sql(f"select status from kundenfreigaben where id='{f1}'")=="wartet")
png=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==") if False else b"\x89PNG\r\n\x1a\n0000"
chk("Datei während 'wartet' erlaubt",a.post(f"/api/admin/freigaben-kunden/{f1}/dateien",files={"datei":("a.png",png,"image/png")}).status_code==200)
alt=fl["stand_hash"]
r=c.post(f"/api/kunde/freigaben/{f1}/entscheiden",json={"entscheidung":"freigegeben","stand_hash":alt}); chk("Freigabe mit altem Stand nach Änderung abgewiesen",r.status_code==409,r.text)
neu=[f for f in c.get("/api/kunde/freigaben").json() if f["id"]==f1][0]["stand_hash"]; chk("Stand-Kennung hat sich geändert",neu!=alt)
# Doppelklick: zwei parallele Entscheidungen, genau eine gewinnt
def entscheide(_): return httpx.Client(base_url=B,headers=H,cookies=c.cookies).post(f"/api/kunde/freigaben/{f1}/entscheiden",json={"entscheidung":"freigegeben","stand_hash":neu}).status_code
with cf.ThreadPoolExecutor(6) as ex: codes=list(ex.map(entscheide,range(6)))
chk("Parallele Entscheidungen: genau eine Freigabe",codes.count(200)==1,codes)
chk("Festgehaltener Stand gespeichert",sql(f"select stand_hash is not null and freigegebener_stand is not null from kundenfreigaben where id='{f1}'")=="t")
r=a.post(f"/api/admin/freigaben-kunden/{f1}/dateien",files={"datei":("b.png",png,"image/png")}); chk("Datei nach Freigabe nicht mehr änderbar",r.status_code==409,r.text)
# Ablehnen → neue Version → alte Freigabe überholt
f2=a.post(P+"/freigaben-kunden",json={"titel":"Anzeige Februar","art":"social","inhalt":"V1"}).json()["id"]
c.post(f"/api/kunde/freigaben/{f2}/entscheiden",json={"entscheidung":"abgelehnt","kommentar":"Bitte ändern"})
r=a.post(f"/api/admin/freigaben-kunden/{f2}/neue-version",json={"inhalt":"V2"}); chk("Neue Version nach Ablehnung",r.status_code==200,r.text); f2b=r.json().get("id")
tok=linktoken(kmail); chk("Freigabe-Link in Mail",bool(tok))
p=httpx.Client(base_url=B,headers=H)
v=p.get(f"/api/freigabe-link/{tok}"); chk("Link liefert Stand-Kennung",v.status_code==200 and bool(v.json().get("stand_hash")),v.text[:200])
if v.status_code==200:
    chk("Link mit falschem Stand abgewiesen",p.post(f"/api/freigabe-link/{tok}/entscheiden",json={"entscheidung":"freigegeben","name":"Tina Test","stand_hash":"y"*64}).status_code==409)
    chk("Link mit richtigem Stand",p.post(f"/api/freigabe-link/{tok}/entscheiden",json={"entscheidung":"freigegeben","name":"Tina Test","stand_hash":v.json()["stand_hash"]}).status_code==200)
# ---- Qualitätsprüfung erkennt Stand nach Freigabe
q=a.post(P+"/qualitaet",json={"art":"anzeigen","titel":"Anzeigen Jan","freigabe_id":f1}).json()["id"]
for k in ("zielseite","motiv","ziel"): a.put(f"{P}/qualitaet/{q}/punkt",json={"schluessel":k,"status":"ok"})
r=a.post(f"{P}/qualitaet/{q}/abschliessen"); chk("Mit freigegebenem, unverändertem Stand bestanden",r.status_code==200 and r.json()["status"]=="bestanden",r.text)
sql(f"update kundenfreigaben set inhalt='heimlich geändert' where id='{f1}'")
q2=a.post(P+"/qualitaet",json={"art":"anzeigen","titel":"Anzeigen Jan 2","freigabe_id":f1}).json()["id"]
for k in ("zielseite","motiv","ziel"): a.put(f"{P}/qualitaet/{q2}/punkt",json={"schluessel":k,"status":"ok"})
r=a.post(f"{P}/qualitaet/{q2}/abschliessen"); chk("Nach Änderung des Inhalts nicht mehr bestanden",r.status_code==409 and "Stand" in r.text,r.text)
# ---- Rechte: eingeschränkter Admin ohne Finanzen / ohne volle Rechte
a.post("/api/admin/mitarbeiter",json={"email":f"ma{sfx}@t.de","name":"Max Mitarbeiter","rechte":["kunden"]}); time.sleep(1.5)
httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"ma{sfx}@t.de"),"password":"MaxPasswort1234"})
ma=httpx.Client(base_url=B,headers=H); chk("Mitarbeiter Login",ma.post("/api/login",json={"email":f"ma{sfx}@t.de","password":"MaxPasswort1234"}).status_code==200)
chk("Ohne Finanzrecht: Geldarten gesperrt",ma.get("/api/admin/geldarten").status_code==403)
ak=ma.get(P+"/auftragsakte").json(); chk("Akte ohne Finanzrecht verbirgt Finanzen",ak["finanzen"].get("verborgen") is True,ak["finanzen"])
chk("Ausnahme braucht vollen Zugriff",ma.post(f"{P}/qualitaet/{q2}/ausnahme",json={"grund":"Ausnahme ohne Berechtigung versuchen"}).status_code==403)
chk("Kunde hat keinen Zugriff auf Akte/Zugänge/Umfang/Blockaden",all(c.get(u).status_code in (401,403) for u in (P+"/auftragsakte",P+"/zugaenge",P+"/umfang","/api/admin/blockaden")))
# ---- Parallelität Umfang/Änderung/Beendigung
a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"}); bw=sql(f"select id from buchungen where kunden_id='{kid}' and produkt_code='WEB_LANDING'")
def ub(_): return httpx.Client(base_url=B,headers=H,cookies=a.cookies).post(f"{P}/buchungen/{bw}/umfang/uebernehmen").status_code
with cf.ThreadPoolExecutor(6) as ex: cu=list(ex.map(ub,range(6)))
chk("Parallele Umfangsübernahme ergibt genau einen Datensatz",sql(f"select count(*) from buchung_umfang where buchung_id='{bw}'")=="1" and all(x in (200,409) for x in cu),cu)
a.put(f"{P}/buchungen/{bw}/umfang",json={"umfang":"Onepager"}); a.post(f"{P}/buchungen/{bw}/umfang/bestaetigen")
aid=a.post(f"{P}/buchungen/{bw}/aenderungen",json={"art":"aenderung","beschreibung":"Mehr Umfang","neue_werte":{"umfang":"Onepager plus Blog"}}).json()["aenderung"]["id"]
a.post(f"{P}/aenderungen/{aid}/bestaetigen",json={"nachweis":"Schriftlich per Mail bestätigt am 2027-01-01"})
def an(_): return httpx.Client(base_url=B,headers=H,cookies=a.cookies).post(f"{P}/aenderungen/{aid}/anwenden").status_code
with cf.ThreadPoolExecutor(6) as ex: ca=list(ex.map(an,range(6)))
chk("Parallele Anwendung: Version nur einmal erhöht",sql(f"select version from buchung_umfang where buchung_id='{bw}'")=="2",ca)
chk("Genau ein Stand je Version",sql(f"select count(*) from buchung_umfang_staende where buchung_id='{bw}'")=="2")
def erz(_): return httpx.Client(base_url=B,headers=H,cookies=a.cookies).post(f"{P}/buchungen/{bw}/aufgaben-erzeugen").status_code
with cf.ThreadPoolExecutor(6) as ex: list(ex.map(erz,range(6)))
n=sql(f"select count(*) from aufgaben where buchung_id='{bw}'"); d=sql(f"select count(distinct auto_schluessel) from aufgaben where buchung_id='{bw}'")
chk("Parallele Aufgabenerzeugung ohne Dubletten",n==d and int(n)>0,(n,d))
def be(_): return httpx.Client(base_url=B,headers=H,cookies=a.cookies).post(f"{P}/buchungen/{bw}/beenden",json={"grund":"Kündigung zum Monatsende","bestaetigt":True}).status_code
with cf.ThreadPoolExecutor(6) as ex: cb=list(ex.map(be,range(6)))
chk("Parallele Beendigung bleibt konsistent",sql(f"select status from buchungen where id='{bw}'") in ("beendet","gekuendigt") and all(x in (200,409) for x in cb),cb)
chk("Beendigung schließt Aufgaben mit Vermerk, löscht nichts",int(sql(f"select count(*) from aufgaben where buchung_id='{bw}'"))==int(n) and int(sql(f"select count(*) from aufgaben where buchung_id='{bw}' and status='offen'"))==0)
