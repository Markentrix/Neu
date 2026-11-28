"""Kontakte mit Kunden festhalten, die nicht über das Portal laufen: Anruf, WhatsApp, SMS, persönlich, Mail von außerhalb. Optional gleich eine Folgeaufgabe."""
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from psycopg import errors
from pydantic import BaseModel, Field

from .db import tx
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin")
KANAELE = ("telefon", "whatsapp", "sms", "persoenlich", "mail_extern", "sonstiges")


class KontaktIn(BaseModel):
    kanal: str
    richtung: str = "ausgehend"
    notiz: str = Field(min_length=1, max_length=2000)
    zeit: datetime | None = None
    aufgabe_titel: str | None = Field(default=None, max_length=190)
    aufgabe_faellig: date | None = None


def _kunde(cur, kid: str):
    try:
        cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Kunde nicht gefunden.")
    if not cur.fetchone():
        raise HTTPException(404, "Kunde nicht gefunden.")


@router.post("/kunden/{kid}/kontakte")
def erfassen(kid: str, d: KontaktIn, user: dict = Depends(require_admin)):
    if d.kanal not in KANAELE:
        raise HTTPException(422, "Unbekannter Kanal.")
    if d.richtung not in ("eingehend", "ausgehend"):
        raise HTTPException(422, "Richtung muss eingehend oder ausgehend sein.")
    if d.zeit and d.zeit.tzinfo and d.zeit > datetime.now(timezone.utc):
        raise HTTPException(422, "Der Kontakt liegt in der Zukunft.")
    if d.aufgabe_titel and not d.aufgabe_faellig:
        raise HTTPException(422, "Für die Folgeaufgabe bitte ein Fälligkeitsdatum angeben.")
    with tx("admin") as cur:
        _kunde(cur, kid)
        aid = None
        if d.aufgabe_titel and d.aufgabe_faellig:
            cur.execute("INSERT INTO aufgaben (kunden_id, titel, zustaendig, faellig_am, quelle) VALUES (%s,%s,%s,%s,'manuell') RETURNING id", (kid, d.aufgabe_titel.strip(), user["email"], d.aufgabe_faellig))
            aid = cur.fetchone()["id"]
        cur.execute("INSERT INTO kunden_kontakte (kunden_id, zeit, kanal, richtung, notiz, von, aufgabe_id) VALUES (%s, coalesce(%s, now()), %s,%s,%s,%s,%s) RETURNING id",
                    (kid, d.zeit, d.kanal, d.richtung, d.notiz.strip(), user["email"], aid))
        kid2 = cur.fetchone()["id"]
        audit(cur, user, "kontakt_erfasst", kid, {"kanal": d.kanal, "richtung": d.richtung})
    return {"id": str(kid2), "aufgabe": str(aid) if aid else None}


@router.get("/kunden/{kid}/kontakte")
def liste(kid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        _kunde(cur, kid)
        cur.execute("SELECT id, zeit, kanal, richtung, notiz, von FROM kunden_kontakte WHERE kunden_id=%s ORDER BY zeit DESC LIMIT 100", (kid,))
        kontakte = cur.fetchall()
        cur.execute("SELECT kanal, count(*)::int AS n, max(zeit) AS zuletzt FROM kunden_kontakte WHERE kunden_id=%s GROUP BY kanal ORDER BY n DESC", (kid,))
        kanaele = cur.fetchall()
    return {"kontakte": kontakte, "kanaele": kanaele}


@router.delete("/kontakte/{cid}")
def loeschen(cid: str, user: dict = Depends(require_admin)):
    try:
        with tx("admin") as cur:
            cur.execute("DELETE FROM kunden_kontakte WHERE id=%s RETURNING kunden_id", (cid,))
            r = cur.fetchone()
            if not r:
                raise HTTPException(404, "Eintrag nicht gefunden.")
            audit(cur, user, "kontakt_geloescht", r["kunden_id"])
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Eintrag nicht gefunden.")
    return {"ok": True}
