"""Postfach-Anbindung (IMAP, nur lesend) einrichten, testen, abrufen und unzugeordnete Mails zuordnen. Standard: aus."""
import re

from fastapi import APIRouter, Depends, HTTPException
from psycopg import errors
from pydantic import BaseModel, Field

from . import config, einstellungen, mailer, postfach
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
    kundennummer: str | None = Field(default=None, max_length=40)


@router.post("/postfach/{pid}/zuordnen")
def zuordnen(pid: int, d: ZuordnenIn, user: dict = Depends(require_admin)):
    if [bool(d.kunden_id), bool(d.lead_id), bool(d.kundennummer)].count(True) != 1:
        raise HTTPException(422, "Bitte genau einen Kunden oder einen Lead angeben.")
    try:
        with tx("admin") as cur:
            if d.kundennummer:
                cur.execute("SELECT id FROM kunden WHERE kundennummer=%s", (d.kundennummer.strip(),))
                r = cur.fetchone()
                if not r:
                    raise HTTPException(404, "Kunde nicht gefunden.")
                d.kunden_id = str(r["id"])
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


@router.get("/kunden/{kid}/postfach")
def kunde_eingang(kid: str, user: dict = Depends(require_admin)):
    return _eingang("kunden_id", kid)


@router.get("/leads/{lid}/postfach")
def lead_eingang(lid: str, user: dict = Depends(require_admin)):
    return _eingang("lead_id", lid)


def _eingang(spalte: str, oid: str):
    try:
        with tx("admin") as cur:
            cur.execute(f"SELECT id, zeit, absender, betreff, vorschau, art FROM postfach_eingang WHERE {spalte}=%s ORDER BY zeit DESC LIMIT 30", (oid,))
            return cur.fetchall()
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Nicht gefunden.")


class AntwortIn(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    betreff: str | None = Field(default=None, max_length=200)


@router.post("/postfach/{pid}/antworten")
def antworten(pid: int, d: AntwortIn, user: dict = Depends(require_admin)):
    """Antwort auf eine eingegangene Mail. Geht an den Absender, landet im Mail-Verlauf der Akte. Rückläufer-Einträge kann man nicht beantworten."""
    with tx("admin") as cur:
        cur.execute("SELECT absender, betreff, art, kunden_id, lead_id FROM postfach_eingang WHERE id=%s", (pid,))
        e = cur.fetchone()
    if not e:
        raise HTTPException(404, "Eintrag nicht gefunden.")
    if e["art"] != "eingang":
        raise HTTPException(400, "Auf Rückläufer kann man nicht antworten.")
    betreff = (d.betreff or "").strip() or ("Re: " + re.sub(r"^(re|aw):\s*", "", e["betreff"] or "Ihre Nachricht", flags=re.I))
    text = d.text.strip() + "\n\nMit freundlichen Grüßen\nIhr Markentrix-Team"
    ok, grund = mailer.senden(e["absender"], betreff, text, kunden_id=e["kunden_id"], lead_id=e["lead_id"], art="antwort")
    if not ok:
        raise HTTPException(502, "Die Mail konnte nicht gesendet werden: " + grund)
    with tx("admin") as cur:
        audit(cur, user, "postfach_antwort", e["kunden_id"], {"eintrag": pid})
    return {"ok": True}
