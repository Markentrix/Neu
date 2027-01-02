"""Admin-Endpunkte für offene Abrechnungsklärungen (Nachberechnung, Plan bei Leistungsende)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import abrechnungsklaerung
from .db import tx
from .security import darf_bereich, require_admin

router = APIRouter(prefix="/api/admin")


class EntscheidungIn(BaseModel):
    entscheidung: str = Field(max_length=30)
    begruendung: str = Field(max_length=1000)


def _finanzen(user: dict) -> None:
    if not darf_bereich(user, "finanzen"):
        raise HTTPException(403, "Kein Zugriff auf Abrechnung.")


@router.get("/abrechnung-klaerungen")
def liste(status: str = "offen", user: dict = Depends(require_admin)):
    _finanzen(user)
    with tx("admin") as cur:
        cur.execute("""SELECT a.id, a.art, a.status, a.kunden_id, k.firma, a.plan_id, p.titel AS plan, a.periode_start, a.wirksam_ab, a.grund, a.zustaendig, a.frist,
                              a.entscheidung, a.begruendung, a.geklaert_von, a.geklaert_am
                       FROM abrechnung_klaerungen a JOIN kunden k ON k.id=a.kunden_id JOIN abrechnungsplaene p ON p.id=a.plan_id
                       WHERE (%s='alle' OR a.status=%s) ORDER BY a.frist NULLS LAST, a.erstellt_am LIMIT 200""", (status, status))
        return {"klaerungen": cur.fetchall()}


@router.post("/abrechnung-klaerungen/{kid}/entscheiden")
def entscheiden(kid: str, data: EntscheidungIn, user: dict = Depends(require_admin)):
    _finanzen(user)
    try:
        with tx("admin") as cur:
            return abrechnungsklaerung.entscheiden(cur, user, kid, data.entscheidung, data.begruendung)
    except HTTPException:
        raise
    except Exception as e:  # ungültige ID
        if "invalid input syntax" in str(e):
            raise HTTPException(404, "Klärung nicht gefunden.")
        raise
