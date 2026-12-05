"""Mittelstand-Felder: Import erkennt die neuen Spalten, alte Dateien laufen weiter, Filter, Sortierung, Detail, Anruf-Modus „Mittelstand zuerst“."""
import httpx, time, subprocess, io, base64, csv, json
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+1840)
a=httpx.Client(base_url=B,headers=H,timeout=90); a.post("/api/login",json={"email":"chef@test.de","password":PW})
def csvd(zeilen):
    b=io.StringIO(); w=csv.writer(b,delimiter=";"); [w.writerow(z) for z in zeilen]
    return "data:text/csv;base64,"+base64.b64encode(b.getvalue().encode("utf-8-sig")).decode()
def imp(d,name,**kw): return a.post("/api/admin/leads/import",json={"datei_base64":d,"datei_name":name,**kw})
KOPF=["Firma","Telefon","Ort","Prio","Rechtsform","Standorte","Mitarbeiter","Stellenanzeigen","Größenwert","Größenklasse","Google-Bewertungen","Bewertung"]
neu=csvd([KOPF,
  [f"TEST Gross {sfx} GmbH",f"0511 91{sfx[-5:]}1","Hannover","A","GmbH","4","120","ja","11","Mittelstand wahrscheinlich","340","4,6"],
  [f"TEST Mitte {sfx} GmbH",f"0511 91{sfx[-5:]}2","Celle","A","GmbH & Co. KG","2","35","","7","prüfen","80","4,2"],
  [f"TEST Klein {sfx}",f"0511 91{sfx[-5:]}3","Celle","A","","1","","","2","eher klein","12","4,9"],
  [f"TEST Ohne {sfx}",f"0511 91{sfx[-5:]}4","Celle","A","","","","","","","",""],
  [f"TEST Kaputt {sfx}",f"0511 91{sfx[-5:]}5","Celle","B","","viele","ca. 50","vielleicht","99","irgendwas","x",""]])
