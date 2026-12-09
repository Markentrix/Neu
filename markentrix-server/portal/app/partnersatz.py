"""Persönlicher Provisionssatz je Vertriebler (Jahr 1 = Vertragsmonate 1–12, Jahr 2 = 13–24). Leer = Standardregel unter Preise & Konditionen.
Gilt für den Vertriebler am Kunden (bei Setter/Closer-Aufteilung für die gesamte Provision, die dann wie gewohnt geteilt wird) und nur für künftig berechnete Monate:
bereits berechnete Provisionen bleiben unverändert. Jede Änderung steht im Protokoll. Ab Monat 25 gilt weiter die Standardregel.
Der Satz muss zum Handelsvertretervertrag passen: abweichende Sätze dort festhalten."""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .db import tx
from .security import audit, require_admin, require_vertrieb, require_voll

admin = APIRouter(prefix="/api/admin/vertrieb/partner")
vertrieb = APIRouter(prefix="/api/vertrieb")


def _standard(cur) -> dict:
    cur.execute("SELECT von_monat, bis_monat, prozent FROM provisionsregeln WHERE art='laufend' AND status='freigegeben' ORDER BY von_monat")
    r = cur.fetchall()
    def holen(monat):
        for x in r:
            if x["von_monat"] <= monat and (x["bis_monat"] is None or x["bis_monat"] >= monat):
                return float(x["prozent"])
        return None
    return {"j1": holen(1), "j2": holen(13)}


class SatzIn(BaseModel):
    j1: float | None = Field(default=None, ge=0, le=100)
    j2: float | None = Field(default=None, ge=0, le=100)
    notiz: str | None = Field(default=None, max_length=300)


@admin.get("/{pid}/provisionssatz")
def lesen(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("SELECT provision_j1 AS j1, provision_j2 AS j2, provision_notiz AS notiz, provision_geaendert_am AS geaendert FROM vertriebspartner WHERE id::text=%s", (pid,))
        p = cur.fetchone()
        if not p:
            raise HTTPException(404, "Nicht gefunden.")
        std = _standard(cur)
    return {"j1": None if p["j1"] is None else float(p["j1"]), "j2": None if p["j2"] is None else float(p["j2"]), "notiz": p["notiz"], "geaendert": p["geaendert"], "standard": std}


@admin.put("/{pid}/provisionssatz")
def setzen(pid: str, d: SatzIn, user: dict = Depends(require_voll)):
    """Leere Felder = Standard. Wirkt nur auf noch nicht berechnete Monate."""
    with tx("admin") as cur:
        cur.execute("SELECT provision_j1, provision_j2 FROM vertriebspartner WHERE id::text=%s", (pid,))
        alt = cur.fetchone()
        if not alt:
            raise HTTPException(404, "Nicht gefunden.")
        cur.execute("UPDATE vertriebspartner SET provision_j1=%s, provision_j2=%s, provision_notiz=%s, provision_geaendert_am=now() WHERE id::text=%s",
                    (None if d.j1 is None else Decimal(str(d.j1)), None if d.j2 is None else Decimal(str(d.j2)), (d.notiz or "").strip() or None, pid))
        audit(cur, user, "provisionssatz_geaendert", None, {"partner": pid, "alt": [None if alt["provision_j1"] is None else float(alt["provision_j1"]), None if alt["provision_j2"] is None else float(alt["provision_j2"])], "neu": [d.j1, d.j2]})
    return {"ok": True}


@vertrieb.get("/mein-provisionssatz")
def mein_satz(user: dict = Depends(require_vertrieb)):
    """Für den Vertriebler: sein persönlicher Satz (falls vereinbart). Verbindlich ist die Abrechnung."""
    with tx("system") as cur:
        cur.execute("SELECT provision_j1 AS j1, provision_j2 AS j2 FROM vertriebspartner WHERE id=%s", (user["vertriebspartner_id"],))
        p = cur.fetchone()
        std = _standard(cur)
    j1, j2 = (None if p["j1"] is None else float(p["j1"])), (None if p["j2"] is None else float(p["j2"]))
    return {"persoenlich": j1 is not None or j2 is not None, "j1": j1 if j1 is not None else std["j1"], "j2": j2 if j2 is not None else std["j2"]}
