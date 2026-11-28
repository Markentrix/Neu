"""Zeiterfassung je Kunde und Rentabilität: Was hat der Kunde eingebracht, was hat er an Ausgaben, KI-Kosten und Zeit gekostet?"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from psycopg import errors
from pydantic import BaseModel, Field

from . import einstellungen
from .db import tx
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin")
ARTEN = ("beratung", "einrichtung", "support", "website", "marketing", "verwaltung", "sonstiges")


class ZeitIn(BaseModel):
    datum: date
    minuten: int = Field(ge=1, le=1440)
    taetigkeit: str = Field(default="", max_length=300)
    art: str = "sonstiges"


def _kunde(cur, kid: str):
    try:
        cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Kunde nicht gefunden.")
    if not cur.fetchone():
        raise HTTPException(404, "Kunde nicht gefunden.")


@router.post("/kunden/{kid}/zeit")
def erfassen(kid: str, d: ZeitIn, user: dict = Depends(require_admin)):
    if d.art not in ARTEN:
        raise HTTPException(422, "Unbekannte Art.")
    if d.datum > date.today():
        raise HTTPException(422, "Zeit kann nur für heute oder früher erfasst werden.")
    with tx("admin") as cur:
        _kunde(cur, kid)
        cur.execute("INSERT INTO zeiteintraege (kunden_id, datum, minuten, taetigkeit, art, von) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id", (kid, d.datum, d.minuten, d.taetigkeit.strip() or None, d.art, user["email"]))
        return {"id": str(cur.fetchone()["id"])}


@router.get("/kunden/{kid}/zeit")
def liste(kid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        _kunde(cur, kid)
        cur.execute("SELECT id, datum, minuten, taetigkeit, art, von FROM zeiteintraege WHERE kunden_id=%s ORDER BY datum DESC, erstellt_am DESC LIMIT 100", (kid,))
        eintraege = cur.fetchall()
        cur.execute("SELECT art, sum(minuten)::int AS m FROM zeiteintraege WHERE kunden_id=%s GROUP BY art ORDER BY 2 DESC", (kid,))
        arten = cur.fetchall()
    return {"eintraege": eintraege, "arten": arten, "gesamt_minuten": sum(a["m"] for a in arten)}


@router.delete("/zeit/{zid}")
def loeschen(zid: str, user: dict = Depends(require_admin)):
    try:
        with tx("admin") as cur:
            cur.execute("DELETE FROM zeiteintraege WHERE id=%s RETURNING kunden_id", (zid,))
            r = cur.fetchone()
            if not r:
                raise HTTPException(404, "Eintrag nicht gefunden.")
            audit(cur, user, "zeit_geloescht", r["kunden_id"])
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Eintrag nicht gefunden.")
    return {"ok": True}


class SatzIn(BaseModel):
    stundensatz_eur: float = Field(ge=0, le=1000)


@router.get("/stundensatz")
def satz_lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return {"stundensatz_eur": float(einstellungen.lesen(cur, "intern").get("stundensatz_eur", 0) or 0)}


@router.put("/stundensatz")
def satz_setzen(d: SatzIn, user: dict = Depends(require_admin)):
    """Interner Stundensatz für die Rentabilität (nur Rechenwert, erscheint nirgends beim Kunden). 0 = nicht angegeben."""
    with tx("admin") as cur:
        alt = einstellungen.lesen(cur, "intern")
        einstellungen.schreiben(cur, "intern", {**alt, "stundensatz_eur": d.stundensatz_eur})
        audit(cur, user, "stundensatz_gesetzt", None, {"stundensatz_eur": d.stundensatz_eur})
    return {"stundensatz_eur": d.stundensatz_eur}


SQL = """
SELECT k.id, k.firma, k.kundennummer, k.status,
  coalesce((SELECT sum(b.netto_cent) FROM belege b WHERE b.kunden_id=k.id AND b.art='rechnung' AND b.nummer IS NOT NULL AND b.status<>'entwurf' AND b.datum >= current_date - make_interval(months => %(m)s)), 0)::bigint AS einnahmen_cent,
  coalesce((SELECT sum(a.netto_cent) FROM ausgaben a WHERE a.kunden_id=k.id AND a.datum >= current_date - make_interval(months => %(m)s)), 0)::bigint AS ausgaben_cent,
  coalesce((SELECT round(sum(c.kosten_cent)) FROM kosten_log c WHERE c.kunden_id=k.id AND c.zeit >= now() - make_interval(months => %(m)s)), 0)::bigint AS ki_cent,
  coalesce((SELECT sum(z.minuten) FROM zeiteintraege z WHERE z.kunden_id=k.id AND z.datum >= current_date - make_interval(months => %(m)s)), 0)::int AS minuten
FROM kunden k WHERE k.status IN ('aktiv','onboarding','gekuendigt') %(wo)s ORDER BY k.firma LIMIT 500"""


def rechnen(r: dict, satz_eur: float) -> dict:
    deckung = r["einnahmen_cent"] - r["ausgaben_cent"] - r["ki_cent"]
    zeit_kosten = round(r["minuten"] / 60 * satz_eur * 100) if satz_eur else None
    ergebnis = deckung - zeit_kosten if zeit_kosten is not None else None
    ertrag_std = round(deckung / (r["minuten"] / 60)) if r["minuten"] >= 30 else None   # erst ab einer halben Stunde aussagekräftig
    return {**r, "id": str(r["id"]), "deckung_cent": deckung, "zeit_kosten_cent": zeit_kosten, "ergebnis_cent": ergebnis, "ertrag_pro_stunde_cent": ertrag_std,
            "ampel": None if ergebnis is None else ("rot" if ergebnis < 0 else "gruen")}


def _laden(cur, monate: int, kid: str | None = None) -> dict:
    satz = float(einstellungen.lesen(cur, "intern").get("stundensatz_eur", 0) or 0)
    cur.execute(SQL.replace("%(wo)s", "AND k.id = %(kid)s" if kid else ""), {"m": monate, "kid": kid})
    zeilen = [rechnen(r, satz) for r in cur.fetchall()]
    return {"monate": monate, "stundensatz_eur": satz, "kunden": zeilen}


@router.get("/kunden/{kid}/rentabilitaet")
def kunde_rentabilitaet(kid: str, monate: int = 12, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        _kunde(cur, kid)
        d = _laden(cur, max(1, min(monate, 60)), kid)
    return {**{k: v for k, v in d.items() if k != "kunden"}, "kunde": d["kunden"][0] if d["kunden"] else None}


@router.get("/rentabilitaet")
def alle(monate: int = 12, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        d = _laden(cur, max(1, min(monate, 60)))
    d["kunden"].sort(key=lambda x: (x["ergebnis_cent"] if x["ergebnis_cent"] is not None else x["deckung_cent"]))
    return d
