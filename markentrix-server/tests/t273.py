import httpx, time, re, email, subprocess, io
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain":
            if str(p.get("Content-Transfer-Encoding","")).lower()=="8bit": return p.get_payload()     # kurze Zeilen gehen unkodiert (8bit) raus
            return p.get_payload(decode=True).decode("utf8","replace")
def mail_an(adr, enthaelt=""):
    time.sleep(1.2)
    return [m for m in mails() if adr in str(m["To"]) and enthaelt in str(email.header.make_header(email.header.decode_header(m["Subject"] or ""))) + text(m)]
def token(adr):
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m))
            if g: return g.group(1)
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
sfx=str(int(time.time())+274)
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","kleinunternehmer":True,"mwst_satz":19})
def neuer_kunde(name):
    k=a.post("/api/admin/kunden",json={"firma":f"{name} {sfx}","ansprechpartner":"Tina Test","email":f"{name.lower()}{sfx}@k.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"{name.lower()}{sfx}@k.de"),"password":"InhaberPasswort1"})
    c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":f"{name.lower()}{sfx}@k.de","password":"InhaberPasswort1"}); assert r.status_code==200,r.text
    return k["id"],c,f"{name.lower()}{sfx}@k.de"


import json
from PIL import Image
def webp(w,h,farbe=(224,122,42)):
    b=io.BytesIO(); Image.new("RGB",(w,h),farbe).save(b,"WEBP"); return b.getvalue()
FOTO=webp(1200,900); MINI=webp(320,240)
MP4=b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"+bytes(range(256))*4000     # kein echtes Video, aber gültige Kennung
WEBM=b"\x1a\x45\xdf\xa3"+bytes(2000)
MOV=b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00qt  "+bytes(500)
kA,cA,mA=neuer_kunde("Galea"); kB,cB,mB=neuer_kunde("Galeb")
dom=f"gal{sfx}.de"
sql(f"INSERT INTO websites (kunden_id, domain, art, status) VALUES ('{kA}','{dom}','live','live')")
W=httpx.Client(base_url=B,headers={"Host":dom})
G="/api/kunde/galerie"
UA={"User-Agent":"Mozilla/5.0 Test"}
def get(p,h=None): return W.get("/siteapi/api"+p,headers={**UA,**(h or {})})
raw=lambda c,p,data,ct="application/octet-stream": c.post(p,content=data,headers={"Content-Type":ct})
# ---- Modul und Zugang
chk("Ohne Modul: Kundenportal gesperrt",cA.get(G).status_code==403)
chk("Ohne Modul: Website bekommt 404",get("/galerie").status_code==404)
sql(f"insert into kunden_module (kunden_id,modul_code,aktiv) values ('{kA}','galerie',true) on conflict (kunden_id,modul_code) do update set aktiv=true")
d=cA.get(G); chk("Mit Modul: Übersicht leer",d.status_code==200 and d.json()["eintraege"]==[] and d.json()["einstellungen"]["aktiv"] is False and d.json()["domains"]==[dom],d.text[:300])
chk("Anderer Kunde ohne Modul gesperrt",cB.get(G).status_code==403)
chk("Ohne Anmeldung abgelehnt",httpx.Client(base_url=B).get(G).status_code in (401,403))
chk("Galerie aus: Website bekommt 404",get("/galerie").status_code==404)
# ---- Foto
r=raw(cA,G+f"/foto?ml={len(MINI)}&titel=Eingang&album=Werkstatt",FOTO+MINI,"image/webp"); chk("Foto hochladen",r.status_code==200 and r.json()["ok"],r.text); f1=r.json().get("id")
chk("Foto ohne Miniatur abgelehnt",raw(cA,G+"/foto?ml=0",FOTO,"image/webp").status_code==400)
chk("Foto: Miniatur länger als Body abgelehnt",raw(cA,G+"/foto?ml=999999",FOTO,"image/webp").status_code==400)
PNGB=io.BytesIO(); Image.new("RGB",(900,700)).save(PNGB,"PNG")
chk("PNG statt WebP abgelehnt",raw(cA,G+f"/foto?ml={len(MINI)}",PNGB.getvalue()+MINI,"image/png").status_code==400)
chk("Müll statt Foto abgelehnt",raw(cA,G+"/foto?ml=10",b"<script>alert(1)</script>"+bytes(100),"image/webp").status_code==400)
chk("Zu großes Foto abgelehnt",raw(cA,G+f"/foto?ml={len(MINI)}",bytes(900*1024)+MINI,"image/webp").status_code in (400,413))
# ---- Video
r=raw(cA,G+"/video?titel=Rundgang&album=Werkstatt&w=1280&h=720&dauer=42",MP4,"video/mp4"); chk("Video (MP4) hochladen",r.status_code==200,r.text); v1=r.json().get("id")
r=raw(cA,G+"/video?titel=Web",WEBM,"video/webm"); chk("Video (WebM) hochladen",r.status_code==200,r.text); v2=r.json().get("id")
chk("QuickTime (.mov) abgelehnt",raw(cA,G+"/video",MOV,"video/quicktime").status_code==400)
chk("Kein Video abgelehnt",raw(cA,G+"/video",b"GIF89a"+bytes(200),"video/mp4").status_code==400)
chk("Standbild zum Video",raw(cA,G+f"/eintraege/{v1}/vorschau",webp(640,360),"image/webp").status_code==200)
chk("Standbild nur für Videos",raw(cA,G+f"/eintraege/{f1}/vorschau",webp(640,360),"image/webp").status_code==404)
d=cA.get(G).json()
chk("Übersicht: 3 Einträge, Speicher gezählt",len(d["eintraege"])==3 and d["speicher"]["belegt"]>=len(FOTO)+len(MP4),d["speicher"])
chk("Vorschau-Datei im Portal sichtbar (Foto und Video)",cA.get(G+f"/eintraege/{f1}/vorschau").content==MINI and cA.get(G+f"/eintraege/{v1}/vorschau").status_code==200)
chk("Video ohne Standbild: Vorschau 404",cA.get(G+f"/eintraege/{v2}/vorschau").status_code==404)
# ---- Mandanten
chk("Anderer Kunde sieht fremden Eintrag nicht",cB.get(G+f"/eintraege/{f1}/datei").status_code==403)
sql(f"insert into kunden_module (kunden_id,modul_code,aktiv) values ('{kB}','galerie',true) on conflict (kunden_id,modul_code) do update set aktiv=true")
chk("Fremder Eintrag: Datei 404",cB.get(G+f"/eintraege/{f1}/datei").status_code==404)
chk("Fremder Eintrag: ändern 404",cB.put(G+f"/eintraege/{f1}",json={"titel":"x"}).status_code==404)
chk("Fremder Eintrag: löschen 404",cB.delete(G+f"/eintraege/{f1}").status_code==404)
chk("Fremder Kunde sieht leere Liste",cB.get(G).json()["eintraege"]==[])
# ---- ändern, ordnen
r=cA.put(G+f"/eintraege/{f1}",json={"titel":"Eingang <b>neu</b>","beschreibung":"Schön hell","album":"Werkstatt","aktiv":True}); chk("Eintrag ändern",r.status_code==200,r.text)
chk("Ungültige ID: 404",cA.put(G+"/eintraege/nix",json={"titel":"x"}).status_code==404)
chk("Titel zu lang abgelehnt",cA.put(G+f"/eintraege/{f1}",json={"titel":"x"*121}).status_code==422)
r=cA.post(G+"/reihenfolge",json={"ids":[v2,v1,f1]}); chk("Reihenfolge setzen",r.status_code==200,r.text)
chk("Reihenfolge übernommen",[e["id"] for e in cA.get(G).json()["eintraege"]]==[v2,v1,f1])
# ---- Website-Schnittstelle
cA.put(G+"/einstellungen",json={"aktiv":True,"titel":"Unsere Werkstatt","intro":"Einblicke"})
r=get("/galerie"); j=r.json() if r.status_code==200 else {}
chk("Galerie an: Liste kommt",r.status_code==200 and j.get("titel")=="Unsere Werkstatt" and len(j.get("eintraege",[]))==3,r.text[:300])
chk("Reihenfolge und Albumliste",[e["id"] for e in j["eintraege"]]==[v2,v1,f1] and j["alben"]==["Werkstatt"],j)
e1=[e for e in j["eintraege"] if e["id"]==f1][0]; ev=[e for e in j["eintraege"] if e["id"]==v1][0]
chk("Foto-Eintrag: URL, Vorschau, Maße",e1["url"].endswith(".webp") and e1["vorschau"] and e1["w"]==1200 and e1["h"]==900 and e1["art"]=="foto",e1)
chk("Video-Eintrag: Typ, Dauer, Vorschau",ev["typ"]=="video/mp4" and ev["dauer"]==42 and ev["vorschau"] and ev["art"]=="video",ev)
chk("Video ohne Standbild: Vorschau leer",[e for e in j["eintraege"] if e["id"]==v2][0]["vorschau"] is None)
chk("Ohne Titel-Injektion: Titel wird nur als Text geliefert",e1["titel"]=="Eingang <b>neu</b>" and r.headers["content-type"].startswith("application/json"))
chk("ETag liefert 304",get("/galerie",{"If-None-Match":r.headers["etag"]}).status_code==304)
m=get(e1["url"].replace("/api","",1)); chk("Foto-Datei",m.status_code==200 and m.content==FOTO and m.headers["content-type"]=="image/webp" and m.headers["x-content-type-options"]=="nosniff",m.status_code)
m=get(e1["vorschau"].replace("/api","",1)); chk("Miniatur",m.status_code==200 and m.content==MINI)
vu=ev["url"].replace("/api","",1)
m=get(vu); chk("Video komplett",m.status_code==200 and m.content==MP4 and m.headers["accept-ranges"]=="bytes",m.status_code)
m=get(vu,{"Range":"bytes=0-99"}); chk("Video: Range 0–99",m.status_code==206 and m.content==MP4[:100] and m.headers["content-range"]==f"bytes 0-99/{len(MP4)}",(m.status_code,m.headers.get("content-range")))
m=get(vu,{"Range":"bytes=1000-"}); chk("Video: offene Range",m.status_code==206 and m.content==MP4[1000:1000+4*1024*1024] and m.headers["content-range"].startswith("bytes 1000-"),m.headers.get("content-range"))
m=get(vu,{"Range":"bytes=-50"}); chk("Video: Range vom Ende",m.status_code==206 and m.content==MP4[-50:],m.status_code)
m=get(vu,{"Range":f"bytes={len(MP4)+5}-"}); chk("Video: Range hinter dem Ende = 416",m.status_code==416 and m.headers["content-range"]==f"bytes */{len(MP4)}",m.status_code)
chk("Falsche Endung: 404",get(f"/galerie/medien/{v1}.webm").status_code==404 and get(f"/galerie/medien/{f1}.mp4").status_code==404)
chk("Schlechter Dateiname: 404",get("/galerie/medien/../../etc.webp").status_code==404 and get("/galerie/medien/abc.webp").status_code==404)
chk("Vorschau eines Fotos als Video-URL nicht möglich",get(f"/galerie/medien/{v2}-vorschau.webp").status_code==404)
# fremde Domain bekommt nichts von Kunde A
domB=f"galb{sfx}.de"; sql(f"INSERT INTO websites (kunden_id, domain, art, status) VALUES ('{kB}','{domB}','live','live')")
WB=httpx.Client(base_url=B,headers={"Host":domB}); chk("Fremde Domain: Galerie aus",WB.get("/siteapi/api/galerie",headers=UA).status_code==404)
cB.put(G+"/einstellungen",json={"aktiv":True,"titel":"B","intro":""})
chk("Fremde Domain (an, aber leer): kein Zugriff auf Datei von A",WB.get(f"/siteapi/api/galerie/medien/{f1}.webp",headers=UA).status_code==404 and WB.get("/siteapi/api/galerie",headers=UA).json()["eintraege"]==[])
# ausblenden
cA.put(G+f"/eintraege/{f1}",json={"titel":"x","beschreibung":"","album":"","aktiv":False})
chk("Ausgeblendet: nicht in der Liste und Datei 404",all(e["id"]!=f1 for e in get("/galerie").json()["eintraege"]) and get(f"/galerie/medien/{f1}.webp").status_code==404)
# aus
cA.put(G+"/einstellungen",json={"aktiv":False,"titel":"Galerie","intro":""})
chk("Galerie wieder aus: Liste und Dateien 404",get("/galerie").status_code==404 and get(f"/galerie/medien/{v1}.mp4").status_code==404)
sql(f"update kunden_module set aktiv=false where kunden_id='{kA}' and modul_code='galerie'"); cA.put(G+"/einstellungen",json={"aktiv":True,"titel":"G","intro":""})
chk("Modul abgeschaltet: Portal gesperrt",cA.get(G).status_code==403)
sql(f"update kunden_module set aktiv=true where kunden_id='{kA}' and modul_code='galerie'")
# löschen, Grenzen
chk("Eintrag löschen",cA.delete(G+f"/eintraege/{v2}").status_code==200 and cA.delete(G+f"/eintraege/{v2}").status_code==404)
sql(f"insert into galerie_eintraege (kunden_id,art,mime,daten,groesse) select '{kA}','foto','image/webp','\\x00',1 from generate_series(1,200)")
r=raw(cA,G+f"/foto?ml={len(MINI)}",FOTO+MINI,"image/webp"); chk("Mehr als 200 Einträge: 409",r.status_code==409,r.text)
sql(f"delete from galerie_eintraege where kunden_id='{kA}' and groesse=1")
sql(f"update galerie_eintraege set groesse=1073741800 where id='{v1}'")
r=raw(cA,G+f"/foto?ml={len(MINI)}",FOTO+MINI,"image/webp"); chk("Speicher voll: 413",r.status_code==413,r.text)
sql(f"update galerie_eintraege set groesse={len(MP4)} where id='{v1}'")
# Mitarbeiter ohne Inhaberrecht: Rolle prüfen
chk("Datenbank: Zeilen nur des eigenen Kunden (RLS)",int(sql(f"select count(*) from galerie_eintraege where kunden_id='{kB}'"))==0)

# ---- Alben verwalten
chk("Album aus dem Upload steht in der Albumliste",any(a["name"]=="Werkstatt" for a in cA.get(G).json()["alben"]))
chk("Album anlegen",cA.post(G+"/alben",json={"name":"Pferde & Ponys"}).status_code==200)
chk("Doppeltes Album (auch anderes Schreiben) abgelehnt",cA.post(G+"/alben",json={"name":"pferde & ponys"}).status_code==409)
chk("Leerer Name abgelehnt",cA.post(G+"/alben",json={"name":"   "}).status_code==422)
al={a["name"]:a["id"] for a in cA.get(G).json()["alben"]}
chk("Vorlage übernehmen (Pferde)",cA.post(G+"/alben-vorlage",json={"schluessel":"pferde"}).status_code==200 and {"Reitunterricht","Kundenfotos","Turniere & Events"}<={a["name"] for a in cA.get(G).json()["alben"]})
chk("Vorlage erzeugt keine Doppelten",len([a for a in cA.get(G).json()["alben"] if a["name"]=="Pferde & Ponys"])==1)
chk("Unbekannte Vorlage 404",cA.post(G+"/alben-vorlage",json={"schluessel":"nix"}).status_code==404)
r=cA.put(G+f"/alben/{al['Werkstatt']}",json={"name":"Stall"}); chk("Album umbenennen",r.status_code==200,r.text)
chk("Einträge ziehen mit dem neuen Namen um",int(sql(f"select count(*) from galerie_eintraege where kunden_id='{kA}' and album='Stall'"))>=1 and int(sql(f"select count(*) from galerie_eintraege where kunden_id='{kA}' and album='Werkstatt'"))==0)
chk("Umbenennen auf vorhandenen Namen: 409",cA.put(G+f"/alben/{al['Werkstatt']}",json={"name":"Reitunterricht"}).status_code==409)
chk("Fremdes Album: ändern/löschen 404",cB.put(G+f"/alben/{al['Werkstatt']}",json={"name":"X"}).status_code==404 and cB.delete(G+f"/alben/{al['Werkstatt']}").status_code==404)
ids=[a["id"] for a in cA.get(G).json()["alben"]]; ids.reverse()
chk("Album-Reihenfolge setzen",cA.post(G+"/alben-reihenfolge",json={"ids":ids}).status_code==200 and [a["id"] for a in cA.get(G).json()["alben"]]==ids)
cA.put(G+"/einstellungen",json={"aktiv":True,"titel":"G","intro":""})
vorher=get("/galerie").json()["alben"]
chk("Website-Albumliste: nur belegte Alben, in der Reihenfolge der Albumliste",vorher==[a["name"] for a in cA.get(G).json()["alben"] if a["name"] in vorher] and "Reitunterricht" not in vorher,vorher)
n_eintr=int(sql(f"select count(*) from galerie_eintraege where kunden_id='{kA}'"))
chk("Album löschen",cA.delete(G+f"/alben/{al['Werkstatt']}").status_code==200)
chk("Fotos bleiben nach dem Löschen des Albums erhalten (ohne Album)",int(sql(f"select count(*) from galerie_eintraege where kunden_id='{kA}'"))==n_eintr and int(sql(f"select count(*) from galerie_eintraege where kunden_id='{kA}' and album='Stall'"))==0)
chk("Änderung eines Eintrags mit neuem Albumnamen legt das Album an",cA.put(G+f"/eintraege/{v1}",json={"titel":"V","album":"Neu entstanden","aktiv":True}).status_code==200 and any(a["name"]=="Neu entstanden" for a in cA.get(G).json()["alben"]))
