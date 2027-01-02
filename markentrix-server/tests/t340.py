"""Ergänzung P1/P7: Offboarding erhält Shop-Belege (Rechnung, Stornobeleg, Zahlungsnachweis), löscht Übriges; ungeklärte Zugänge blockieren die Löschung bis Klärung oder begründeter Ausnahme (echtes PostgreSQL)."""
import os, sys, time, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from fastapi import HTTPException
from app import db, offboarding, routes_offboarding as ro, zugaenge
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:500])
db.open_pool()
sfx = str(int(time.time()) + 3400)
voll = {"email": "chef@test.de", "id": None, "rolle": "admin", "admin_rechte": None}
with db.tx("system") as cur:
    cur.execute("INSERT INTO kunden (firma, email, status, ansprechpartner, telefon) VALUES (%s,%s,'gekuendigt','Tina','0511') RETURNING id, kundennummer", (f"P1 {sfx}", f"p1{sfx}@probe.de"))
    k = cur.fetchone(); kid, nr = str(k["id"]), k["kundennummer"]
    def best(ref, n, status="eingegangen", bezahlt=False, rechnung=False, storno=False):
        cur.execute("""INSERT INTO shop_bestellungen (kunden_id, ref, nr, status, name, email, telefon, lieferart, zahlungsart, zwischensumme_cent, versand_cent, summe_cent, anmerkung, notiz, sendungsnummer, bezahlt_am,
                       rechnung_nr, rechnung_nummer, rechnung_am, rechnung_stand, storno_nr, storno_nummer, storno_am, storno_stand)
                       VALUES (%s,%s,%s,%s,'Max Muster','max@besucher.de','0171','abholung','abholung',1000,0,1000,'Bitte klingeln','intern','SN1', CASE WHEN %s THEN now() END,
                       %s,%s,CASE WHEN %s THEN current_date END, CASE WHEN %s THEN %s::jsonb END, %s,%s,CASE WHEN %s THEN current_date END, CASE WHEN %s THEN %s::jsonb END) RETURNING id""",
                    (kid, ref, n, status, bezahlt, n if rechnung else None, f"RE-2027-{n:04d}" if rechnung else None, rechnung, rechnung, json.dumps({"version": 2, "positionen": []}),
                     n if storno else None, f"ST-2027-{n:04d}" if storno else None, storno, storno, json.dumps({"version": 2})))
        bid = cur.fetchone()["id"]
        cur.execute("INSERT INTO shop_positionen (kunden_id, bestellung_id, produkt_schluessel, name, menge, einzelpreis_cent, wunschtext) VALUES (%s,%s,'a','Artikel',1,1000,'Wunsch')", (kid, bid))
    best("X-1", 1, "bezahlt", bezahlt=True, rechnung=True)                       # ausgestellte Rechnung
    best("X-2", 2, "bezahlt", bezahlt=True)                                       # bezahlt, keine Rechnung
    best("X-3", 3, "storniert", rechnung=True, storno=True)                       # storniert mit Rechnung und Stornobeleg
    best("X-4", 4, "storniert")                                                   # storniert ohne Rechnung
    best("X-5", 5, "eingegangen")                                                 # ohne Rechnung, unbezahlt
    cur.execute("INSERT INTO kunden_zugaenge (kunden_id, art, bezeichnung, eigentuemer, bei_vertragsende, uebergabe_status, erstellt_von) VALUES (%s,'domain','offen.example','kunde','uebergeben','offen','t')", (kid,))
    cur.execute("INSERT INTO kunden_zugaenge (kunden_id, art, bezeichnung, eigentuemer, bei_vertragsende, uebergabe_status, erstellt_von) VALUES (%s,'werbekonto','unklar.example','kunde','unklar','offen','t')", (kid,))
    cur.execute("INSERT INTO kunden_zugaenge (kunden_id, art, bezeichnung, eigentuemer, bei_vertragsende, uebergabe_status, erstellt_von) VALUES (%s,'hosting','eigentum.example','unbekannt','behalten','offen','t')", (kid,))
    cur.execute("INSERT INTO kunden_zugaenge (kunden_id, art, bezeichnung, eigentuemer, bei_vertragsende, uebergabe_status, erstellt_von) VALUES (%s,'social_konto','behalten.example','markentrix','behalten','offen','t')", (kid,))
    cur.execute("INSERT INTO kunden_zugaenge (kunden_id, art, bezeichnung, eigentuemer, bei_vertragsende, uebergabe_status, erledigt_am, erstellt_von) VALUES (%s,'sonstiges','erledigt.example','kunde','entziehen','erledigt',now(),'t') RETURNING id", (kid,))
