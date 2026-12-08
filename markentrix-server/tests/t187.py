"""Fragebogen für neue Vertriebler (Setter/Closer-Vorschlag, Bestätigung durch den Admin) und Einführung."""
import httpx, time, subprocess, os, sys
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import routes_eignung as eignung
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+1870)
a=httpx.Client(base_url=B,headers=H,timeout=90); a.post("/api/login",json={"email":"chef@test.de","password":PW})
def neu(name):
    p=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} {sfx}","email":f"{name.lower()}{sfx}@v.de","status":"aktiv"}).json(); pid=p["id"]
    l=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":f"{name.lower()}{sfx}@v.de","per_mail":False}).json()["einladungslink"].replace(B,"")
    httpx.post(B+"/api/einladung",headers=H,json={"token":l.split("token=")[1],"password":name+"Passwort123456"})
    c=httpx.Client(base_url=B,headers=H,timeout=90); c.post("/api/login",json={"email":f"{name.lower()}{sfx}@v.de","password":name+"Passwort123456"}); c.post("/api/vertrieb/verpflichtung",json={"name":"Test Person","akzeptiert":True}); return pid,c
def antworten(profil,neigung="setter",wunsch="offen",ns=None):
    """profil: Achse -> 'gut' oder 'schlecht'. gut = beste Antwort, schlecht = Antwort mit 0 Punkten. neigung: Rolle, die alle Entweder-oder-Fragen bekommt (ns: erste ns Fragen setter, Rest closer)."""
    out={eignung.WUNSCH["id"]:wunsch}
    for i,n in enumerate(eignung.NEIGUNG):
        r=neigung if ns is None else ("setter" if i<ns else "closer")
        out[n["id"]]=next(o[0] for o in n["optionen"] if o[2]==r)
    for f in eignung.FRAGEN:
        gut=profil.get(f["achse"])=="gut"
        out[f["id"]]=max(f["optionen"],key=lambda o:o[2])[0] if gut else min(f["optionen"],key=lambda o:o[2])[0]
    return out
