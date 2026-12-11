"""Gesprächsbogen je Lead: Admin (jeder Lead) und Vertriebler (nur eigene Leads)."""
import uuid

from fastapi import APIRouter, Depends, HTTPException

from . import gespraechsbogen as gb
from .db import tx
from .routes_vertrieb import eigener_lead
from .security import audit, require_admin, require_vertrieb

admin = APIRouter(prefix="/api/admin/leads")
vertrieb = APIRouter(prefix="/api/vertrieb/leads")


def _id(v: str) -> str:
    try:
        return str(uuid.UUID(str(v)))
    except ValueError:
        raise HTTPException(404, "Lead nicht gefunden.")


def _admin_lead(cur, lid: str):
    cur.execute("SELECT 1 FROM leads WHERE id=%s", (lid,))
    if not cur.fetchone():
        raise HTTPException(404, "Lead nicht gefunden.")


@admin.get("/{lid}/gespraechsbogen")
def admin_lesen(lid: str, user: dict = Depends(require_admin)):
    lid = _id(lid)
    with tx("system") as cur:
        _admin_lead(cur, lid)
        return gb.lesen(cur, lid)


@admin.put("/{lid}/gespraechsbogen")
def admin_speichern(lid: str, daten: dict, user: dict = Depends(require_admin)):
    lid = _id(lid)
    with tx("system") as cur:
        _admin_lead(cur, lid)
        r = gb.speichern(cur, lid, daten, user["email"])
        audit(cur, user, "lead_gespraechsbogen", None, {"id": lid, "beantwortet": r["beantwortet"]})
    return r


@vertrieb.get("/{lid}/gespraechsbogen")
def vertrieb_lesen(lid: str, user: dict = Depends(require_vertrieb)):
    lid = _id(lid)
    with tx("system") as cur:
        eigener_lead(cur, lid, user["vertriebspartner_id"])
        r = gb.lesen(cur, lid)
        cur.execute("SELECT unterrolle FROM vertriebspartner WHERE id=%s", (user["vertriebspartner_id"],))
        me = cur.fetchone()
        r["pflicht_aktiv"] = bool(me and me["unterrolle"] == "setter")   # nur der Setter muss vor dem Termin die Pflichtfragen haben
        return r


@vertrieb.put("/{lid}/gespraechsbogen")
def vertrieb_speichern(lid: str, daten: dict, user: dict = Depends(require_vertrieb)):
    lid = _id(lid)
    with tx("system") as cur:
        eigener_lead(cur, lid, user["vertriebspartner_id"])
        r = gb.speichern(cur, lid, daten, user["email"])
        audit(cur, user, "lead_gespraechsbogen", None, {"id": lid, "beantwortet": r["beantwortet"]})
    return r
