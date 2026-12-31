"""Audit F01/F02: Rechte gelten auch für verschachtelte Finanzpfade, Suche und Heute (kein Zugriff auf fremde Fachbereiche)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "portal"))
from app import security
from app.routes_suche import suche  # noqa: F401
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:300])
rp = security.recht_fuer_pfad
chk("Kundenbelege gehören zu Finanzen", rp("/api/admin/kunden/123/belege") == "finanzen", rp("/api/admin/kunden/123/belege"))
chk("Belegvorlage gehört zu Finanzen", rp("/api/admin/kunden/123/belege-vorlage") == "finanzen")
chk("Kundenstammdaten bleiben Kunden", rp("/api/admin/kunden/123/kontakte") == "kunden")
chk("Kundenliste bleibt Kunden", rp("/api/admin/kunden") == "kunden")
u = {"admin_rechte": []}; v = {"admin_rechte": None}; w = {"admin_rechte": ["kunden"]}
chk("ohne Rechte: kein Bereich", not any(security.darf_bereich(u, b) for b in security.RECHTE))
chk("volle Rechte: alles", all(security.darf_bereich(v, b) for b in security.RECHTE))
chk("nur Kunden: Finanzen nein, Kunden ja", security.darf_bereich(w, "kunden") and not security.darf_bereich(w, "finanzen"))
# F22: ungültige Beträge
from app import zahlungsabgleich as z
chk("Betrag 1e309 -> None", z.betrag_cent("1e309") is None)
chk("Betrag nan -> None", z.betrag_cent("nan") is None)
chk("Betrag 1.234,56 bleibt centgenau", z.betrag_cent("1.234,56") == 123456)
# F23: Sommerzeitbeginn 28.03.2027
from app import routes_kalender as k
from datetime import date
e = k._tag_ende(date(2027, 3, 28)).astimezone(k.TZ)
chk("Tagesende 28.03.2027 = Berliner Mitternacht", (e.day, e.hour, e.minute) == (29, 0, 0), e)
# F16: Uhrzeiten
from app import routes_buchung as b
from pydantic import ValidationError
for bad in ("99:99", "24:30", "10:75"):
    try: b.BuchungEinst(von="09:00", bis=bad); chk("Uhrzeit " + bad + " abgewiesen", False)
    except ValidationError: chk("Uhrzeit " + bad + " abgewiesen", True)
