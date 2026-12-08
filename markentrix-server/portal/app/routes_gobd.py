"""Admin: Aufbewahrungsfristen, Prüfung der Belegnummern und Verfahrensdokumentation als PDF (Entwurf)."""
from fastapi import APIRouter, Depends
from fastapi.responses import Response

from . import gobd
from .db import tx
from .security import require_admin

router = APIRouter(prefix="/api/admin/aufbewahrung")


@router.get("")
def uebersicht(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return gobd.pruefung(cur)


@router.get("/verfahrensdokumentation.pdf")
def pdf_datei(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        daten, name = gobd.dokument(cur)
    return Response(daten, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})
