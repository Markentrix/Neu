"""Login-Protokoll sichtbar: eigenes Konto, Inhaber (alle Zugänge der Firma) und Admin (beim Kunden)."""
from fastapi import APIRouter, Depends, HTTPException
from psycopg import errors

from . import loginlog
from .db import tx
from .security import current_user, require_admin, require_inhaber

router = APIRouter(prefix="/api")


@router.get("/konto/anmeldungen")
def eigene(user: dict = Depends(current_user)):
    with tx("system") as cur:
        return loginlog.lesen(cur, benutzer_id=user["id"], limit=30)


@router.get("/kunde/anmeldungen")
def firma(user: dict = Depends(require_inhaber)):
    """Alle Zugänge der Firma: der Inhaber sieht, wer sich wann angemeldet hat und ob jemand falsche Passwörter probiert hat."""
    with tx("system") as cur:
        return loginlog.lesen(cur, kunden_id=user["kunden_id"], limit=100)


@router.get("/admin/kunden/{kid}/anmeldungen")
def beim_kunden(kid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        try:
            cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Kunde nicht gefunden.")
        if not cur.fetchone():
            raise HTTPException(404, "Kunde nicht gefunden.")
        return loginlog.lesen(cur, kunden_id=kid, limit=100)
