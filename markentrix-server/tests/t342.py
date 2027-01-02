"""Q8/Q9: Leistungsende bricht offene Aufgaben ab (nicht „erledigt“); fehlende Leistungsperioden werden erkannt und mit Entscheidung geklärt (echtes PostgreSQL)."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from datetime import date, timedelta
from fastapi import HTTPException
from app import db, auftragsumfang as au, abhaengigkeiten
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:500])
db.open_pool()
sfx = str(int(time.time()) + 3700)
voll = {"email": "chef@test.de", "id": None, "rolle": "admin", "admin_rechte": None, "name": "Chef"}
heute = au.heute_berlin(); m0 = heute.replace(day=1)
def mplus(d, n):
    m = d.month - 1 + n; return date(d.year + m // 12, m % 12 + 1, 1)
def _q(q, par=()):
    with db.tx("system") as c:
        c.execute(q, par) if par else c.execute(q)
        try: return c.fetchall()
        except Exception: return []
pr = _q("SELECT p.code, p.kategorie FROM produkte p WHERE EXISTS (SELECT 1 FROM leistung_vorlagen v WHERE v.kategorie=p.kategorie AND v.aktiv AND v.art='laufend') ORDER BY p.code LIMIT 1")[0]
def kunde(n): return _q("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'aktiv') RETURNING id", (f"Q8 {n} {sfx}", f"q8{n}{sfx}@probe.de"))[0]["id"]
def buchung(kid, beginn=None, status="aktiv"):
    return _q("INSERT INTO buchungen (kunden_id, produkt_code, status, monatlich_cent, beginn) VALUES (%s,%s,%s,1000,%s) RETURNING id", (kid, pr["code"], status, beginn))[0]["id"]
def b_(bid):
    with db.tx("admin") as c:
        c.execute("SELECT b.*, p.name AS produkt_name, p.kategorie FROM buchungen b JOIN produkte p ON p.code=b.produkt_code WHERE b.id=%s", (bid,)); return c.fetchone()
# ---------- Q8
k = kunde(1); bid = buchung(k, m0 - timedelta(days=30))
with db.tx("admin") as cur: au.aufgaben_erzeugen(cur, b_(bid))
akt = _q("SELECT id, status FROM aufgaben WHERE buchung_id=%s ORDER BY erstellt_am, id", (bid,))
chk("Q8: Testleistung hat Aufgaben", len(akt) >= 2, akt)
_q("UPDATE aufgaben SET status='erledigt', erledigt_am=now(), erledigt_von='tester@test.de' WHERE id=%s", (akt[0]["id"],))
with db.tx("admin") as cur: r = au._wirksam(cur, b_(bid), heute, "Kündigung durch Kunden (Test)", voll)
st = {str(x["id"]): x for x in _q("SELECT id, status, erledigt_von, abgebrochen_am, abgebrochen_grund, abgebrochen_ausloeser FROM aufgaben WHERE buchung_id=%s", (bid,))}
chk("Q8: bereits erledigte Aufgabe bleibt unverändert", st[str(akt[0]["id"])]["status"] == "erledigt" and st[str(akt[0]["id"])]["erledigt_von"] == "tester@test.de", st[str(akt[0]["id"])])
offen_vorher = [a for a in akt[1:]]
chk("Q8: offene Aufgaben sind „abgebrochen“ (nicht erledigt) mit Grund, Zeitpunkt, Auslöser", all(st[str(a["id"])]["status"] == "abgebrochen" and st[str(a["id"])]["abgebrochen_am"] and "Kündigung" in st[str(a["id"])]["abgebrochen_grund"] and voll["email"] in st[str(a["id"])]["abgebrochen_ausloeser"] for a in offen_vorher), st)
chk("Q8: keine Aufgabe ist vom System als erledigt vermerkt", not any(x["erledigt_von"] == "System (Leistung beendet)" for x in st.values()))
chk("Q8: Rückgabe zählt abgebrochene Aufgaben", r["aufgaben_abgebrochen"] == len(offen_vorher), r)
with db.tx("admin") as cur: r2 = au._wirksam(cur, b_(bid), heute, "Wiederholung", voll)
chk("Q8: wiederholte Beendigung ist unschädlich", r2.get("schon_beendet") and _q("SELECT count(*) AS n FROM aufgaben WHERE buchung_id=%s AND status='abgebrochen'", (bid,))[0]["n"] == len(offen_vorher))
from app import routes_aufgaben as ra
try:
    ra.aufgabe_aendern(str(offen_vorher[0]["id"]), ra.AufgabeAendernIn(status="erledigt"), voll); g = None
except HTTPException as e: g = e.status_code
chk("Q8: abgebrochene Aufgabe lässt sich nicht nachträglich „erledigen“", g == 409, g)
liste = ra.aufgaben_liste(status="abgebrochen", zustaendig="", user=voll) if hasattr(ra, "aufgaben_liste") else None
# Fortschritt / Nachfolger
with db.tx("admin") as cur:
    cur.execute("INSERT INTO aufgaben (kunden_id, titel, status, auto_schluessel) VALUES (%s,'Schritt A','abgebrochen','aend:00000000-0000-0000-0000-000000000001:a'), (%s,'Schritt B','erledigt','aend:00000000-0000-0000-0000-000000000001:b')", (k, k))
    f = au.umsetzung_fortschritt(cur, "00000000-0000-0000-0000-000000000001")
chk("Q8: Fortschritt zählt abgebrochene nicht als erbracht und nicht als vollständig", f["erledigt"] == 1 and f["abgebrochen"] == 1 and f["vollstaendig"] is False, f)
# Altbestand-Berichtigung nur mit belastbarem Merkmal
k2 = kunde(2); b2 = buchung(k2, m0)
_q("INSERT INTO aufgaben (kunden_id, buchung_id, titel, status, erledigt_am, erledigt_von, abgebrochen_grund) VALUES (%s,%s,'Alt sicher','erledigt',now(),'System (Leistung beendet)','Leistung beendet: x'), (%s,%s,'Alt Mensch','erledigt',now(),'mensch@test.de','Leistung beendet: x')", (k2, b2, k2, b2))
mig = open("/home/claude/neu/markentrix-server/db/249_aufgaben_abgebrochen.sql").read()
import subprocess
pr_ = subprocess.run(["su", "postgres", "-c", "psql -q -v ON_ERROR_STOP=1 -h /var/tmp/pgtest -p 54329 markentrix -f /home/claude/neu/markentrix-server/db/249_aufgaben_abgebrochen.sql"], capture_output=True, text=True)
chk("Q8: Migration 249 erneut lauffähig", pr_.returncode == 0, pr_.stderr)
alt = {x["titel"]: x["status"] for x in _q("SELECT titel, status FROM aufgaben WHERE buchung_id=%s", (b2,))}
chk("Q8: Migration berichtigt nur das belastbare Systemmerkmal und ist erneut lauffähig", alt == {"Alt sicher": "abgebrochen", "Alt Mensch": "erledigt"}, alt)
# ---------- Q9
def lauf_fuer(bid):
    with db.tx("admin") as cur:
        b = b_(bid); au.aufgaben_erzeugen(cur, b); return au.luecken_erkennen(cur, b)
k3 = kunde(3); b3 = buchung(k3, mplus(m0, -4))
lauf_fuer(b3)
laufende = _q("SELECT id, vorlage_schluessel, periode FROM aufgaben WHERE buchung_id=%s AND periode IS NOT NULL", (b3,))
chk("Q9: Testleistung hat wiederkehrende Aufgabe", len(laufende) >= 1, laufende)
vs = laufende[0]["vorlage_schluessel"]
# Ausfall simulieren: erste Aufgabe liegt 3 Monate zurück, dazwischen Lücke
_q("UPDATE aufgaben SET erstellt_am = %s WHERE buchung_id=%s", (mplus(m0, -3) + timedelta(days=2), b3))
_q("UPDATE aufgaben SET periode=%s, auto_schluessel=%s WHERE buchung_id=%s AND vorlage_schluessel=%s AND periode IS NOT NULL", (f"{mplus(m0, -3):%Y-%m}", f"lv:{b3}:{vs}:{mplus(m0, -3):%Y-%m}", b3, vs))
n = lauf_fuer(b3)
per = sorted(x["periode"] for x in _q("SELECT periode FROM leistung_luecken WHERE buchung_id=%s AND vorlage_schluessel=%s", (b3, vs)))
chk("Q9: zwei fehlende Monate nach Ausfall werden als Lücken erkannt (laufender Monat nicht)", per == [f"{mplus(m0, -2):%Y-%m}", f"{mplus(m0, -1):%Y-%m}"], per)
lauf_fuer(b3)
chk("Q9: wiederholter Lauf erzeugt keine Doppelungen", _q("SELECT count(*) AS n FROM leistung_luecken WHERE buchung_id=%s AND vorlage_schluessel=%s", (b3, vs))[0]["n"] == 2)
chk("Q9: es wird nichts automatisch nachträglich erzeugt", _q("SELECT count(*) AS n FROM aufgaben WHERE buchung_id=%s AND vorlage_schluessel=%s AND periode=%s", (b3, vs, f"{mplus(m0, -1):%Y-%m}"))[0]["n"] == 0)
with db.tx("admin") as cur:
    cur.execute("SELECT count(*) AS n FROM leistung_luecken WHERE status='offen' AND kunden_id=%s", (k3,))
    from app import auftragsakte
    bl = [x for x in auftragsakte.blockaden_ermitteln(cur) if x["kunden_id"] == k3 and x["code"] == "leistungsluecke"]
chk("Q9: offene Lücke ist als Blockade mit nächstem Schritt sichtbar", len(bl) == 1 and bl[0]["naechste_aktion"], bl)
l = _q("SELECT id, periode FROM leistung_luecken WHERE buchung_id=%s AND vorlage_schluessel=%s ORDER BY periode", (b3, vs))
def ent(lid, e, t="Begründung ausreichend lang (Test)"):
    with db.tx("admin") as cur:
        try: return au.luecke_entscheiden(cur, voll, str(lid), e, t)
        except HTTPException as ex: return ex.status_code
r = ent(l[0]["id"], "nachholen")
na = _q("SELECT titel, periode, beschreibung FROM aufgaben WHERE buchung_id=%s AND vorlage_schluessel=%s AND periode=%s", (b3, vs, l[0]["periode"]))
chk("Q9: „nachholen“ erzeugt genau eine Aufgabe der Periode mit Hinweis auf den heutigen Vorlagenstand", r.get("aufgabe") and len(na) == 1 and "heutige Vorlagenstand" in na[0]["beschreibung"], (r, na))
r = ent(l[0]["id"], "nachholen")
chk("Q9: wiederholte Entscheidung verdoppelt nichts", r.get("schon_geklaert") and _q("SELECT count(*) AS n FROM aufgaben WHERE buchung_id=%s AND vorlage_schluessel=%s AND periode=%s", (b3, vs, l[0]["periode"]))[0]["n"] == 1)
chk("Q9: Begründung Pflicht (Route-Validierung)", au.LueckeIn.model_fields["begruendung"].metadata[0].min_length == 10)
r = ent(l[1]["id"], "pause", "Pause mit Kunde vereinbart (Test)")
chk("Q9: „vereinbarte Pause“ erzeugt keine Aufgabe, wird aber dokumentiert", r["entscheidung"] == "pause" and _q("SELECT count(*) AS n FROM aufgaben WHERE buchung_id=%s AND vorlage_schluessel=%s AND periode=%s", (b3, vs, l[1]["periode"]))[0]["n"] == 0)
lauf_fuer(b3)
chk("Q9: geklärte Lücken kommen nicht wieder", _q("SELECT count(*) AS n FROM leistung_luecken WHERE buchung_id=%s AND status='offen'", (b3,))[0]["n"] == 0)
# spätere Beginn / Ende
k4 = kunde(4); b4 = buchung(k4, mplus(m0, 2)); lauf_fuer(b4)
chk("Q9: Leistung mit späterem Beginn hat keine Lücken", _q("SELECT count(*) AS n FROM leistung_luecken WHERE buchung_id=%s", (b4,))[0]["n"] == 0)
k5 = kunde(5); b5 = buchung(k5, mplus(m0, -5)); lauf_fuer(b5)
_q("UPDATE aufgaben SET erstellt_am=%s WHERE buchung_id=%s", (mplus(m0, -5) + timedelta(days=1), b5))
_q("UPDATE buchungen SET ende_geplant=%s WHERE id=%s", (mplus(m0, -3) + timedelta(days=10), b5))
lauf_fuer(b5)
per5 = sorted({x["periode"] for x in _q("SELECT periode FROM leistung_luecken WHERE buchung_id=%s", (b5,))})
chk("Q9: keine Lücken nach dem Leistungsende", per5 and max(per5) <= f"{mplus(m0, -3):%Y-%m}", per5)
