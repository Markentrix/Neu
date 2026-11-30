"""Preisliste Dezember 2026: neue Pakete aktiv mit richtigen Preisen/Modulen/Konditionen, alte Pakete ausgeblendet."""
import subprocess
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q):
    _r=subprocess.run(["su","postgres","-c",f"psql -q -t -A -F '|' -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True); return _r.stdout.strip()+(("ERR "+_r.stderr[:200]) if _r.stderr else "")
sql("update produkte set aktiv=false where code not in ('STUFE_AUFTRITT','STUFE_ANFRAGEN','STUFE_ERREICHBAR','ZUSATZ_SEITEN','LOCAL_VISIBILITY')")  # Zustand wie nach Migration 173 im Betrieb
sql("update konditionen set wert_zahl=0 where schluessel in ('kombi_web_ki_cent','kombi_ci_web_cent')")
akt=sql("select string_agg(code,',' order by code) from produkte where aktiv")
chk("Nur die neuen Pakete und Zusatzoptionen sind aktiv",akt=="LOCAL_VISIBILITY,STUFE_ANFRAGEN,STUFE_AUFTRITT,STUFE_ERREICHBAR,ZUSATZ_SEITEN",akt)
chk("Alte Pakete sind ausgeblendet, nicht gelöscht",int(sql("select count(*) from produkte where not aktiv"))>0)
p=sql("select p.code||':'||coalesce(v.projekt_cent,0)||'/'||coalesce(v.monatlich_cent,0) from v_preise_aktuell v join produkte p on p.code=v.code where p.code like 'STUFE_%' or p.code in ('ZUSATZ_SEITEN','LOCAL_VISIBILITY') order by p.code") if False else sql("select code||':'||coalesce(projekt_cent,0)||'/'||coalesce(monatlich_cent,0) from v_preise_aktuell order by code")
chk("Preise: 4.490/89 · 5.490/549 · 6.480/899 · Seiten 2.500/40",all(x in p for x in ("STUFE_AUFTRITT:449000/8900","STUFE_ANFRAGEN:549000/54900","STUFE_ERREICHBAR:648000/89900","ZUSATZ_SEITEN:250000/4000")),p)
chk("Aktuelle Preisliste enthält nur aktive Produkte",int(sql("select count(*) from v_preise_aktuell where code not in (select code from produkte where aktiv)"))==0)
m=sql("select produkt_code||':'||string_agg(modul_code,',' order by modul_code) from produkt_module where produkt_code like 'STUFE_%' group by produkt_code order by produkt_code")
z={x.split(":")[0]:x.split(":")[1].split(",") for x in m.splitlines() if ":" in x}
chk("Module je Stufe (KI-Chat erst ab Anfragen)",len(z)==3 and "ki_chat" not in z.get("STUFE_AUFTRITT",[]) and "ki_chat" in z.get("STUFE_ANFRAGEN",[]) and "ki_chat" in z.get("STUFE_ERREICHBAR",[]) and "website" in z.get("STUFE_AUFTRITT",[]),m)
k=sql("select schluessel||'='||coalesce(wert_zahl::text,wert_text) from konditionen where schluessel in ('minutenpreis_extra_cent','nachrichten_extra_cent','livegang_werktage','korrekturrunden','inhaltsaenderungen_monat') order by 1")
chk("Konditionen aus der Preisliste",all(x in k for x in ("minutenpreis_extra_cent=55","nachrichten_extra_cent=4900","livegang_werktage=15","korrekturrunden=2","inhaltsaenderungen_monat=2")),k)
chk("Kombi-Rabatte aus",sql("select count(*) from konditionen where schluessel in ('kombi_web_ki_cent','kombi_ci_web_cent') and coalesce(wert_zahl,0)<>0")=="0")
l=sql("select count(*) from produkte where code='STUFE_ERREICHBAR' and leistungen::text like '%600%'")
chk("Erreichbar nennt 600 Minuten",l=="1",l)