r=imp(neu,"mittelstand.csv",nur_pruefen=True); j=r.json(); chk("Vorschau läuft (nichts importiert)",r.status_code==200 and j["importiert"] is False,r.text)
erk=j["blaetter"][0]["erkannt"]
chk("Erkannte Spalten",all(k in erk for k in ("rechtsform","standorte","mitarbeiter","stellenanzeigen","groessenwert","groessenklasse","google_bewertungen")) and erk["groessenwert"]=="Größenwert" and erk["google_bewertungen"]=="Google-Bewertungen",erk)
chk("Vorschau legt nichts an",sql(f"select count(*) from leads where firma like 'TEST % {sfx}%'")=="0")
r=imp(neu,"mittelstand.csv",nur_pruefen=False,liste="TEST Mittelstand "+sfx); chk("Import",r.json()["neu"]==5,r.text)
def row(f): return sql(f"select coalesce(rechtsform,'-')||'|'||coalesce(standorte::text,'-')||'|'||coalesce(mitarbeiter::text,'-')||'|'||coalesce(stellenanzeigen::text,'-')||'|'||coalesce(groessenwert::text,'-')||'|'||coalesce(groessenklasse,'-')||'|'||coalesce(google_bewertungen::text,'-')||'|'||temperatur from leads where firma='{f}'")
chk("Werte Gross",row(f"TEST Gross {sfx} GmbH")=="GmbH|4|120|true|11|Mittelstand wahrscheinlich|340|heiss",row(f"TEST Gross {sfx} GmbH"))
chk("Werte Mitte (Stellenanzeigen leer = nicht bekannt)",row(f"TEST Mitte {sfx} GmbH")=="GmbH & Co. KG|2|35|-|7|prüfen|80|heiss",row(f"TEST Mitte {sfx} GmbH"))
chk("Alles leer = nicht bekannt",row(f"TEST Ohne {sfx}")=="-|-|-|-|-|-|-|heiss",row(f"TEST Ohne {sfx}"))
chk("Unlesbares bleibt leer, Größenwert 99 wird verworfen, Einstufung B bleibt warm",row(f"TEST Kaputt {sfx}")=="-|-|-|-|-|irgendwas|-|warm",row(f"TEST Kaputt {sfx}"))
chk("Prio/Einstufung und Sperrliste unverändert: Dublette wird übersprungen",imp(neu,"mittelstand.csv",nur_pruefen=False).json()["neu"]==0)
# alte Datei ohne neue Spalten
alt=csvd([["Firma","Telefon","Ort","Prio","Bewertung","Anzahl Bewertungen","Hinweis"],[f"TEST Alt {sfx}",f"0511 92{sfx[-5:]}1","Celle","B","4,5","57","alte Datei"]])
r=imp(alt,"alt.csv",nur_pruefen=False,liste="TEST Alt "+sfx); chk("Alte Datei ohne neue Spalten wird importiert",r.status_code==200 and r.json()["neu"]==1,r.text)
chk("Alte Datei: neue Felder leer (Anzahl Bewertungen füllt nur Google-Bewertungen), Notiz wie bisher",row(f"TEST Alt {sfx}")=="-|-|-|-|-|-|57|warm" and "Google-Bewertung 4,5 (57 Bewertungen)" in sql(f"select notiz from leads where firma='TEST Alt {sfx}'"),row(f"TEST Alt {sfx}"))
# Liste: Filter und Sortierung
L=lambda **p: [x["firma"] for x in a.get("/api/admin/leads",params={"liste":"TEST Mittelstand "+sfx,**p}).json()["leads"]]
liste_name=sql(f"select liste from leads where firma='TEST Gross {sfx} GmbH'")
L=lambda **p: [x["firma"] for x in a.get("/api/admin/leads",params={"liste":liste_name,**p}).json()["leads"]]
chk("Filter Mittelstand wahrscheinlich",L(groessenklasse="Mittelstand wahrscheinlich")==[f"TEST Gross {sfx} GmbH"],L(groessenklasse="Mittelstand wahrscheinlich"))
chk("Filter prüfen",L(groessenklasse="prüfen")==[f"TEST Mitte {sfx} GmbH"])
chk("Filter eher klein",L(groessenklasse="eher klein")==[f"TEST Klein {sfx}"])
chk("Filter ohne Größenangabe",set(L(groessenklasse="keine"))=={f"TEST Ohne {sfx}"})
s=L(sortierung="groessenwert"); chk("Sortierung nach Größenwert (hoch zuerst, ohne Wert zuletzt)",s[:3]==[f"TEST Gross {sfx} GmbH",f"TEST Mitte {sfx} GmbH",f"TEST Klein {sfx}"],s)
r=a.get("/api/admin/leads",params={"liste":liste_name,"sortierung":"groessenwert"}).json()["leads"][0]; chk("Liste liefert Größenwert und Mitarbeiter",r["groessenwert"]==11 and r["mitarbeiter"]==120,r)
lid=sql(f"select id from leads where firma='TEST Gross {sfx} GmbH'")
d=a.get(f"/api/admin/leads/{lid}").json(); l=d.get("lead",d); chk("Detail enthält Größenwert, Mitarbeiter, Klasse",l["groessenwert"]==11 and l["mitarbeiter"]==120 and l["groessenklasse"]=="Mittelstand wahrscheinlich",{k:l.get(k) for k in ("groessenwert","mitarbeiter")})
# Anruf-Modus: gleiche Vertriebler-Einschränkung über Liste nicht möglich -> alle heißen Test-Leads einem Vertriebler zuordnen
p=a.post("/api/admin/vertrieb/partner",json={"name":f"Mittelstand {sfx}","email":f"ms{sfx}@v.de","status":"aktiv"}).json()["id"]
sql(f"update leads set vertriebspartner_id='{p}', status='neu', letzter_kontakt_am=null, wiedervorlage_am=null where liste='{liste_name}'")
sql(f"update leads set temperatur='heiss' where liste='{liste_name}' and firma like 'TEST %' and firma not like 'TEST Gross%'")
sql(f"update leads set temperatur=null where firma='TEST Gross {sfx} GmbH'")   # Mittelstand-Lead ohne HOT-Einstufung
sql(f"update leads set erstellt_am=now()-interval '3 days' where firma='TEST Gross {sfx} GmbH'")   # normaler Modus würde die anderen vorziehen
n=a.get("/api/admin/anrufmodus/naechster",params={"modus":"mittelstand","vertriebler":p}).json(); chk("Anruf-Modus „Mittelstand zuerst“ liefert den Mittelstand-Lead auch ohne HOT-Einstufung",n["firma"]==f"TEST Gross {sfx} GmbH" and n["quelle"]=="mittelstand",n)
n2=a.get("/api/admin/anrufmodus/naechster",params={"modus":"mittelstand","vertriebler":p,"ausser":n["id"]}).json(); chk("Danach die übrigen heißen Leads nach Größenwert",n2["firma"] in (f"TEST Mitte {sfx} GmbH",f"TEST Klein {sfx}",f"TEST Ohne {sfx}",f"TEST Alt {sfx}") and n2["id"]!=n["id"],n2)
chk("Unbekannter Modus abgelehnt",a.get("/api/admin/anrufmodus/naechster",params={"modus":"quatsch"}).status_code==400)
# Aufräumen
for x in sql(f"select id from leads where firma like 'TEST %{sfx}%' or liste like '%TEST Alt {sfx}%'").split("\n"):
    if x: a.delete(f"/api/admin/leads/{x}")
chk("Test-Leads wieder entfernt",sql(f"select count(*) from leads where firma like 'TEST %{sfx}%'")=="0")
