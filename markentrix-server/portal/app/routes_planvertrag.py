"""Vertragslaufzeit und Preisänderung am Wartungsplan (Admin)."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import planvertrag
from .db import tx
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin/abrechnungsplaene")


def _plan(cur, pid):
    try:
        cur.execute("SELECT id, kunden_id FROM abrechnungsplaene WHERE id=%s FOR UPDATE", (pid,))
    except Exception:
        raise HTTPException(404, "Plan nicht gefunden.")
    p = cur.fetchone()
    if not p:
        raise HTTPException(404, "Plan nicht gefunden.")
    return p


class VertragIn(BaseModel):
    beginn: date | None = None
    laufzeit_monate: int | None = Field(default=None, ge=1, le=60)
    verlaengerung: bool = False


@router.put("/{pid}/vertrag")
def vertrag(pid: str, data: VertragIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        p = _plan(cur, pid)
        planvertrag.vertrag_setzen(cur, pid, data.beginn, data.laufzeit_monate, data.verlaengerung)
        audit(cur, user, "abrechnungsplan_vertrag", p["kunden_id"], {"laufzeit_monate": data.laufzeit_monate, "verlaengerung": data.verlaengerung})
    return {"ok": True}


class PreisIn(BaseModel):
    ab: date
    prozent: float = Field(ge=-50, le=50)


@router.put("/{pid}/preisaenderung")
def preis_vormerken(pid: str, data: PreisIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        p = _plan(cur, pid)
        planvertrag.preis_vormerken(cur, pid, data.ab, data.prozent)
        audit(cur, user, "abrechnungsplan_preis_vorgemerkt", p["kunden_id"], {"ab": str(data.ab), "prozent": data.prozent})
    return {"ok": True}


@router.post("/{pid}/preisaenderung/freigeben")
def preis_freigeben(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        p = _plan(cur, pid)
        planvertrag.preis_freigeben(cur, pid, user.get("email") or "admin")
        audit(cur, user, "abrechnungsplan_preis_freigegeben", p["kunden_id"], {})
    return {"ok": True}


@router.delete("/{pid}/preisaenderung")
def preis_entfernen(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        p = _plan(cur, pid)
        planvertrag.preis_entfernen(cur, pid)
        audit(cur, user, "abrechnungsplan_preis_entfernt", p["kunden_id"], {})
    return {"ok": True}
