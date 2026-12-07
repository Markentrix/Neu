"""Weitere Sammelaktionen für Leads im Admin: Wiedervorlage setzen und Closer zuordnen (ausgewählte Leads)."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .db import tx
from .security import audit, require_admin

admin = APIRouter(prefix="/api/admin/leads")
OFFEN = "status NOT IN ('gewonnen','verloren','gesperrt','tot','consent_ausstehend')"


class PlusIn(BaseModel):
    aktion: str                                   # wiedervorlage | closer
    wert: str | None = None                       # Datum JJJJ-MM-TT bzw. Vertriebler-ID (leer = Closer entfernen)
    ids: list[str] = Field(min_length=1, max_length=500)


@admin.post("/bulk-plus")
def bulk_plus(d: PlusIn, user: dict = Depends(require_admin)):
    if d.aktion not in ("wiedervorlage", "closer"):
        raise HTTPException(400, "Unbekannte Aktion.")
    with tx("admin") as cur:
        if d.aktion == "wiedervorlage":
            try:
                tag = date.fromisoformat(d.wert or "")
            except ValueError:
                raise HTTPException(400, "Datum bitte als JJJJ-MM-TT angeben.")
            if not date.today() <= tag <= date.today() + timedelta(days=365):
                raise HTTPException(400, "Das Datum muss in den nächsten 12 Monaten liegen.")
            cur.execute(f"UPDATE leads SET wiedervorlage_am=%s WHERE id = ANY(%s::uuid[]) AND {OFFEN}", (tag, d.ids))
        else:
            if d.wert:
                cur.execute("SELECT unterrolle, status FROM vertriebspartner WHERE id=%s", (d.wert,))
                p = cur.fetchone()
                if not p or p["status"] != "aktiv":
                    raise HTTPException(400, "Vertriebler nicht gefunden oder nicht aktiv.")
                if p["unterrolle"] == "setter":
                    raise HTTPException(400, "Dieser Vertriebler ist Setter. Als Closer sind nur Closer oder „beides“ möglich.")
            cur.execute(f"UPDATE leads SET closer_id=%s WHERE id = ANY(%s::uuid[]) AND {OFFEN}", (d.wert or None, d.ids))
        n = cur.rowcount
        audit(cur, user, "leads_bulk_plus", None, {"aktion": d.aktion, "wert": d.wert, "anzahl": n})
    return {"geaendert": n}