P1,c1=neu("Anna"); P2,c2=neu("Boris"); P3,c3=neu("Carla"); P4,c4=neu("Dora")
e=c1.get("/api/vertrieb/eignung").json()
chk("Neuer Vertriebler muss den Fragebogen ausfüllen, 21 Fragen in 3 Teilen",e["erforderlich"] and not e["abgegeben"] and len(e["fragen"])==eignung.ANZAHL==21,e)
chk("Keine Punkte oder richtigen Antworten im Fragebogen für den Kandidaten","punkte" not in str(e) and "achse" not in str(e) and "'rolle'" not in str(e) and [f["teil"] for f in e["fragen"]]==sorted(f["teil"] for f in e["fragen"]) and len(e["intro"])==2)
chk("Antwortreihenfolge ist je Person fest, aber nicht bei allen gleich",c1.get("/api/vertrieb/eignung").json()["fragen"]==e["fragen"] and c2.get("/api/vertrieb/eignung").json()["fragen"]!=e["fragen"])
chk("Checkliste enthält Fragebogen und Einführung",{"eignung","einfuehrung"}<={x["code"] for x in c1.get("/api/vertrieb/einarbeitung").json()["punkte"]})
chk("Unvollständige Antworten werden abgelehnt",c1.post("/api/vertrieb/eignung",json={"antworten":{"s1":"a"}}).status_code==400 and c1.post("/api/vertrieb/eignung",json={"antworten":{**antworten({"setter":"gut"}),"s1":"z"}}).status_code==400 and c1.post("/api/vertrieb/eignung",json={"antworten":{k:v for k,v in antworten({"setter":"gut"}).items() if k!="w1"}}).status_code==400)
def vor(pid): return sql(f"select vorschlag||'|'||setter_punkte||'|'||closer_punkte||'|'||grundlagen_punkte from vertrieb_eignung where partner_id='{pid}'")
chk("Gute Setter-Antworten, schwache Closer-Antworten ergeben Setter",c1.post("/api/vertrieb/eignung",json={"antworten":{**antworten({"setter":"gut","grundlagen":"gut","closer":"schlecht"})}}).status_code==200 and vor(P1)=="setter|12|0|6",vor(P1))
chk("Gute Closer-Antworten, schwache Setter-Antworten ergeben Closer",c2.post("/api/vertrieb/eignung",json={"antworten":antworten({"closer":"gut","grundlagen":"gut","setter":"schlecht"},neigung="closer")}).status_code==200 and vor(P2)=="closer|0|12|6",vor(P2))
chk("Alles gut ergibt beides",c3.post("/api/vertrieb/eignung",json={"antworten":antworten({"setter":"gut","closer":"gut","grundlagen":"gut"},ns=2)}).status_code==200 and vor(P3)=="beides|12|12|6",vor(P3))
chk("Schwache Grundlagen ergeben Einarbeitung, auch bei guten Fachfragen",c4.post("/api/vertrieb/eignung",json={"antworten":antworten({"setter":"gut","closer":"gut","grundlagen":"schlecht"})}).status_code==200 and vor(P4).startswith("einarbeiten|"),vor(P4))
chk("Zweites Abschicken wird abgelehnt (409)",c1.post("/api/vertrieb/eignung",json={"antworten":antworten({"setter":"gut"})}).status_code==409)
chk("Kandidat sieht nach dem Abschicken weder Fragen noch Ergebnis","fragen" in c1.get("/api/vertrieb/eignung").json() and c1.get("/api/vertrieb/eignung").json()["fragen"]==[] and "setter" not in str(c1.get("/api/vertrieb/eignung").json()))
chk("Aufgabe für den Admin angelegt",sql(f"select count(*) from aufgaben where auto_schluessel='eignung-{P2}'")=="1")
ad=a.get(f"/api/admin/vertrieb/partner/{P2}/eignung").json()
chk("Admin sieht Vorschlag, Punkte und Einzelantworten",ad["vorschlag"]=="closer" and ad["closer"]==12 and len(ad["antworten"])==15 and len(ad["neigung"])==5 and ad["max"]["setter"]==12 and ad["sicherheit"]=="eindeutig" and "Closer 12/12" in ad["begruendung"],ad)
chk("Vor der Bestätigung bleibt die Rolle wie angelegt",sql(f"select unterrolle from vertriebspartner where id='{P2}'")=="beides")
chk("Admin bestätigt Closer",a.post(f"/api/admin/vertrieb/partner/{P2}/eignung/bestaetigen",json={"rolle":"closer"}).status_code==200 and sql(f"select unterrolle||'|'||bestaetigt_rolle from vertriebspartner v join vertrieb_eignung e on e.partner_id=v.id where v.id='{P2}'")=="closer|closer")
chk("Ungültige Rolle abgelehnt",a.post(f"/api/admin/vertrieb/partner/{P2}/eignung/bestaetigen",json={"rolle":"chef"}).status_code==400)
chk("Vertriebsleiter bleibt Leiter",(a.patch(f"/api/admin/vertrieb/partner/{P3}",json={"unterrolle":"leiter"}).status_code==200) and a.post(f"/api/admin/vertrieb/partner/{P3}/eignung/bestaetigen",json={"rolle":"setter"}).status_code==409)
chk("Vertriebler selbst darf die Admin-Routen nicht nutzen",c1.post(f"/api/admin/vertrieb/partner/{P2}/eignung/bestaetigen",json={"rolle":"setter"}).status_code in (401,403) and c1.get(f"/api/admin/vertrieb/partner/{P2}/eignung").status_code in (401,403))
chk("Zurücksetzen erlaubt erneutes Ausfüllen",a.post(f"/api/admin/vertrieb/partner/{P4}/eignung/zuruecksetzen").status_code==200 and c4.get("/api/vertrieb/eignung").json()["fragen"]!=[])
# Einführung
ei=c2.get("/api/vertrieb/einfuehrung").json()
chk("Einführung zeigt nur die bestätigte Rolle (Closer)",[r["id"] for r in ei["rollen"]]==["closer"] and len(ei["ablauf"])>=4 and len(ei["regeln"])==5 and len(ei["quiz"])==3 and "'richtig'" not in str(ei),ei["rollen"])
chk("Ohne bestätigte Rolle werden beide Aufgaben gezeigt",[r["id"] for r in c1.get("/api/vertrieb/einfuehrung").json()["rollen"]]==["setter","closer"])
RG=[r["id"] for r in ei["regeln"]]; Q={q["id"]:"a" for q in eignung.QUIZ}
chk("Einführung ohne alle Regeln abgelehnt",c2.post("/api/vertrieb/einfuehrung",json={"regeln":RG[:2],"quiz":Q}).status_code==400)
r=c2.post("/api/vertrieb/einfuehrung",json={"regeln":RG,"quiz":{**Q,"q1":"b"}}); chk("Falsche Verständnisantwort abgelehnt, ohne die richtige zu verraten",r.status_code==400 and "1 von 3" in r.text and "richtig" not in r.text.lower().replace("richtig:",""),r.text)
chk("Einführung abgeschlossen",c2.post("/api/vertrieb/einfuehrung",json={"regeln":RG,"quiz":Q}).status_code==200 and c2.get("/api/vertrieb/einfuehrung").json()["fertig"])
chk("Checkliste zeigt beide Schritte erledigt",all(x["erledigt"] for x in c2.get("/api/vertrieb/einarbeitung").json()["punkte"] if x["code"] in ("eignung","einfuehrung")))
# Vorhandene Vertriebler unberührt
sql(f"update vertriebspartner set eignung_erforderlich=false where id='{P1}'")
chk("Vertriebler ohne Fragebogenpflicht bekommen keine zusätzlichen Schritte",not ({"eignung","einfuehrung"}&{x["code"] for x in c1.get("/api/vertrieb/einarbeitung").json()["punkte"]}))
for p in (P1,P2,P3,P4): a.patch(f"/api/admin/vertrieb/partner/{p}",json={"status":"beendet"})

