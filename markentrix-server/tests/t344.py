"""Abnahme-Szenarien B–E der Ergänzung (Leistung beginnt später, Leistung endet, Systemausfall, Kunde verlässt die Agentur) als zusammenhängender Ablauf (echtes PostgreSQL)."""
import os, sys, time, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from datetime import date, timedelta
from fastapi import HTTPException
from app import db, abo, abrechnungsklaerung as ak, auftragsumfang as au, offboarding, routes_offboarding as ro, einstellungen, zugaenge
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:500])
db.open_pool()
sfx = str(int(time.time()) + 3900)
voll = {"email": "chef@test.de", "id": None, "rolle": "admin", "admin_rechte": None, "name": "Chef"}
heute = au.heute_berlin(); m0 = heute.replace(day=1)
def mplus(d, n):
    m = d.month - 1 + n; return date(d.year + m // 12, m % 12 + 1, 1)
def _q(q, par=()):
    with db.tx("system") as c:
        c.execute(q, par) if par else c.execute(q)
        try: return c.fetchall()
        except Exception: return []
with db.tx("system") as cur:
    einstellungen.schreiben(cur, "firma", {"name": "Markentrix", "inhaber": "Christian Wien", "strasse": "Teststr. 1", "plz": "29221", "ort": "Celle", "email": "info@markentrix.de", "kleinunternehmer": False, "mwst_satz": 19, "steuernummer": "12/345/67890"})
pr = _q("SELECT p.code, p.kategorie FROM produkte p WHERE p.code IN (SELECT produkt_code FROM produkt_preise) AND EXISTS (SELECT 1 FROM leistung_vorlagen v WHERE v.kategorie=p.kategorie AND v.aktiv AND v.art='laufend') ORDER BY p.code LIMIT 1")[0]["code"]
k = _q("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'aktiv') RETURNING id, kundennummer", (f"Sz {sfx}", f"sz{sfx}@probe.de"))[0]; kid, nr = k["id"], k["kundennummer"]
def b_(bid):
    with db.tx("admin") as c:
        c.execute("SELECT b.*, p.name AS produkt_name, p.kategorie FROM buchungen b JOIN produkte p ON p.code=b.produkt_code WHERE b.id=%s", (bid,)); return c.fetchone()
# ---- B: Leistung beginnt später
bA = _q("INSERT INTO buchungen (kunden_id, produkt_code, status, monatlich_cent, beginn) VALUES (%s,%s,'aktiv',9000,%s) RETURNING id", (kid, pr, m0 - timedelta(days=200)))[0]["id"]
bB = _q("INSERT INTO buchungen (kunden_id, produkt_code, status, monatlich_cent, beginn) VALUES (%s,%s,'aktiv',3000,%s) RETURNING id", (kid, pr, mplus(m0, 3)))[0]["id"]
plan_auto = _q("INSERT INTO abrechnungsplaene (kunden_id, titel, intervall_monate, aus_buchungen, positionen, naechste_am) VALUES (%s,'Auto',1,true,'[]'::jsonb,%s) RETURNING *", (kid, mplus(m0, 1)))[0]
fest = _q("INSERT INTO abrechnungsplaene (kunden_id, titel, intervall_monate, aus_buchungen, positionen, naechste_am) VALUES (%s,'Fest',1,false,%s::jsonb,%s) RETURNING *", (kid, json.dumps([{"text": "Hosting", "menge": 1, "einheit": "Monat", "preis_cent": 2500}]), mplus(m0, 1)))[0]
with db.tx("admin") as cur:
    ps = abo._positionen(cur, plan_auto)
chk("B: spätere Leistung wird vor Beginn nicht abgerechnet", [x["preis_cent"] for x in ps] == [9000], ps)
# ---- C: Leistung endet
with db.tx("admin") as cur: au.aufgaben_erzeugen(cur, b_(bA))
ende = mplus(m0, 1) - timedelta(days=1)
with db.tx("admin") as cur:
    r = au._beenden(cur, b_(bA), "Kündigung zum Monatsende (Szenario)", None, voll) if False else None
    bb = b_(bA)
    cur.execute("UPDATE buchungen SET ende_geplant=%s WHERE id=%s", (ende, bA))
    au._abrechnung_folge(cur, {**bb, "produkt_name": bb["produkt_name"]}, ende, "Chef")
    au._wirksam(cur, b_(bA), ende, "Kündigung zum Monatsende (Szenario)", voll)
st = _q("SELECT status, count(*) AS n FROM aufgaben WHERE buchung_id=%s GROUP BY status", (bA,))
stt = {x["status"]: x["n"] for x in st}
chk("C: offene Aufgaben sind abgebrochen, keine wurde als erledigt verbucht", stt.get("abgebrochen", 0) >= 1 and "erledigt" not in stt, stt)
# Festplan ist nach Leistungsende gesperrt, automatischer Plan läuft weiter, ohne dass nach dem Ende berechnet wird
def versuch(pid):
    with db.tx("admin") as cur:
        cur.execute("SELECT * FROM abrechnungsplaene WHERE id=%s FOR UPDATE", (pid,)); return abo.erzeugen(cur, cur.fetchone())
_q("UPDATE abrechnungsplaene SET naechste_am=%s WHERE id=%s", (ende + timedelta(days=1), fest["id"]))
r_fest = versuch(fest["id"])
chk("C: Festplan wird ab Leistungsende nicht automatisch abgerechnet", r_fest is None and _q("SELECT count(*) AS n FROM belege WHERE plan_id=%s", (fest["id"],))[0]["n"] == 0)
kl = _q("SELECT id, status FROM abrechnung_klaerungen WHERE plan_id=%s AND art='planende'", (fest["id"],))
chk("C: Klärung zum Festplan besteht", len(kl) == 1 and kl[0]["status"] == "offen", kl)
with db.tx("admin") as cur: ak.entscheiden(cur, voll, str(kl[0]["id"]), "unveraendert", "Hosting läuft unabhängig von der beendeten Leistung weiter (Szenario)")
r_fest = versuch(fest["id"])
chk("C: nach begründeter Entscheidung läuft der Plan weiter (keine Rechnung verloren)", r_fest and r_fest["zeitraum"].startswith(f"{ende + timedelta(days=1):%d.%m.%Y}"), r_fest)
# ---- D: Systemausfall mehrere Monate
bD = _q("INSERT INTO buchungen (kunden_id, produkt_code, status, monatlich_cent, beginn) VALUES (%s,%s,'aktiv',1000,%s) RETURNING id", (kid, pr, mplus(m0, -4)))[0]["id"]
with db.tx("admin") as cur: au.aufgaben_erzeugen(cur, b_(bD))
vs = _q("SELECT vorlage_schluessel FROM aufgaben WHERE buchung_id=%s AND periode IS NOT NULL LIMIT 1", (bD,))[0]["vorlage_schluessel"]
_q("UPDATE aufgaben SET erstellt_am=%s, periode=%s, auto_schluessel=%s WHERE buchung_id=%s AND vorlage_schluessel=%s AND periode IS NOT NULL", (mplus(m0, -3) + timedelta(days=1), f"{mplus(m0, -3):%Y-%m}", f"lv:{bD}:{vs}:{mplus(m0, -3):%Y-%m}", bD, vs))
with db.tx("admin") as cur: n = au.luecken_erkennen(cur, b_(bD))
chk("D: Leistungslücken nach mehrmonatigem Ausfall werden erkannt", n == 2, n)
pD = _q("INSERT INTO abrechnungsplaene (kunden_id, titel, intervall_monate, aus_buchungen, positionen, naechste_am) VALUES (%s,'Ausfall',1,true,'[]'::jsonb,%s) RETURNING id", (kid, mplus(m0, -3)))[0]["id"]
_q("UPDATE abrechnungsplaene SET aktiv=false WHERE id IN (%s,%s)", (plan_auto["id"], fest["id"]))
versuch(pD)
chk("D: Abrechnungslücken werden nicht automatisch mit heutigem Vertragsstand nachberechnet, sondern zur Klärung gestellt", _q("SELECT count(*) AS n FROM belege WHERE plan_id=%s", (pD,))[0]["n"] == 0 and _q("SELECT count(*) AS n FROM abrechnung_klaerungen WHERE plan_id=%s AND status='offen'", (pD,))[0]["n"] == 1)
# ---- E: Kunde verlässt die Agentur
_q("INSERT INTO shop_bestellungen (kunden_id, ref, nr, status, name, email, lieferart, zahlungsart, zwischensumme_cent, versand_cent, summe_cent, rechnung_nr, rechnung_nummer, rechnung_am, telefon) VALUES (%s,'SZ-1',1,'bezahlt','Max','m@b.de','abholung','abholung',1000,0,1000,1,'RE-2027-9001',current_date,'0171')", (kid,))
_q("INSERT INTO shop_bestellungen (kunden_id, ref, nr, status, name, email, lieferart, zahlungsart, zwischensumme_cent, versand_cent, summe_cent) VALUES (%s,'SZ-2',2,'eingegangen','Max','m@b.de','abholung','abholung',1000,0,1000)", (kid,))
zg = _q("INSERT INTO kunden_zugaenge (kunden_id, art, bezeichnung, eigentuemer, bei_vertragsende, uebergabe_status, erstellt_von) VALUES (%s,'domain','sz.example','kunde','uebergeben','offen','t') RETURNING id", (kid,))[0]["id"]
_q("UPDATE kunden SET status='gekuendigt' WHERE id=%s", (kid,))
_q("UPDATE buchungen SET status='beendet', ende=current_date WHERE kunden_id=%s", (kid,))
_q("UPDATE abrechnungsplaene SET aktiv=false WHERE kunden_id=%s", (kid,))
data = ro.LoeschIn(bestaetigung=nr, export_uebergeben=True)
try: ro.loeschen(kid, data, voll); sp = None
except HTTPException as e: sp = e.detail
chk("E: offene Zugangsübergabe verhindert die Löschung", sp and "sz.example" in sp, sp)
zugaenge.zugang_erledigt(str(kid), str(zg), zugaenge.ErledigtIn(art="dokumentiert", nachweis="Übergabeprotokoll abgelegt"), voll)
try: ro.loeschen(kid, data, voll); sp3 = None
except HTTPException as e: sp3 = e.detail
chk("E: offene Agenturrechnungen sperren weiterhin (bestehende Regel), Zugänge sind nicht mehr der Grund", sp3 and "Rechnungen" in sp3 and "Zugänge" not in sp3, sp3)
_q("UPDATE belege SET status='bezahlt' WHERE kunden_id=%s AND art='rechnung'", (kid,))
try: res = ro.loeschen(kid, data, voll); sp2 = None
except HTTPException as e: res, sp2 = None, e.detail
chk("E: nach Klärung der Zugänge und bezahlten Rechnungen läuft die Löschung", res is not None, sp2)
rest = {x["ref"]: x for x in _q("SELECT ref, telefon, rechnung_nummer FROM shop_bestellungen WHERE kunden_id=%s", (kid,))}
chk("E: erforderliche Belege bleiben, personenbezogene Betriebsdaten sind entfernt, übrige Bestellung gelöscht", res is not None and list(rest) == ["SZ-1"] and rest["SZ-1"]["telefon"] is None and rest["SZ-1"]["rechnung_nummer"] == "RE-2027-9001", rest)
chk("E: Rechnungen und Klärungsnachweise bleiben erhalten", _q("SELECT count(*) AS n FROM belege WHERE plan_id=%s", (fest["id"],))[0]["n"] == 1 and _q("SELECT count(*) AS n FROM abrechnung_klaerungen WHERE kunden_id=%s", (kid,))[0]["n"] >= 1)
