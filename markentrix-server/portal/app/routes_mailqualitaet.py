"""Admin: Inhaltsprüfung für Mails (Spam-Merkmale) vor dem Versand."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from . import mailqualitaet
from .security import require_admin

router = APIRouter(prefix="/api/admin/mail-qualitaet")


class PruefIn(BaseModel):
    betreff: str = Field(default="", max_length=300)
    text: str = Field(max_length=20000)
    werbung: bool = True
    erstmail: bool = False
    anhang: bool = False


@router.post("")
def pruefen(data: PruefIn, user: dict = Depends(require_admin)):
    h = mailqualitaet.pruefen(data.betreff, data.text, data.werbung, data.anhang, data.erstmail)
    return {"hinweise": h, "ampel": "rot" if any(x["stufe"] == "hoch" for x in h) else "gelb" if h else "gruen"}
