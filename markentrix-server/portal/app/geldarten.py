"""A08: Geldarten getrennt auswerten. Nur Lesen; ändert keine Preise, Provisionen oder Belege.
Getrennt werden: Rechnungsbetrag (netto, gestellt), Zahlungseingang (erfasste Zahlungen), offene Forderung, Fremdkosten/Werbebudget für Kunden, eigene Kosten, Provisionen.
Honorar lässt sich nur dort ausweisen, wo eine Rechnungsposition ausdrücklich als „honorar“ gekennzeichnet ist; alles andere erscheint als „nicht zuordenbar“ statt geschätzt.
Eine Liquiditätsprognose wird bewusst nicht berechnet: dafür fehlen belastbare Daten (z. B. Fälligkeit der Ausgaben, Bankbestand)."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from .belege import GELDARTEN
from .db import tx
from .security import darf_bereich, require_admin

router = APIRouter(prefix="/api/admin")


@router.get("/geldarten")
def geldarten(von: date | None = None, bis: date | None = None, user: dict = Depends(require_admin)):
    if not darf_bereich(user, "finanzen"):
        raise HTTPException(403, "Für diesen Bereich fehlt die Berechtigung „Finanzen“.")
    heute = date.today()
    von = von or heute.replace(day=1)
    bis = bis or heute
    if bis < von:
        raise HTTPException(400, "Das Enddatum liegt vor dem Startdatum.")
    with tx("admin") as cur:
        cur.execute("""SELECT coalesce(sum(netto_cent),0) AS netto, count(*) AS n FROM belege
                       WHERE art='rechnung' AND storno_von IS NULL AND status IN ('gestellt','versendet','bezahlt') AND datum BETWEEN %s AND %s""", (von, bis))
        rech = cur.fetchone()
        # Positionen nach Geldart; ohne Kennzeichnung: nicht zuordenbar
        cur.execute("""SELECT coalesce(p->>'geldart','') AS art, coalesce(sum(round((coalesce((p->>'menge')::numeric,1) * coalesce((p->>'preis_cent')::numeric,0)))),0)::bigint AS cent
                       FROM belege b, jsonb_array_elements(b.positionen) p
                       WHERE b.art='rechnung' AND b.storno_von IS NULL AND b.status IN ('gestellt','versendet','bezahlt') AND b.datum BETWEEN %s AND %s
                         AND coalesce(p->>'monatlich','') <> 'true' GROUP BY 1""", (von, bis))
        nach = {r["art"]: r["cent"] for r in cur.fetchall()}
        cur.execute("SELECT coalesce(sum(betrag_cent),0) AS c, count(*) AS n FROM beleg_zahlungen WHERE datum BETWEEN %s AND %s", (von, bis))
        zahl = cur.fetchone()
        cur.execute("""SELECT coalesce(sum(brutto_cent - coalesce(bezahlt_cent,0)),0) AS c, count(*) AS n FROM belege
                       WHERE art='rechnung' AND storno_von IS NULL AND status IN ('gestellt','versendet')""")
        offen = cur.fetchone()
        cur.execute("""SELECT coalesce(sum(netto_cent) FILTER (WHERE kunden_id IS NOT NULL),0) AS fuer_kunden, coalesce(sum(netto_cent) FILTER (WHERE kunden_id IS NULL),0) AS eigen,
                              coalesce(sum(netto_cent) FILTER (WHERE kunden_id IS NOT NULL AND kategorie='werbung'),0) AS werbung_kunden
                       FROM ausgaben WHERE datum BETWEEN %s AND %s""", (von, bis))
        aus = cur.fetchone()
        cur.execute("""SELECT coalesce(sum(betrag_cent) FILTER (WHERE status IN ('berechnet','freigegeben')),0) AS offen, coalesce(sum(betrag_cent) FILTER (WHERE status='ausgezahlt'),0) AS ausgezahlt
                       FROM provisionen WHERE monat BETWEEN date_trunc('month', %s::date)::date AND %s""", (von, bis))
        prov = cur.fetchone()
    gekennz = sum(nach.get(a, 0) for a in GELDARTEN)
    ohne = int(nach.get("", 0))
    positionssumme = gekennz + ohne
    abweichung = int(rech["netto"]) - positionssumme     # Rabatte/Rundung o. Ä.: sichtbar statt versteckt
    return {
        "zeitraum": {"von": von, "bis": bis},
        "rechnungsbetrag_netto": {"cent": int(rech["netto"]), "anzahl": rech["n"], "quelle": "Rechnungen (gestellt/versendet/bezahlt, ohne Stornos)"},
        "davon_nach_geldart": {**{a: int(nach.get(a, 0)) for a in GELDARTEN}, "nicht_zuordenbar": ohne, "abweichung_zum_rechnungsbetrag": abweichung,
                               "hinweis": "Honorar, Werbebudget und Fremdkosten lassen sich nur ausweisen, wo die Rechnungsposition entsprechend gekennzeichnet ist. Der Rest ist nicht zuordenbar (Brutto/Netto-Unterschiede durch Rundung möglich)."},
        "zahlungseingang": {"cent": int(zahl["c"]), "anzahl": zahl["n"], "quelle": "erfasste Zahlungen; Zahlungen ohne Erfassung fehlen"},
        "offene_forderung_brutto": {"cent": int(offen["c"]), "anzahl": offen["n"], "stichtag": "heute, unabhängig vom Zeitraum"},
        "kosten": {"fuer_kunden_netto_cent": int(aus["fuer_kunden"]), "davon_werbung_netto_cent": int(aus["werbung_kunden"]), "eigene_netto_cent": int(aus["eigen"]),
                   "hinweis": "Ausgaben mit Kundenzuordnung gelten als Kostenträger Kunde-bezogen; ob sie weiterberechnet werden, ist hier nicht ersichtlich."},
        "provisionen": {"offen_cent": int(prov["offen"]), "ausgezahlt_cent": int(prov["ausgezahlt"]), "hinweis": "Provisionen sind getrennt von Honorar und Kosten; sie werden hier nicht verändert."},
        "liquiditaet": "nicht berechnet (keine belastbare Datengrundlage)",
    }
