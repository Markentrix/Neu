"""Einarbeitungs-Prüfung: Wissenstest für Vertriebler, Einstellungen und Abnahme im Admin."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import einstellungen, pruefung, verpflichtung
from .db import tx
from .security import audit, rate_limit, require_admin, require_vertrieb

vertrieb = APIRouter(prefix="/api/vertrieb")
admin = APIRouter(prefix="/api/admin/pruefung")


class AntwortenIn(BaseModel):
    antworten: list[int] = Field(max_length=50)


@vertrieb.get("/pruefung")
def meine(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        cfg = pruefung.lesen(cur)
        cur.execute("SELECT wissenstest_bestanden_am, wissenstest_versuche, wissenstest_beste_prozent, probeanruf_abgenommen_am FROM vertriebspartner WHERE id=%s", (user["vertriebspartner_id"],))
        p = cur.fetchone()
    return {"aktiv": cfg["aktiv"], "bestehen_prozent": cfg["bestehen_prozent"], "probeanruf_pflicht": cfg["probeanruf_pflicht"],
            "bestanden": bool(p["wissenstest_bestanden_am"]), "versuche": p["wissenstest_versuche"], "beste_prozent": p["wissenstest_beste_prozent"],
            "probeanruf_abgenommen": bool(p["probeanruf_abgenommen_am"]), "fragen": pruefung.fragen_oeffentlich() if cfg["aktiv"] else []}


@vertrieb.post("/pruefung")
def abgeben(data: AntwortenIn, user: dict = Depends(require_vertrieb)):
    rate_limit("pruefung:" + str(user["vertriebspartner_id"]), 20, 3600)
    with tx("system") as cur:
        cfg = pruefung.lesen(cur)
        if not cfg["aktiv"]:
            raise HTTPException(404, "Die Prüfung ist im Moment nicht eingeschaltet.")
        r = pruefung.auswerten(data.antworten)
        ok = r["prozent"] >= cfg["bestehen_prozent"]
        cur.execute("""UPDATE vertriebspartner SET wissenstest_versuche = wissenstest_versuche + 1,
                         wissenstest_beste_prozent = greatest(coalesce(wissenstest_beste_prozent, 0), %s),
                         wissenstest_bestanden_am = CASE WHEN %s THEN coalesce(wissenstest_bestanden_am, now()) ELSE wissenstest_bestanden_am END
                       WHERE id=%s""", (r["prozent"], ok, user["vertriebspartner_id"]))
    return {**r, "bestanden": ok}


class EinstIn(BaseModel):
    aktiv: bool = False
    bestehen_prozent: int = Field(default=80, ge=50, le=100)
    probeanruf_pflicht: bool = False


@admin.get("")
def uebersicht(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cfg = pruefung.lesen(cur)
        cur.execute("""SELECT id, name, status, wissenstest_bestanden_am, wissenstest_versuche, wissenstest_beste_prozent, probeanruf_abgenommen_am, probeanruf_abgenommen_von
                       FROM vertriebspartner WHERE status IN ('aktiv','anfrage','pausiert') ORDER BY name""")
        return {**cfg, "partner": cur.fetchall(), "anzahl_fragen": len(pruefung.FRAGEN)}


@admin.put("")
def speichern(data: EinstIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "pruefung", data.model_dump())
        audit(cur, user, "pruefung_einstellung", None, data.model_dump())
    return {"ok": True}


@admin.post("/{pid}/probeanruf")
def abnehmen(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        if not verpflichtung.ok(cur, pid):
            raise HTTPException(400, "Der Vertriebler hat die Verpflichtung auf Vertraulichkeit und Datenschutz noch nicht bestätigt. Erst danach kann der Probeanruf abgenommen werden.")
        cur.execute("UPDATE vertriebspartner SET probeanruf_abgenommen_am = coalesce(probeanruf_abgenommen_am, now()), probeanruf_abgenommen_von = %s WHERE id=%s", (user.get("name") or user.get("email"), pid))
        if cur.rowcount == 0:
            raise HTTPException(404, "Vertriebler nicht gefunden.")
        audit(cur, user, "probeanruf_abgenommen", None, {"partner": pid})
    return {"ok": True}


@admin.post("/{pid}/zuruecksetzen")
def zuruecksetzen(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("""UPDATE vertriebspartner SET wissenstest_bestanden_am=NULL, wissenstest_versuche=0, wissenstest_beste_prozent=NULL,
                         probeanruf_abgenommen_am=NULL, probeanruf_abgenommen_von=NULL WHERE id=%s""", (pid,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Vertriebler nicht gefunden.")
        audit(cur, user, "pruefung_zurueckgesetzt", None, {"partner": pid})
    return {"ok": True}
