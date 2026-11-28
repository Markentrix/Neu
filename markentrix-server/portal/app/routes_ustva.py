"""Umsatzsteuer-Voranmeldung als Auswertung (Vorbereitung, keine Steuerberatung): Umsätze nach Steuersatz, Vorsteuer aus Ausgaben, Zahllast."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from .db import tx
from .security import require_admin

router = APIRouter(prefix="/api/admin")


def zeitraum(jahr: int, art: str, nr: int) -> tuple[date, date]:
    """Erster Tag (inklusive) und erster Tag danach (exklusive)."""
    if art == "monat":
        if not 1 <= nr <= 12:
            raise HTTPException(422, "Monat muss zwischen 1 und 12 liegen.")
        von = date(jahr, nr, 1)
        bis = date(jahr + (nr == 12), nr % 12 + 1, 1)
    elif art == "quartal":
        if not 1 <= nr <= 4:
            raise HTTPException(422, "Quartal muss zwischen 1 und 4 liegen.")
        von = date(jahr, 3 * nr - 2, 1)
        bis = date(jahr + (nr == 4), (3 * nr) % 12 + 1, 1)
    else:
        raise HTTPException(422, "Zeitraum muss „monat“ oder „quartal“ sein.")
    return von, bis


@router.get("/ustva")
def ustva(jahr: int, art: str = "quartal", nr: int = 1, ist: bool = False, user: dict = Depends(require_admin)):
    """ist=false: Soll-Versteuerung (nach Rechnungsdatum). ist=true: Ist-Versteuerung (nach Zahlungsdatum, nur bezahlte Rechnungen)."""
    if not 2000 <= jahr <= 2100:
        raise HTTPException(422, "Jahr ungültig.")
    von, bis = zeitraum(jahr, art, nr)
    datum = "b.bezahlt_am" if ist else "b.datum"
    with tx("admin") as cur:
        cur.execute(f"""SELECT b.ust_satz::float AS satz, bool_or(b.kleinunternehmer) AS klein, count(*)::int AS anzahl, sum(b.netto_cent)::bigint AS netto, sum(b.ust_cent)::bigint AS ust
                        FROM belege b WHERE b.art='rechnung' AND b.nummer IS NOT NULL AND b.status <> 'entwurf' AND {datum} >= %s AND {datum} < %s {"AND b.status='bezahlt'" if ist else ""}
                        GROUP BY b.ust_satz ORDER BY b.ust_satz DESC""", (von, bis))
        umsaetze = cur.fetchall()
        cur.execute("""SELECT ust_satz::float AS satz, count(*)::int AS anzahl, sum(netto_cent)::bigint AS netto, sum(ust_cent)::bigint AS ust
                       FROM ausgaben WHERE datum >= %s AND datum < %s GROUP BY ust_satz ORDER BY ust_satz DESC""", (von, bis))
        vorsteuer = cur.fetchall()
    sonst = [u for u in umsaetze if u["satz"] not in (19.0, 7.0)]
    kz = {"81": next((u for u in umsaetze if u["satz"] == 19.0), None), "86": next((u for u in umsaetze if u["satz"] == 7.0), None)}
    ust_summe = sum(u["ust"] for u in umsaetze)
    vor_summe = sum(v["ust"] for v in vorsteuer)
    hinweise = []
    if any(u["klein"] for u in umsaetze):
        hinweise.append("Es gibt Rechnungen als Kleinunternehmer (ohne Umsatzsteuer). Sie stehen unter „Steuerfrei / ohne USt“ und gehören nicht in Kennzahl 81 oder 86.")
    if sonst and any(u["satz"] not in (0.0,) for u in sonst):
        hinweise.append("Es gibt Umsätze mit anderen Steuersätzen als 19 % und 7 %. Bitte mit dem Steuerberater klären.")
    if not ist:
        hinweise.append("Berechnung nach vereinbarten Entgelten (Soll-Versteuerung, nach Rechnungsdatum). Bei Ist-Versteuerung bitte die Ansicht „nach Zahlungseingang“ nutzen.")
    return {"jahr": jahr, "art": art, "nr": nr, "von": von, "bis": bis, "ist": ist, "kz81": kz["81"], "kz86": kz["86"], "steuerfrei": [u for u in sonst if u["satz"] == 0.0], "sonstige": [u for u in sonst if u["satz"] != 0.0],
            "umsatzsteuer_cent": ust_summe, "vorsteuer_cent": vor_summe, "vorsteuer": vorsteuer, "zahllast_cent": ust_summe - vor_summe, "hinweise": hinweise,
            "vorbehalt": "Dies ist eine Auswertung zur Vorbereitung, keine Steuerberatung und keine Meldung an das Finanzamt. Bitte vor der Abgabe mit dem Steuerberater prüfen."}
