"""B07: Aufgaben-Voraussetzungen werden geprüft (Vorgänger, Kundenfreigabe, Qualitätsprüfung); Ausnahme nur mit Begründung; nachträglich entfallene Voraussetzung sichtbar."""
import httpx, subprocess, time
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
import os, sys
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import db as _db, freigabestand as _fs
_db.open_pool()
def freigeben(fid):
    """Wie die Kundenentscheidung: Status freigegeben und den freigegebenen Stand festhalten (ohne Stand gilt eine Freigabe nicht mehr als Nachweis)."""
    sql(f"update kundenfreigaben set status='freigegeben', entschieden_am=now() where id='{fid}'")
    with _db.tx("system") as cur:
        s,h=_fs.aktuell(cur,fid); _fs.festhalten(cur,fid,s,h)

sfx=str(int(time.time())+319)
kid=a.post("/api/admin/kunden",json={"firma":f"B319 {sfx}","email":f"b319{sfx}@kunde-extern.de"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
a.post(P+"/buchungen",json={"produkt_code":"WEB_LANDING"}); bw=sql(f"select id from buchungen where kunden_id='{kid}'"); sql(f"update buchungen set status='aktiv' where id='{bw}'")
a.post(f"{P}/buchungen/{bw}/aufgaben-erzeugen")
def aid(k): return sql(f"select id from aufgaben where buchung_id='{bw}' and vorlage_schluessel='{k}'")
def setze(k,status="erledigt",**kw): return a.patch(f"/api/admin/aufgaben/{aid(k)}",json={"status":status,**kw})
lage={x["titel"].split(" (")[0]:x for x in a.get(P+"/aufgaben-lage").json()}
chk("Lage: Entwurf blockiert (Unterlagen fehlen), Unterlagen bereit",lage["Website-Entwurf erstellen"]["zustand"]=="blockiert" and lage["Unterlagen und Inhalte vom Kunden einholen"]["zustand"]=="bereit",lage)
r=setze("entwurf"); chk("Entwurf ohne Unterlagen nicht abschließbar",r.status_code==409 and "Vorgängeraufgabe" in r.text,r.text)
chk("Aufgabe blieb offen",sql(f"select status from aufgaben where id='{aid('entwurf')}'")=="offen")
r=setze("entwurf",ausnahme_grund="kurz"); chk("Zu kurze Begründung reicht nicht",r.status_code==409)
chk("Unterlagen erledigen (keine Voraussetzung)",setze("unterlagen").status_code==200)
chk("Entwurf jetzt abschließbar",setze("entwurf").status_code==200)
r=setze("freigabe"); chk("Freigabe-Aufgabe ohne Kundenfreigabe nicht abschließbar",r.status_code==409 and "Kundenfreigabe" in r.text,r.text)
f=a.post(P+"/freigaben-kunden",json={"titel":"Entwurf","art":"website","inhalt":"V1","buchung_id":bw}).json()["id"]
chk("Noch wartende Freigabe reicht nicht",setze("freigabe").status_code==409)
freigeben(f)
chk("Mit gültiger Kundenfreigabe abschließbar",setze("freigabe").status_code==200)
r=setze("veroeffentlichung"); chk("Veröffentlichung ohne Prüfung: Vorgänger offen",r.status_code==409,r.text)
r=setze("pruefung"); chk("Prüfung-Aufgabe ohne bestandene Qualitätsprüfung nicht abschließbar",r.status_code==409 and "Qualitätsprüfung" in r.text,r.text)
r=setze("pruefung",ausnahme_grund="Prüfung wurde telefonisch mit dem Chef abgenommen, Protokoll folgt"); chk("Ausnahme mit Begründung möglich",r.status_code==200,r.text)
chk("Ausnahme an der Aufgabe festgehalten",sql(f"select ausnahme_von from aufgaben where id='{aid('pruefung')}'")=="chef@test.de" and int(sql(f"select length(ausnahme_grund) from aufgaben where id='{aid('pruefung')}'"))>10)
chk("Ausnahme protokolliert",sql(f"select count(*) from audit_log where aktion='aufgabe_ausnahme' and kunden_id='{kid}'")=="1")
# Nachträglich: Freigabe überholt (neue Version) -> Freigabe-Aufgabe erledigt, aber Voraussetzung entfallen
a.post(f"/api/admin/freigaben-kunden/{f}/neue-version",json={"inhalt":"V2"}) 
sql(f"update kundenfreigaben set status='zurueckgezogen' where id='{f}'")
lage={x["titel"].split(" (")[0]:x for x in a.get(P+"/aufgaben-lage").json()}
chk("Erledigte Aufgabe mit entfallener Voraussetzung sichtbar",lage["Entwurf vom Kunden freigeben lassen"]["zustand"]=="voraussetzung_entfallen",lage["Entwurf vom Kunden freigeben lassen"])
bl=a.get("/api/admin/blockaden").json()["liste"]
chk("Blockade 'Voraussetzung entfallen'",any(b["kunden_id"]==kid and b["code"]=="voraussetzung_entfallen" for b in bl),[b for b in bl if b["kunden_id"]==kid])
chk("Aufgabe wird nicht still wieder geöffnet",sql(f"select status from aufgaben where id='{aid('freigabe')}'")=="erledigt")
# Wieder öffnen und erneut abschließen benötigt wieder Prüfung
chk("Wieder öffnen erlaubt",setze("freigabe","offen").status_code==200)
chk("Erneutes Abschließen ohne gültige Freigabe verweigert",setze("freigabe").status_code==409)
# Manuelle Aufgaben bleiben frei
m=a.post("/api/admin/aufgaben",json={"titel":"Manuell","kunden_id":kid}).json()["id"]
chk("Manuelle Aufgabe ohne Voraussetzungen frei abschließbar",a.patch(f"/api/admin/aufgaben/{m}",json={"status":"erledigt"}).status_code==200)
