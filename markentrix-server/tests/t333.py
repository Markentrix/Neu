"""Katalog Meta Ads und Druckwerbung: Produkte ohne Preis/Versprechen, Abläufe je Leistung, Freigabe je Leistung."""
import httpx, time, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time())+3330)
kid=a.post("/api/admin/kunden",json={"firma":f"E333 {sfx}","email":f"e333{sfx}@kunde-extern.de"}).json()["id"]; P=f"/api/admin/kunden/{kid}"
chk("Produkte im Katalog: nur auf Anfrage, ohne Preis, ohne Mindestlaufzeit",sql("select string_agg(code||':'||nur_auf_anfrage||':'||coalesce(laufzeit_monate::text,'-'),',' order by code) from produkte where code in ('META_ADS','DRUCKWERBUNG')")=="DRUCKWERBUNG:true:-,META_ADS:true:-" and sql("select count(*) from produkt_preise where produkt_code in ('META_ADS','DRUCKWERBUNG')")=="0")
def buchen(code,status='in_einrichtung'):
    r=a.post(P+"/buchungen",json={"produkt_code":code})
    b=sql(f"select id from buchungen where kunden_id='{kid}' and produkt_code='{code}' order by erstellt_am desc limit 1")
    if b:
        sql(f"update buchungen set status='{status}' where id='{b}'")
        a.post(f"{P}/buchungen/{b}/umfang/uebernehmen"); a.put(f"{P}/buchungen/{b}/umfang",json={"umfang":"x","grenzen":"y","zuarbeit":"z","zusagen":"w"}); a.post(f"{P}/buchungen/{b}/umfang/bestaetigen"); a.post(f"{P}/buchungen/{b}/aufgaben-erzeugen")
    return b,r
def tasks(b): return sql(f"select string_agg(vorlage_schluessel,',' order by erstellt_am) from aufgaben where buchung_id='{b}'")
def tid(b,s): return sql(f"select id from aufgaben where buchung_id='{b}' and vorlage_schluessel='{s}' limit 1")
def erledigen(b,s,**kw): return a.patch(f"/api/admin/aufgaben/{tid(b,s)}",json={"status":"erledigt",**kw})
m,r=buchen("META_ADS"); t=tasks(m or "")
chk("Meta Ads buchbar (Buchung ohne Preis) mit eigener Aufgabenkette",bool(m) and all(x in t for x in ("meta_zugaenge","meta_ziel","meta_einrichtung","meta_freigabe","meta_start")) and "ads_" not in t and "druck_" not in t,(r.status_code,r.text[:200],t))
r=erledigen(m,"meta_ziel"); chk("Meta: Ziel vor Zugängen blockiert",r.status_code==409,r.text[:200])
for s in ("meta_zugaenge","meta_ziel","meta_einrichtung"): erledigen(m,s)
r=erledigen(m,"meta_freigabe"); chk("Meta: Freigabe-Aufgabe ohne Kundenfreigabe blockiert",r.status_code==409 and "Kundenfreigabe" in r.text,r.text[:200])
d,r=buchen("DRUCKWERBUNG"); t=tasks(d or "")
chk("Druckwerbung buchbar mit eigener Aufgabenkette (ohne Ads/Meta-Aufgaben)",bool(d) and all(x in t for x in ("druck_vorgaben","druck_entwurf","druck_freigabe","druck_produktion")) and "meta_" not in t and "ads_" not in t,(r.status_code,r.text[:200],t))
r=erledigen(d,"druck_produktion"); chk("Druck: Produktion ohne Druckfreigabe blockiert",r.status_code==409,r.text[:200])
chk("Auftragsakte beider Leistungen abrufbar",a.get(P+"/auftragsakte").status_code==200)
# Social Start / Social Plus nach Website-Preisen
chk("Social Start 399 EUR, Social Plus 599 EUR netto monatlich, keine erfundene Laufzeit",sql("select string_agg(produkt_code||':'||monatlich_cent,',' order by produkt_code) from produkt_preise where produkt_code in ('SOCIAL_START','SOCIAL_PLUS')")=="SOCIAL_PLUS:59900,SOCIAL_START:39900" and sql("select count(*) from produkte where code in ('SOCIAL_START','SOCIAL_PLUS') and laufzeit_monate is not null")=="0")
chk("Katalog-Preis SOCIAL_MEDIA unverändert (749 EUR)",sql("select monatlich_cent from produkt_preise where produkt_code='SOCIAL_MEDIA' order by gueltig_ab desc limit 1")=="74900")
s1,_=buchen("SOCIAL_START","aktiv"); s2,_=buchen("SOCIAL_PLUS","aktiv"); t1=tasks(s1 or ""); t2=tasks(s2 or "")
chk("Social Start und Plus: eigene Aufgabenketten, nicht vermischt",bool(s1) and bool(s2) and "socialstart_plan" in t1 and "socialplus_" not in t1 and "socialplus_plan" in t2 and "socialstart_" not in t2 and "ads_" not in t1,(t1,t2))
r=erledigen(s1,"socialstart_inhalte"); chk("Social Start: Beiträge vor Redaktionsplan blockiert",r.status_code==409,r.text[:200])
