"""Admin: Auswertung der Einarbeitung. Wie lange brauchen Vertriebler bis zu den einzelnen Schritten und bis zum ersten Anruf, wo bleiben sie hängen?
Zeiten kommen aus den Zeitstempeln der Schritte (nur Schritte, die einen Zeitstempel haben)."""
from datetime import datetime, timezone
from statistics import median

from fastapi import APIRouter, Depends

from .db import tx
from .security import require_admin

router = APIRouter(prefix="/api/admin/vertrieb")

SCHRITTE = [("verpflichtung", "Verpflichtung bestätigt"), ("eignung", "Fragebogen abgegeben"), ("einfuehrung", "Einführung abgeschlossen"), ("vertrag", "Vertrag unterschrieben"),
            ("leitfaden", "Telefonleitfaden gelesen"), ("spielregeln", "Spielregeln gelesen"), ("uebung", "Übungsmodus geübt"), ("wissenstest", "Wissenstest bestanden"),
            ("iban", "Bankverbindung hinterlegt"), ("probeanruf", "Probeanruf abgenommen"), ("anruf", "Erster Anruf im Portal")]
HAENGT_AB_TAGEN = 3


def _tage(a, b) -> float:
    return round((b - a).total_seconds() / 86400, 1)


@router.get("/einarbeitung-auswertung")
def auswertung(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return berechne(cur)


def berechne(cur) -> dict:
    cur.execute("""
        SELECT p.id, p.name, p.erstellt_am AS start, p.vertrag_erforderlich AS vertrag_noetig, p.eignung_erforderlich AS eignung_noetig,
               (SELECT min(bestaetigt_am) FROM vertrieb_verpflichtungen v WHERE v.partner_id = p.id) AS verpflichtung,
               (SELECT min(abgegeben_am) FROM vertrieb_eignung e WHERE e.partner_id = p.id) AS eignung,
               p.einfuehrung_am AS einfuehrung, p.vereinbarung_am AS vertrag, p.leitfaden_gelesen_am AS leitfaden, p.spielregeln_gelesen_am AS spielregeln,
               p.uebung_am AS uebung, p.iban_am AS iban, p.wissenstest_bestanden_am AS wissenstest, p.probeanruf_abgenommen_am AS probeanruf,
               (SELECT min(a.zeit) FROM lead_aktivitaeten a JOIN leads l ON l.id = a.lead_id WHERE l.vertriebspartner_id = p.id AND a.art = 'anruf') AS anruf
        FROM vertriebspartner p WHERE p.status IN ('aktiv','anfrage','pausiert') ORDER BY p.erstellt_am DESC""")
    zeilen = cur.fetchall()
    jetzt = datetime.now(timezone.utc)
    partner, je_schritt = [], {k: [] for k, _ in SCHRITTE}
    for z in zeilen:
        noetig = [k for k, _ in SCHRITTE if not ((k in ("vertrag", "iban") and not z["vertrag_noetig"]) or (k == "eignung" and not z["eignung_noetig"]))]
        stand = {}
        for k in noetig:
            if z[k]:
                stand[k] = _tage(z["start"], z[k])
                je_schritt[k].append(stand[k])
        offen = [k for k in noetig if k not in stand]
        alter = _tage(z["start"], jetzt)
        partner.append({"id": z["id"], "name": z["name"], "seit_tagen": alter, "erledigt": len(stand), "gesamt": len(noetig),
                        "naechster": dict(SCHRITTE)[offen[0]] if offen else None, "naechster_code": offen[0] if offen else None,
                        "ohne_fortschritt_tage": _tage(max([z["start"]] + [z[k] for k in stand if z[k]]), jetzt), "haengt": bool(offen) and alter > HAENGT_AB_TAGEN and (not stand or alter - max(stand.values()) > HAENGT_AB_TAGEN),
                        "tage_bis_anruf": stand.get("anruf")})
    schritte = [{"schluessel": k, "name": n, "erreicht": len(je_schritt[k]), "median_tage": round(median(je_schritt[k]), 1) if je_schritt[k] else None,
                 "schnellster": min(je_schritt[k]) if je_schritt[k] else None, "langsamster": max(je_schritt[k]) if je_schritt[k] else None,
                 "quote": round(100 * len(je_schritt[k]) / len(zeilen)) if zeilen else 0} for k, n in SCHRITTE]
    bis_anruf = [p["tage_bis_anruf"] for p in partner if p["tage_bis_anruf"] is not None]
    return {"anzahl": len(zeilen), "schritte": schritte, "partner": partner, "haengen": [p for p in partner if p["haengt"]],
            "median_bis_anruf": round(median(bis_anruf), 1) if bis_anruf else None, "haengt_ab_tage": HAENGT_AB_TAGEN,
            "hinweis": "Tage seit Anlage des Vertrieblers. Ein Schritt zählt erst, wenn sein Zeitstempel vorhanden ist; Schritte, die für einen Vertriebler nicht nötig sind (Praktikant: Vertrag), werden nicht mitgezählt."}
