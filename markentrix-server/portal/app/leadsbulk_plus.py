"""Weitere Sammelaktionen für Leads im Admin: Wiedervorlage setzen und Closer zuordnen (ausgewählte Leads)."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import terminpruefung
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
            if d.wert:        # N07: vorher für jeden Lead prüfen, ob der Closer die vorhandenen Gespräche übernehmen kann – ein Konflikt stoppt die ganze Aktion
                terminpruefung.sperre(cur)
                cur.execute(f"SELECT id, firma FROM leads WHERE id = ANY(%s::uuid[]) AND {OFFEN}", (d.ids,))
                probleme = []
                for l in cur.fetchall():
                    k = terminpruefung.konflikte(cur, l["id"], d.wert)
                    if k:
                        probleme.append(f"{l['firma']} ({k[0]['wann']} {k[0]['grund']})")
                if probleme:
                    raise HTTPException(409, "Nicht zugeteilt, weil der Closer Gespräche nicht übernehmen kann: " + "; ".join(probleme[:5]) + (" …" if len(probleme) > 5 else "") + ". Bitte einzeln zuteilen.")
            cur.execute(f"UPDATE leads SET closer_id=%s WHERE id = ANY(%s::uuid[]) AND {OFFEN}", (d.wert or None, d.ids))
            anzahl = cur.rowcount
            if d.wert:
                from . import closerablauf
                for lid in d.ids:
                    closerablauf.termin_zuordnen(cur, lid)
        n = anzahl if d.aktion == "closer" else cur.rowcount
        audit(cur, user, "leads_bulk_plus", None, {"aktion": d.aktion, "wert": d.wert, "anzahl": n})
    return {"geaendert": n}
