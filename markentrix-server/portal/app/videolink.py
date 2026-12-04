"""Videolink für Erstgespräche. Reihenfolge: Link am Termin, Link des Closers, Link des Setters, allgemeiner Link (Admin → Terminbuchung).
Ohne Eintrag wird nichts angezeigt oder verschickt. Der Link steht in Mail, Erinnerung, Kalendereinladung, Kalender-Abo und Übergabe."""
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .db import tx
from .security import audit, require_admin, require_vertrieb

admin = APIRouter(prefix="/api/admin/gespraeche")
vertrieb = APIRouter(prefix="/api/vertrieb")

_URL = re.compile(r"^https://[^\s<>\"']{4,290}$")


def pruefen(u: str | None) -> str:
    """Leer ist erlaubt (Link entfernen). Sonst nur https ohne Leerzeichen."""
    u = (u or "").strip()
    if u and not _URL.match(u):
        raise HTTPException(400, "Der Videolink muss mit https:// beginnen und darf keine Leerzeichen enthalten.")
    return u


def aufloesen(cur, lead_id=None, termin_link: str | None = None) -> str:
    if termin_link:
        return termin_link
    if lead_id:
        cur.execute("""SELECT c.video_link AS c, s.video_link AS s FROM leads l LEFT JOIN vertriebspartner c ON c.id = l.closer_id
                       LEFT JOIN vertriebspartner s ON s.id = l.vertriebspartner_id WHERE l.id=%s""", (str(lead_id),))
        r = cur.fetchone()
        if r and (r["c"] or r["s"]):
            return r["c"] or r["s"]
    from . import einstellungen
    return ((einstellungen.lesen(cur, "buchung") or {}).get("video_link") or "").strip()


def ort(cur, basis: str, lead_id=None, termin_link: str | None = None) -> str:
    """Ortstext für Mails und Kalender; mit Videolink in einer eigenen Zeile, wenn es einen gibt."""
    link = aufloesen(cur, lead_id, termin_link)
    return f"{basis}\nVideolink: {link}" if link else basis


class LinkIn(BaseModel):
    video_link: str = Field(default="", max_length=300)


@vertrieb.get("/videolink")
def eigener(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        cur.execute("SELECT video_link FROM vertriebspartner WHERE id=%s", (user["vertriebspartner_id"],))
        r = cur.fetchone()
    return {"video_link": (r or {}).get("video_link") or ""}


@vertrieb.put("/videolink")
def eigener_setzen(d: LinkIn, user: dict = Depends(require_vertrieb)):
    u = pruefen(d.video_link)
    with tx("system") as cur:
        cur.execute("UPDATE vertriebspartner SET video_link=%s WHERE id=%s", (u or None, user["vertriebspartner_id"]))
    return {"ok": True, "video_link": u}


@admin.put("/{gid}/videolink")
def termin_setzen(gid: str, d: LinkIn, user: dict = Depends(require_admin)):
    """Link nur für diesen Termin (überschreibt den Link des Closers). Leer = zurück zum Standard."""
    u = pruefen(d.video_link)
    with tx("admin") as cur:
        cur.execute("UPDATE gespraechstermine SET video_link=%s WHERE id=%s RETURNING lead_id", (u or None, gid))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Termin nicht gefunden.")
        audit(cur, user, "gespraech_videolink", None, {"id": gid})
        wirksam = aufloesen(cur, r["lead_id"], u or None)
    return {"ok": True, "video_link": u, "wirksam": wirksam}
