"""Postfach-Anbindung (IMAP, nur lesend) einrichten, testen, abrufen und unzugeordnete Mails zuordnen. Standard: aus."""
from fastapi import APIRouter, Depends, HTTPException
from psycopg import errors
from pydantic import BaseModel, Field

from . import config, einstellungen, postfach
from .db import tx
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin")


class PostfachIn(BaseModel):
    aktiv: bool = False
    host: str = Field(default="", max_length=253)
    port: int = Field(default=993, ge=1, le=65535)
    benutzer: str = Field(default="", max_length=254)
    passwort: str = Field(default="", max_length=300)
    ordner: str = Field(default="INBOX", max_length=100)


def _oeffentlich(c: dict) -> dict:
    return {"aktiv": bool(c.get("aktiv")), "host": c.get("host", ""), "port": c.get("port", 993), "benutzer": c.get("benutzer", ""), "ordner": c.get("ordner", "INBOX"),
            "passwort_gesetzt": bool(c.get("passwort_verschluesselt")), "letzter_abruf": c.get("letzter_abruf"), "letzter_fehler": c.get("letzter_fehler")}


@router.get("/postfach/einstellungen")
def lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return _oeffentlich(einstellungen.lesen(cur, "postfach"))


@router.put("/postfach/einstellungen")
def speichern(d: PostfachIn, user: dict = Depends(require_admin)):
    if not config.PORTAL_SECRET:
        raise HTTPException(500, "PORTAL_SECRET fehlt in der .env.")
    with tx("admin") as cur:
        alt = einstellungen.lesen(cur, "postfach")
        neu = {"aktiv": d.aktiv, "host": d.host.strip(), "port": d.port, "benutzer": d.benutzer.strip(), "ordner": d.ordner.strip() or "INBOX",
               "passwort_verschluesselt": einstellungen.verschluesseln(d.passwort) if d.passwort else alt.get("passwort_verschluesselt", ""),
               "letzter_abruf": alt.get("letzter_abruf"), "letzter_fehler": alt.get("letzter_fehler")}
        if neu["aktiv"] and not (neu["host"] and neu["benutzer"] and neu["passwort_verschluesselt"]):
            raise HTTPException(422, "Zum Einschalten bitte Server, Benutzer und Passwort eintragen.")
        einstellungen.schreiben(cur, "postfach", neu)
        audit(cur, user, "postfach_einstellungen", None, {"aktiv": neu["aktiv"], "host": neu["host"]})
    return _oeffentlich(neu)


def abruf_ausfuehren(verbinden=None, nur_testen: bool = False) -> dict:
    """Wird vom Job und vom Knopf genutzt. Merkt sich Zeitpunkt und Fehler."""
    from datetime import datetime, timezone
    with tx("system") as cur:
        c = einstellungen.lesen(cur, "postfach")
    if not c.get("host"):
        raise HTTPException(422, "Das Postfach ist noch nicht eingerichtet.")
    try:
        if nur_testen:
            k = (verbinden or postfach._verbinden)(c)
            k.select(c.get("ordner") or "INBOX", readonly=True)
            k.logout()
            ergebnis, fehler = {"ok": True}, None
        else:
            ergebnis, fehler = postfach.abrufen(c, verbinden), None
    except Exception as e:  # noqa: BLE001
        ergebnis, fehler = None, (str(e) or e.__class__.__name__)[:200]
    with tx("system") as cur:
        c2 = einstellungen.lesen(cur, "postfach")
        if not nur_testen:
            c2["letzter_abruf"] = datetime.now(timezone.utc).isoformat()
        c2["letzter_fehler"] = fehler
        einstellungen.schreiben(cur, "postfach", c2)
    if fehler:
        raise HTTPException(502, "Das Postfach hat sich nicht öffnen lassen: " + fehler)
    return ergebnis


@router.post("/postfach/testen")
def testen(user: dict = Depends(require_admin)):
    return abruf_ausfuehren(nur_testen=True)


@router.post("/postfach/abrufen")
def abrufen(user: dict = Depends(require_admin)):
    return abruf_ausfuehren()


@router.get("/postfach/offen")
def offen(user: dict = Depends(require_admin)):
    """Mails, die keinem Kunden und keinem Lead zugeordnet werden konnten."""
    with tx("admin") as cur:
        cur.execute("SELECT id, zeit, absender, betreff, vorschau, art FROM postfach_eingang WHERE kunden_id IS NULL AND lead_id IS NULL ORDER BY zeit DESC LIMIT 50")
        return cur.fetchall()


class ZuordnenIn(BaseModel):
    kunden_id: str | None = None
    lead_id: str | None = None


@router.post("/postfach/{pid}/zuordnen")
def zuordnen(pid: int, d: ZuordnenIn, user: dict = Depends(require_admin)):
    if bool(d.kunden_id) == bool(d.lead_id):
        raise HTTPException(422, "Bitte genau einen Kunden oder einen Lead angeben.")
    try:
        with tx("admin") as cur:
            cur.execute("UPDATE postfach_eingang SET kunden_id=%s, lead_id=%s WHERE id=%s AND kunden_id IS NULL AND lead_id IS NULL RETURNING id", (d.kunden_id, d.lead_id, pid))
            if not cur.fetchone():
                raise HTTPException(404, "Eintrag nicht gefunden oder schon zugeordnet.")
            audit(cur, user, "postfach_zugeordnet", d.kunden_id, {"eintrag": pid})
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Kunde oder Lead nicht gefunden.")
    except errors.ForeignKeyViolation:
        raise HTTPException(404, "Kunde oder Lead nicht gefunden.")
    return {"ok": True}


@router.delete("/postfach/{pid}")
def loeschen(pid: int, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("DELETE FROM postfach_eingang WHERE id=%s RETURNING 1", (pid,))
        if not cur.fetchone():
            raise HTTPException(404, "Eintrag nicht gefunden.")
        audit(cur, user, "postfach_geloescht", None, {"eintrag": pid})
    return {"ok": True}
