"""Geld im Blick: offene Forderungen, Anzahlungen ohne Schlussrechnung, angenommene Angebote ohne Rechnung, auslaufende Verträge, Wartungsumsatz.
Nur Lesen. Beträge der Forderungen brutto, der Wartung netto."""
from datetime import date

from . import abo, belege, rechtstexte

LIMIT = 25


def _forderungen(cur) -> dict:
    cur.execute("""SELECT b.id, b.nummer, b.faellig_am, b.brutto_cent - COALESCE(b.bezahlt_cent,0) AS offen_cent, b.mahnstufe, k.firma, k.id AS kunden_id
                   FROM belege b JOIN kunden k ON k.id=b.kunden_id
                   WHERE b.art='rechnung' AND b.status IN ('gestellt','versendet') AND b.storno_von IS NULL
                   ORDER BY b.faellig_am NULLS LAST""")
    z = cur.fetchall()
    heute = date.today()
    for r in z:
        r["tage_ueberfaellig"] = max(0, (heute - r["faellig_am"]).days) if r["faellig_am"] else 0
    ue = [r for r in z if r["tage_ueberfaellig"] > 0]
    return {"anzahl": len(z), "summe_cent": sum(r["offen_cent"] for r in z), "ueberfaellig_anzahl": len(ue), "ueberfaellig_cent": sum(r["offen_cent"] for r in ue),
            "liste": sorted(z, key=lambda r: -r["tage_ueberfaellig"])[:LIMIT]}


def _anzahlungen(cur) -> list:
    """Angenommene Angebote mit Anzahlung/Teilrechnung, aber ohne Schlussrechnung."""
    cur.execute("""SELECT a.id, a.nummer, a.betreff, k.firma, k.id AS kunden_id,
                          (SELECT COALESCE(sum(netto_cent),0) FROM belege r WHERE r.angebot_id=a.id AND r.art='rechnung' AND r.storno_von IS NULL AND r.status NOT IN ('entwurf','storniert') AND r.rechnungsart IN ('anzahlung','teil')) AS abgerechnet_cent,
                          (SELECT max(datum) FROM belege r WHERE r.angebot_id=a.id AND r.art='rechnung' AND r.rechnungsart IN ('anzahlung','teil')) AS letzte_am
                   FROM belege a JOIN kunden k ON k.id=a.kunden_id
                   WHERE a.art='angebot' AND a.status='angenommen'
                     AND EXISTS (SELECT 1 FROM belege r WHERE r.angebot_id=a.id AND r.art='rechnung' AND r.storno_von IS NULL AND r.status NOT IN ('entwurf','storniert') AND r.rechnungsart IN ('anzahlung','teil'))
                     AND NOT EXISTS (SELECT 1 FROM belege r WHERE r.angebot_id=a.id AND r.art='rechnung' AND r.storno_von IS NULL AND r.status<>'storniert' AND r.rechnungsart='schluss')
                   ORDER BY letzte_am NULLS LAST LIMIT %s""", (LIMIT,))
    return cur.fetchall()


def _ohne_rechnung(cur) -> list:
    """Angenommene Angebote, zu denen es noch keine Rechnung gibt (auch keine Anzahlung)."""
    cur.execute("""SELECT a.id, a.nummer, a.betreff, a.netto_cent, a.datum, k.firma, k.id AS kunden_id
                   FROM belege a JOIN kunden k ON k.id=a.kunden_id
                   WHERE a.art='angebot' AND a.status='angenommen' AND a.datum < current_date - 3
                     AND NOT EXISTS (SELECT 1 FROM belege r WHERE r.art='rechnung' AND r.storno_von IS NULL AND r.status<>'storniert' AND r.angebot_id=a.id)
                   ORDER BY a.datum LIMIT %s""", (LIMIT,))
    return cur.fetchall()


def _vertraege(cur, tage: int = 90) -> list:
    cur.execute("""SELECT p.id, p.titel, p.verlaengerung, k.firma, k.id AS kunden_id,
                          (p.vertrag_beginn + make_interval(months => p.laufzeit_monate))::date AS ende
                   FROM abrechnungsplaene p JOIN kunden k ON k.id=p.kunden_id
                   WHERE p.aktiv AND p.vertrag_beginn IS NOT NULL AND p.laufzeit_monate IS NOT NULL
                     AND (p.vertrag_beginn + make_interval(months => p.laufzeit_monate))::date BETWEEN current_date AND current_date + %s
                   ORDER BY ende LIMIT %s""", (tage, LIMIT))
    return cur.fetchall()


def _netto_plan(cur, plan, mwst, klein) -> int:
    return belege.summen(abo._positionen(cur, plan), mwst, klein)["netto_cent"]


def _wartung(cur, monate: int = 6) -> dict:
    """Laufender Wartungsumsatz netto je Monat (Durchschnitt) und die geplanten Rechnungsbeträge der nächsten Monate."""
    f = rechtstexte.firma(cur)
    cur.execute("SELECT * FROM abrechnungsplaene WHERE aktiv AND NOT pausiert_verzug")
    plaene = cur.fetchall()
    heute = date.today().replace(day=1)
    folgen = {abo.monate_addieren(heute, i).strftime("%Y-%m"): 0 for i in range(monate)}
    laufend = 0
    for p in plaene:
        try:
            netto = _netto_plan(cur, p, f["mwst_satz"], f["kleinunternehmer"])
        except Exception:  # noqa: BLE001 - ein defekter Plan darf die Übersicht nicht stoppen
            continue
        laufend += netto // int(p["intervall_monate"])
        d = p["naechste_am"]
        for _ in range(60):
            if d >= abo.monate_addieren(heute, monate) or (p["enddatum"] and d > p["enddatum"]):
                break
            if d >= heute:
                folgen[d.strftime("%Y-%m")] = folgen.get(d.strftime("%Y-%m"), 0) + netto
            d = abo.monate_addieren(d, int(p["intervall_monate"]))
    return {"plaene": len(plaene), "laufend_pro_monat_cent": laufend, "geplant": [{"monat": m, "netto_cent": c} for m, c in folgen.items()]}


def uebersicht(cur) -> dict:
    return {"forderungen": _forderungen(cur), "anzahlungen": _anzahlungen(cur), "ohne_rechnung": _ohne_rechnung(cur), "vertraege": _vertraege(cur), "wartung": _wartung(cur)}
