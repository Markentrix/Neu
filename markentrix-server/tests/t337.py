"""Nachprüfung 2, Befund 9: Migrationen 240-246 laufen erneut ohne Fehler (idempotent), ändern keine bestehenden Preise/Buchungen; Katalogeinträge auf Anfrage haben keine Preise."""
import subprocess, glob, os, re
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:500])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def stand(): return (sql("select count(*), coalesce(sum(coalesce(monatlich_cent,0)+coalesce(einrichtung_cent,0)+coalesce(projekt_cent,0)),0), coalesce(sum(extract(epoch from gueltig_ab)::bigint),0) from produkt_preise"),
                     sql("select count(*), md5(string_agg(id::text||status||coalesce(produkt_code,''),',' order by id::text)) from buchungen"),
                     sql("select count(*) from aufgaben"), sql("select count(*), md5(string_agg(id::text||status,',' order by id::text)) from kundenfreigaben"),
                     sql("select count(*) from shop_bestellungen"))
vorher=stand()
migs=sorted(glob.glob(os.path.dirname(os.path.abspath(__file__))+"/../db/2[4-9]*.sql")) or sorted(glob.glob("/home/claude/neu/markentrix-server/db/24*.sql"))
migs=[m for m in glob.glob("/home/claude/neu/markentrix-server/db/*.sql") if re.match(r"24[0-9]_",os.path.basename(m))]
chk("Migrationen 240 bis 246 vorhanden, lückenlos",sorted(os.path.basename(m)[:3] for m in migs)==[str(n) for n in range(240,247)],[os.path.basename(m) for m in migs])
for m in sorted(migs):
    r=subprocess.run(["su","postgres","-c",f"psql -q -h /var/tmp/pgtest -p 54329 markentrix -v ON_ERROR_STOP=1 -1 -f {m}"],capture_output=True,text=True)
    chk(f"Erneuter Lauf {os.path.basename(m)} ohne Fehler (idempotent, in einer Transaktion)",r.returncode==0,"\n".join(l for l in r.stderr.splitlines() if "NOTICE" not in l))
nachher=stand()
chk("Erneuter Lauf ändert weder Preise noch Buchungen, Aufgaben, Freigaben oder Bestellungen",vorher==nachher,(vorher,nachher))
# Katalog: Meta Ads / Druckwerbung
for code in ("META_ADS","DRUCKWERBUNG"):
    z=sql(f"select nur_auf_anfrage||'|'||einzeln_buchbar||'|'||coalesce(laufzeit_monate::text,'-')||'|'||(select count(*) from produkt_preise where produkt_code='{code}') from produkte where code='{code}'")
    chk(f"{code}: nur auf Anfrage, nicht einzeln buchbar, ohne Laufzeit und ohne Preis (Preise und Umfang entscheidet der Betreiber)",z=="true|false|-|0",z)
# Social-Pakete: Preise wie auf der Website (netto monatlich), bestehende SOCIAL_MEDIA unverändert
p=sql("select produkt_code||'='||monatlich_cent from produkt_preise where produkt_code in ('SOCIAL_START','SOCIAL_PLUS','SOCIAL_MEDIA') order by produkt_code, gueltig_ab")
chk("Social Start 399 und Plus 599 (netto), SOCIAL_MEDIA für Bestand unverändert 749",p=="SOCIAL_MEDIA=74900\nSOCIAL_PLUS=59900\nSOCIAL_START=39900",p)
# Rückfüllung der Periode widerspricht keiner Aufgabe
chk("Periode stimmt mit dem Schlüssel überein (laufende Aufgaben)",sql("select count(*) from aufgaben where auto_schluessel ~ '^lv:.*:[0-9]{4}-[0-9]{2}$' and art_laufend_check() is not null") in ("","0") if False else sql("select count(*) from aufgaben where auto_schluessel ~ ':[0-9]{4}-[0-9]{2}$' and auto_schluessel like 'lv:%' and periode is distinct from substring(auto_schluessel from ':([0-9]{4}-[0-9]{2})$')")=="0")
