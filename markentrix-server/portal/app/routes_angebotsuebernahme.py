"""Admin: offene Übernahmen angenommener Zusatzangebote (Umsetzung zuordnen oder begründet verneinen)."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from . import angebotsuebernahme
from .db import tx
from .security import require_admin

router = APIRouter(prefix="/api/admin")


class AbschlussIn(BaseModel):
    entscheidung: str = Field(pattern="^(bestehender_auftrag|neuer_auftrag|keine_umsetzung)$")
    auftrag_id: str | None = Field(default=None, max_length=50)
    buchung_ids: list[str] = Field(default_factory=list, max_length=50)
    begruendung: str = Field(default="", max_length=1000)
    titel: str | None = Field(default=None, max_length=200)


@router.get("/angebot-uebernahmen")
def liste(status: str = "offen", user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("""SELECT u.*, k.firma FROM angebot_uebernahmen u JOIN kunden k ON k.id=u.kunden_id WHERE (%s='alle' OR u.status=%s) ORDER BY u.frist, u.angenommen_am LIMIT 200""", (status, status))
        return cur.fetchall()


@router.post("/angebot-uebernahmen/{uid}/abschliessen")
def abschliessen(uid: str, data: AbschlussIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return angebotsuebernahme.abschliessen(cur, user, uid, data.entscheidung, data.auftrag_id, data.buchung_ids, data.begruendung, data.titel)