# Differenzierung: Auswertung direkt prüfen (ohne Datenbank)
def P(s,c,g,ns): return {"setter":s,"closer":c,"grundlagen":g,"neigung_setter":ns,"neigung_closer":5-ns}
V=lambda s,c,g,ns,w="offen": eignung.vorschlag(P(s,c,g,ns),w)
chk("Beide stark, Neigung klar Setter: Setter, eindeutig",V(12,12,6,5)["vorschlag"]=="setter" and V(12,12,6,5)["sicherheit"]=="eindeutig",V(12,12,6,5))
chk("Beide stark, Neigung klar Closer: Closer, eindeutig",V(12,12,6,0)["vorschlag"]=="closer" and V(12,12,6,0)["sicherheit"]=="eindeutig")
chk("Beide sehr stark und ausgewogen: beides, knapp",V(11,11,6,2)["vorschlag"]=="beides" and V(11,11,6,3)["sicherheit"]=="knapp")
chk("Nur Setter sicher, Neigung passt: Setter eindeutig",V(10,5,5,4)["vorschlag"]=="setter" and V(10,5,5,4)["sicherheit"]=="eindeutig")
chk("Nur Closer sicher, Neigung eher Setter: Closer, knapp, mit Hinweis",V(5,10,5,4)["vorschlag"]=="closer" and V(5,10,5,4)["sicherheit"]=="knapp" and "Neigung" in V(5,10,5,4)["begruendung"])
chk("Kein Bereich sicher (je 6 bis 7): Rolle nach Neigung, knapp, mit Begleitung",V(7,6,5,1)["vorschlag"]=="closer" and V(7,6,5,1)["sicherheit"]=="knapp" and "Begleitung" in V(7,6,5,1)["begruendung"])
chk("Beide unter 6: einarbeiten",V(5,5,6,3)["vorschlag"]=="einarbeiten" and V(12,12,3,3)["vorschlag"]=="einarbeiten")
chk("Wunsch entscheidet bei Gleichstand",V(9,9,6,2,"closer")["vorschlag"]=="closer" and V(9,9,6,2,"setter")["vorschlag"]=="setter")
lang=sum(1 for f in eignung.FRAGEN if max(f["optionen"],key=lambda o:o[2]) is max(f["optionen"],key=lambda o:len(o[1])))
chk("Die beste Antwort ist nicht (fast) immer die längste",lang<=len(eignung.FRAGEN)//2,lang)
chk("Jede Frage hat genau eine beste Antwort mit 2 Punkten",all(sorted(o[2] for o in f["optionen"]).count(2)==1 for f in eignung.FRAGEN))
