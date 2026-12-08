"""Wartungsmodus: Hinweis-Banner vorab und Sperre für Kunden- und Vertriebsportal während der Arbeiten.
Admin, Anmeldung, die öffentliche Website-API und Funnel-Seiten laufen weiter (Anfragen von Kundenwebsites gehen nicht verloren)."""
import time
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from . import einstellungen
from .db import tx
from .security import audit, require_admin

public = APIRouter(prefix="/api/public")
admin = APIRouter(prefix="/api/admin/wartung")
GESPERRT = ("/api/kunde/", "/api/vertrieb/")
_cache: list = [0.0, {}]


def zustand() -> dict:
    """Kurz zwischengespeichert (5 Sekunden), damit nicht jede Anfrage die Datenbank fragt."""
    if time.monotonic() - _cache[0] < 5:
        return _cache[1]
    try:
        with tx("system") as cur:
            w = einstellungen.lesen(cur, "wartung") or {}
    except Exception:  # noqa: BLE001 - Wartungsstatus darf nie selbst einen Ausfall verursachen
        w = {}
    _cache[:] = [time.monotonic(), {"aktiv": bool(w.get("aktiv")), "text": w.get("text") or "", "ab": w.get("ab") or ""}]
    return _cache[1]


def sperrt(pfad: str) -> str | None:
    """Meldetext, wenn der Pfad gerade gesperrt ist, sonst None."""
    z = zustand()
    if z["aktiv"] and pfad.startswith(GESPERRT):
        return z["text"] or "Das Portal wird gerade gewartet. Bitte versuchen Sie es in Kürze noch einmal."
    return None


@public.get("/wartung")
def oeffentlich():
    z = zustand()
    return {"aktiv": z["aktiv"], "text": z["text"], "ab": z["ab"]}


class WartungIn(BaseModel):
    aktiv: bool = False
    text: str = Field(default="", max_length=500)
    ab: str = Field(default="", max_length=40)


@admin.get("")
def lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        w = einstellungen.lesen(cur, "wartung") or {}
    return {"aktiv": bool(w.get("aktiv")), "text": w.get("text", ""), "ab": w.get("ab", "")}


@admin.put("")
def speichern(d: WartungIn, user: dict = Depends(require_admin)):
    ab = d.ab.strip()
    if ab:
        try:
            datetime.fromisoformat(ab)
        except ValueError:
            from fastapi import HTTPException
            raise HTTPException(400, "Das Datum ist ungültig.")
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "wartung", {"aktiv": d.aktiv, "text": d.text.strip(), "ab": ab})
        audit(cur, user, "wartung_geaendert", None, {"aktiv": d.aktiv})
    _cache[0] = 0.0
    return {"ok": True}
