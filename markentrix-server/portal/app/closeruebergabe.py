"""Übergabe Setter → Closer: Der Setter übergibt einen Lead mit Zusammenfassung an einen Closer.
Weil die Zuordnung die Provisionsaufteilung beeinflusst, ist die Funktion standardmäßig aus (Admin → Einstellungen → „Übergabe an Closer“)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import closerablauf, einstellungen, push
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


class UebergabeIn(BaseModel):
    closer_id: str
    zusammenfassung: str = Field(min_length=5, max_length=1000)


@router.post("/leads/{lid}/uebergabe")
def uebergeben(lid: str, d: UebergabeIn, user: dict = Depends(require_vertrieb)):
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        if not aktiv(cur):
            raise HTTPException(403, "Die Übergabe an Closer ist nicht eingeschaltet.")
        cur.execute("SELECT unterrolle, name FROM vertriebspartner WHERE id=%s", (pid,))
        me = cur.fetchone()
        if not me or me["unterrolle"] not in ("setter", "beides"):
            raise HTTPException(403, "Nur Setter können Leads übergeben.")
        cur.execute("SELECT id, firma, closer_id, status FROM leads WHERE id=%s AND vertriebspartner_id=%s", (lid, pid))
        l = cur.fetchone()
        if not l:
            raise HTTPException(404, "Lead nicht gefunden.")
        if l["status"] in ("gewonnen", "verloren", "tot", "gesperrt", "consent_ausstehend"):
            raise HTTPException(400, "Dieser Lead ist abgeschlossen oder gesperrt.")
        cur.execute("SELECT name FROM vertriebspartner WHERE id=%s AND status='aktiv' AND unterrolle IN ('closer','beides') AND id<>%s", (d.closer_id, pid))
        c = cur.fetchone()
        if not c:
            raise HTTPException(400, "Dieser Closer ist nicht verfügbar.")
        cur.execute("UPDATE leads SET closer_id=%s, closer_zugeteilt_am=now(), closer_gesehen_am=NULL, uebergabe_erinnert=false WHERE id=%s", (d.closer_id, lid))
        termine = closerablauf.termin_zuordnen(cur, lid)
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,%s)", (lid, f"Übergabe an {c['name']}: {d.zusammenfassung.strip()}", user["email"]))
        ids = push.partner(cur, d.closer_id)
        audit(cur, user, "lead_uebergeben", None, {"lead": lid, "closer": d.closer_id})
    push.senden(ids, "Neue Übergabe", f"{me['name']} übergibt dir {l['firma']}. Die Zusammenfassung steht im Lead." + (" Der Gesprächstermin ist in deinem Kalender." if termine else ""), "/vertrieb#lead/" + lid, "uebergabe")
    return {"ok": True, "closer": c["name"], "termine": termine}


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
