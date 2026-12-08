"""Admin: Reaktionszeiten für Kundenanfragen (Ampel, Auswertung, Einstellungen)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import einstellungen, sla
from .db import tx
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin/sla")


@router.get("")
def uebersicht(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        c = sla.cfg(cur)
        cur.execute("SELECT code, name FROM produkte WHERE code IN (SELECT paket_code FROM kunden WHERE paket_code IS NOT NULL) ORDER BY name")
        pakete = cur.fetchall()
        offen = sla.offene(cur, c)
        a30 = sla.auswertung(cur, c, None, None)
    return {"einstellungen": c, "pakete": pakete, "auswertung_90_tage": a30,
            "offen": [{"id": r["id"], "betreff": r["betreff"], "firma": r["firma"], "kunden_id": r["kunden_id"], "frist": r["frist"], "rest_min": r["rest_min"], "ampel": r["ampel"], "stunden": r["stunden"]} for r in offen][:50]}


class SlaIn(BaseModel):
    alarm: bool = False
    im_bericht: bool = False
    stunden_standard: float = Field(default=8, ge=0.5, le=80)
    pakete: dict[str, float] = Field(default_factory=dict, max_length=40)
    von: int = Field(default=8, ge=0, le=22)
    bis: int = Field(default=17, ge=1, le=24)
    alarm_vorlauf_min: int = Field(default=120, ge=0, le=1440)


@router.put("/einstellungen")
def speichern(data: SlaIn, user: dict = Depends(require_admin)):
    if data.bis <= data.von:
        raise HTTPException(400, "Das Ende der Arbeitszeit muss nach dem Beginn liegen.")
    if any(not 0.5 <= v <= 80 or len(k) > 40 for k, v in data.pakete.items()):
        raise HTTPException(400, "Reaktionszeit je Paket: 0,5 bis 80 Arbeitsstunden.")
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "sla", data.model_dump())
        audit(cur, user, "einstellungen_sla", None, {"alarm": data.alarm, "im_bericht": data.im_bericht})
    return {"ok": True}
