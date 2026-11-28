"""Mail-Verlauf im Portal sichtbar: beim Kunden und beim Lead (Admin) und beim eigenen Lead (Vertrieb)."""
from fastapi import APIRouter, Depends, HTTPException
from psycopg import errors
from pydantic import BaseModel, Field

from . import einstellungen, stammdatencheck, verlauf
from .db import tx
from .security import audit, require_admin, require_vertrieb

router = APIRouter(prefix="/api")


@router.get("/admin/kunden/{kid}/mails")
def kunde_mails(kid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        try:
            cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Kunde nicht gefunden.")
        if not cur.fetchone():
            raise HTTPException(404, "Kunde nicht gefunden.")
        return verlauf.lesen(cur, kunden_id=kid)


@router.get("/admin/kunden/{kid}/stammdaten-check")
def kunde_stammdaten(kid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        try:
            cur.execute("SELECT * FROM kunden WHERE id=%s", (kid,))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Kunde nicht gefunden.")
        k = cur.fetchone()
        if not k:
            raise HTTPException(404, "Kunde nicht gefunden.")
        cur.execute("SELECT count(*) AS n FROM mail_verlauf WHERE kunden_id=%s AND (NOT ok OR zurueck) AND NOT uebersprungen AND zeit > now() - interval '30 days' AND lower(an) = lower(%s)", (kid, k["email"] or ""))
        return stammdatencheck.pruefen(k, cur.fetchone()["n"])


@router.get("/admin/leads/{lid}/mails")
def lead_mails(lid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        try:
            cur.execute("SELECT 1 FROM leads WHERE id=%s", (lid,))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Lead nicht gefunden.")
        if not cur.fetchone():
            raise HTTPException(404, "Lead nicht gefunden.")
        return verlauf.lesen(cur, lead_id=lid)


@router.get("/vertrieb/leads/{lid}/mails")
def vertrieb_lead_mails(lid: str, user: dict = Depends(require_vertrieb)):
    with tx("admin") as cur:
        try:
            cur.execute("SELECT 1 FROM leads WHERE id=%s AND vertriebspartner_id=%s", (lid, user["vertriebspartner_id"]))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Lead nicht gefunden.")
        if not cur.fetchone():
            raise HTTPException(404, "Lead nicht gefunden.")
        return verlauf.lesen(cur, lead_id=lid)


class ZurueckIn(BaseModel):
    zurueck: bool = True


def _zurueck(cur, mid: int, user: dict, bedingung: str, wert: str, zurueck: bool) -> dict:
    cur.execute(f"UPDATE mail_verlauf SET zurueck=%s, zurueck_am=CASE WHEN %s THEN now() END WHERE id=%s AND ok AND NOT uebersprungen AND {bedingung} RETURNING id, kunden_id, an", (zurueck, zurueck, mid, wert))
    r = cur.fetchone()
    if not r:
        raise HTTPException(404, "Diese Mail wurde nicht gefunden oder war gar nicht zugestellt.")
    audit(cur, user, "mail_zurueck" if zurueck else "mail_zurueck_aufgehoben", r["kunden_id"], {"mail": mid, "an": r["an"]})
    return {"ok": True, "zurueck": zurueck}


@router.post("/admin/kunden/{kid}/mails/{mid}/zurueck")
def kunde_mail_zurueck(kid: str, mid: int, data: ZurueckIn, user: dict = Depends(require_admin)):
    """Rückläufer markieren: der Zielserver hat die Mail erst nach der Annahme abgewiesen (Bounce-Mail im Postfach). Das Portal liest das Postfach nicht, daher von Hand."""
    with tx("admin") as cur:
        try:
            return _zurueck(cur, mid, user, "kunden_id=%s", kid, data.zurueck)
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Kunde nicht gefunden.")


@router.post("/admin/leads/{lid}/mails/{mid}/zurueck")
def lead_mail_zurueck(lid: str, mid: int, data: ZurueckIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        try:
            return _zurueck(cur, mid, user, "lead_id=%s", lid, data.zurueck)
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Lead nicht gefunden.")


class GrenzeIn(BaseModel):
    erinnerung_max: int = Field(default=0, ge=0, le=20)
    tage: int = Field(default=14, ge=1, le=180)


@router.get("/admin/mail-grenzen")
def grenze_lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return verlauf.grenze_lesen(cur)


@router.put("/admin/mail-grenzen")
def grenze_setzen(data: GrenzeIn, user: dict = Depends(require_admin)):
    """Obergrenze für AUTOMATISCHE Erinnerungen je Empfänger (0 = aus). Mahnungen, Terminbestätigungen und von Hand gesendete Mails sind nie betroffen."""
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "mail_grenzen", {"erinnerung_max": data.erinnerung_max, "tage": data.tage})
        audit(cur, user, "mail_grenzen_gesetzt", None, {"erinnerung_max": data.erinnerung_max, "tage": data.tage})
    return {"erinnerung_max": data.erinnerung_max, "tage": data.tage}