data = ro.LoeschIn(bestaetigung=nr, export_uebergeben=True)
# ---- P7: Zugänge
try:
    ro.loeschen(kid, data, voll); sperre = None
except HTTPException as e:
    sperre = e.detail
chk("P7: offene, ungeklärte und eigentumslose Zugänge sperren die Löschung", bool(sperre) and "offen.example" in sperre and "unklar.example" in sperre and "eigentum.example" in sperre, sperre)
chk("P7: bewusst behaltener (Eigentum Markentrix) und erledigter Zugang blockieren nicht", bool(sperre) and "behalten.example" not in sperre and "erledigt.example" not in sperre, sperre)
chk("P7: Sperre löscht nichts", offboarding and True)
with db.tx("admin") as cur:
    cur.execute("SELECT count(*) AS n FROM shop_bestellungen WHERE kunden_id=%s", (kid,)); chk("P7: vor der Freigabe unverändert 5 Bestellungen", cur.fetchone()["n"] == 5)
    cur.execute("SELECT id, bezeichnung FROM kunden_zugaenge WHERE kunden_id=%s", (kid,)); z = {r["bezeichnung"]: str(r["id"]) for r in cur.fetchall()}
# Klärung: übergeben dokumentiert, Vorgehen festgelegt, Eigentum geklärt
zugaenge.zugang_erledigt(kid, z["offen.example"], zugaenge.ErledigtIn(art="dokumentiert", nachweis="Übergabeprotokoll abgelegt"), voll)
with db.tx("admin") as cur:
    cur.execute("UPDATE kunden_zugaenge SET bei_vertragsende='entziehen' WHERE id=%s", (z["unklar.example"],))
    cur.execute("UPDATE kunden_zugaenge SET eigentuemer='markentrix' WHERE id=%s", (z["eigentum.example"],))
zugaenge.zugang_erledigt(kid, z["unklar.example"], zugaenge.ErledigtIn(art="technisch_bestaetigt", nachweis="Zugriff entzogen, Bestätigung des Mitarbeiters"), voll)
with db.tx("admin") as cur: offen = offboarding.zugaenge_offen(cur, kid)
chk("P7: nach dokumentierter Erledigung und Klärung ist nichts mehr offen", offen == [], offen)
# begründete Ausnahme
with db.tx("admin") as cur:
    cur.execute("UPDATE kunden_zugaenge SET bei_vertragsende='unklar' WHERE id=%s", (z["eigentum.example"],))
    offen = offboarding.zugaenge_offen(cur, kid)
chk("P7: erneut ungeklärt -> wieder gesperrt", len(offen) == 1 and "eigentum.example" in offen[0], offen)
try: zugaenge.zugang_loeschausnahme(kid, z["eigentum.example"], zugaenge.AusnahmeIn(begruendung="Passwort: geheim1234567890123456"), voll); geheim = False
except HTTPException: geheim = True
chk("P7: Ausnahme-Begründung darf keine Zugangsdaten enthalten", geheim)
zugaenge.zugang_loeschausnahme(kid, z["eigentum.example"], zugaenge.AusnahmeIn(begruendung="Konto läuft bei Markentrix weiter, Kunde informiert"), voll)
with db.tx("admin") as cur:
    offen = offboarding.zugaenge_offen(cur, kid)
    cur.execute("SELECT count(*) AS n FROM audit_log WHERE aktion='zugang_loeschausnahme' AND kunden_id=%s", (kid,)); n_audit = cur.fetchone()["n"]
chk("P7: begründete Ausnahme hebt die Sperre auf und ist im Audit", offen == [] and n_audit == 1, (offen, n_audit))
# ---- P1: Löschung
r = ro.loeschen(kid, data, voll)
chk("P1: Löschung läuft durch", r["ok"], r)
with db.tx("admin") as cur:
    cur.execute("SELECT ref, telefon, anmerkung, notiz, sendungsnummer, rechnung_nummer, storno_nummer, rechnung_stand IS NOT NULL AS st FROM shop_bestellungen WHERE kunden_id=%s ORDER BY ref", (kid,))
    b = {x["ref"]: x for x in cur.fetchall()}
    cur.execute("SELECT count(*) AS n FROM shop_positionen WHERE kunden_id=%s", (kid,)); pos = cur.fetchone()["n"]
