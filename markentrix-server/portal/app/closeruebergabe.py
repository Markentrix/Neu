"""Übergabe Setter → Closer: Auswahl der Closer und Ein-/Ausschalten. Das Übergeben selbst (POST /api/vertrieb/leads/{id}/uebergabe) liegt in routes_leadtermin.py, weil dort auch Termin und Mails zusammenlaufen.
Der Setter übergibt einen Lead mit Zusammenfassung an einen Closer.
Weil die Zuordnung die Provisionsaufteilung beeinflusst, ist die Funktion standardmäßig aus (Admin → Einstellungen → „Übergabe an Closer“)."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from . import einstellungen
from .db import tx
from .security import audit, require_admin, require_vertrieb

router = APIRouter(prefix="/api/vertrieb")
admin = APIRouter(prefix="/api/admin/einstellungen")


def aktiv(cur) -> bool:
    return bool((einstellungen.lesen(cur, "uebergabe") or {}).get("aktiv"))


@router.get("/uebergabe")
def status(user: dict = Depends(require_vertrieb)):
    """Ist die Übergabe an? Dazu die Closer, an die man übergeben kann (nur Namen)."""
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        cur.execute("SELECT unterrolle FROM vertriebspartner WHERE id=%s", (pid,))
        me = cur.fetchone()
        if not aktiv(cur) or not me or me["unterrolle"] not in ("setter", "beides"):
            return {"aktiv": False, "closer": []}
        cur.execute("""SELECT v.id, v.name FROM vertriebspartner v WHERE v.status='aktiv' AND v.unterrolle IN ('closer','beides') AND v.id<>%s
                       AND EXISTS (SELECT 1 FROM benutzer b WHERE b.vertriebspartner_id=v.id AND b.aktiv AND b.passwort_hash IS NOT NULL) ORDER BY v.name""", (pid,))
        return {"aktiv": True, "closer": cur.fetchall()}


@admin.get("/uebergabe")
def lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return {"aktiv": aktiv(cur)}


class AktivIn(BaseModel):
    aktiv: bool


@admin.put("/uebergabe")
def speichern(d: AktivIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "uebergabe", {"aktiv": d.aktiv})
        audit(cur, user, "einstellungen_uebergabe", None, {"aktiv": d.aktiv})
    return {"ok": True}
