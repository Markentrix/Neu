"""Kundenportal: Zahlungsstand einer Rechnung (offen, bisherige Zahlungen, Bankverbindung) und die E-Rechnung (ZUGFeRD-XML)."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from psycopg import errors

from . import belege, rechtstexte
from .db import tx
from .security import require_inhaber_oder_buero

router = APIRouter(prefix="/api/kunde")


def _beleg(cur, bid, kid):
    try:
        cur.execute("SELECT id, art, nummer, status, brutto_cent, faellig_am, storno_von, rechnungsart FROM belege WHERE id=%s AND kunden_id=%s AND status <> 'entwurf'", (bid, kid))
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Beleg nicht gefunden.")
    b = cur.fetchone()
    if not b or b["art"] != "rechnung":
        raise HTTPException(404, "Rechnung nicht gefunden.")
    return b


@router.get("/belege/{bid}/zahlung")
def zahlung(bid: str, user: dict = Depends(require_inhaber_oder_buero)):
    f = rechtstexte.firma_system()
    with tx("kunde", user["kunden_id"]) as cur:
        b = _beleg(cur, bid, user["kunden_id"])
    with tx("system") as cur:
        cur.execute("SELECT betrag_cent, datum FROM beleg_zahlungen WHERE beleg_id=%s ORDER BY datum, erstellt_am", (bid,))
        liste = cur.fetchall()
    bezahlt = sum(z["betrag_cent"] for z in liste)
    return {"nummer": b["nummer"], "brutto_cent": b["brutto_cent"], "bezahlt_cent": bezahlt, "offen_cent": 0 if b["status"] in ("bezahlt", "storniert") or b["storno_von"] else max(0, b["brutto_cent"] - bezahlt),
            "faellig_am": b["faellig_am"], "status": b["status"], "zahlungen": liste,
            "empfaenger": f.get("name"), "iban": f.get("iban"), "bic": f.get("bic"), "verwendungszweck": b["nummer"]}


@router.get("/belege/{bid}/xml")
def e_rechnung(bid: str, user: dict = Depends(require_inhaber_oder_buero)):
    f = rechtstexte.firma_system()
    with tx("kunde", user["kunden_id"]) as cur:
        b = _beleg(cur, bid, user["kunden_id"])
        xml, fehlt = belege.e_rechnung_xml(cur, bid, f)
    if not xml:
        raise HTTPException(400, "Für diese Rechnung gibt es keine E-Rechnung: " + "; ".join(fehlt))
    return Response(xml, media_type="application/xml", headers={"Content-Disposition": f'attachment; filename="{b["nummer"]}.xml"'})