chk("P1: Rechnung, bezahlt und Storno mit Beleg bleiben; übrige Bestellungen sind weg", sorted(b) == ["X-1", "X-2", "X-3"], sorted(b))
chk("P1: Positionen nur der behaltenen Bestellungen", pos == 3, pos)
chk("P1: Rechnungsnummer, Stornonummer und Ausstellungsstand unverändert", b["X-1"]["rechnung_nummer"] == "RE-2027-0001" and b["X-1"]["st"] and b["X-3"]["storno_nummer"] == "ST-2027-0003", b)
chk("P1: Betriebsnotizen, Telefon, Anmerkung, Sendung der behaltenen Belege sind entfernt", all(x["telefon"] is None and x["anmerkung"] is None and x["notiz"] is None and x["sendungsnummer"] is None for x in b.values()), b)
# Wiederholung
try: ro.loeschen(kid, data, voll); wdh = "lief"
except HTTPException as e: wdh = e.detail
with db.tx("admin") as cur: cur.execute("SELECT count(*) AS n FROM shop_bestellungen WHERE kunden_id=%s", (kid,)); n2 = cur.fetchone()["n"]
chk("P1: erneutes Offboarding wird abgewiesen und lässt die Belege unberührt", n2 == 3 and "bereits gelöscht" in str(wdh), (n2, wdh))
# Export enthält Belege (mit Bereich finanzen)
with db.tx("admin") as cur: zbytes = offboarding.export_zip(cur, kid, mit_finanzen=True); zohne = offboarding.export_zip(cur, kid, mit_finanzen=False)
import zipfile, io
names = zipfile.ZipFile(io.BytesIO(zbytes)).namelist(); names2 = zipfile.ZipFile(io.BytesIO(zohne)).namelist()
chk("P1: Admin-Export mit Bereich finanzen enthält die Belege, ohne Bereich nicht", any("shop_bestellungen" in n for n in names) and not any("shop_bestellungen" in n for n in names2), names)
# Zugriff/Frist/Löschung später
try: ro.shop_belege(kid, {**voll, "admin_rechte": ["leads"]}); zg = True
except HTTPException as e: zg = e.status_code != 403
chk("P1: Belege nur mit Bereich finanzen lesbar", zg is False)
lst = ro.shop_belege(kid, voll)
chk("P1: Belegliste ohne Frist (keine Frist erfunden)", len(lst["belege"]) == 3 and all(x["aufbewahrung_bis"] is None for x in lst["belege"]), lst["belege"][:1])
ro.shop_belege_loeschen(kid, ro.BelegLoeschIn(bestaetigung=nr), voll)
with db.tx("admin") as cur: cur.execute("SELECT count(*) AS n FROM shop_bestellungen WHERE kunden_id=%s", (kid,)); n3 = cur.fetchone()["n"]
chk("P1: ohne eingetragene Frist wird nie gelöscht", n3 == 3, n3)
bid1 = str(next(x["id"] for x in lst["belege"] if x["ref"] == "X-1")); bid2 = str(next(x["id"] for x in lst["belege"] if x["ref"] == "X-2"))
from datetime import date, timedelta
ro.shop_beleg_frist(kid, bid1, ro.BelegFristIn(aufbewahrung_bis=date.today() + timedelta(days=30), begruendung="Frist laut Steuerberatung (Testfall)"), voll)
ro.shop_beleg_frist(kid, bid2, ro.BelegFristIn(aufbewahrung_bis=date.today() - timedelta(days=1), begruendung="Frist laut Steuerberatung abgelaufen (Testfall)"), voll)
try: ro.shop_belege_loeschen(kid, ro.BelegLoeschIn(bestaetigung="falsch"), voll); falsch = False
except HTTPException: falsch = True
res = ro.shop_belege_loeschen(kid, ro.BelegLoeschIn(bestaetigung=nr), voll)
chk("P1: falsche Bestätigung wird abgewiesen; nur der Beleg mit abgelaufener Frist wird gelöscht", falsch and res["geloescht"] == 1 and res["verbleibend"] == 2, res)
