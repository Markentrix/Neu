"""Wissen für die KI: Der Inhaber pflegt hier selbst, was die KI über Markentrix wissen und wie sie klingen soll.
Es fließt in den Gesprächsleitfaden (Lead) und in die Closer-Leitfäden ein. Gespeichert in den verschlüsselten Einstellungen, Schlüssel „wissen“."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from . import einstellungen
from .db import tx
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin/einstellungen/wissen")

GRENZEN = {"ueber": 2500, "leistungen": 3000, "referenzen": 1500, "ton": 600, "tabus": 1000, "termin": 500}
MAX_EINWAENDE = 20


class EinwandIn(BaseModel):
    einwand: str = Field(default="", max_length=200)
    antwort: str = Field(default="", max_length=800)


class WissenIn(BaseModel):
    ueber: str = Field(default="", max_length=GRENZEN["ueber"])
    leistungen: str = Field(default="", max_length=GRENZEN["leistungen"])
    referenzen: str = Field(default="", max_length=GRENZEN["referenzen"])
    ton: str = Field(default="", max_length=GRENZEN["ton"])
    tabus: str = Field(default="", max_length=GRENZEN["tabus"])
    termin: str = Field(default="", max_length=GRENZEN["termin"])
    einwaende: list[EinwandIn] = Field(default_factory=list, max_length=MAX_EINWAENDE)


def lesen(cur) -> dict:
    w = einstellungen.lesen(cur, "wissen") or {}
    out = {k: str(w.get(k) or "") for k in GRENZEN}
    out["einwaende"] = [{"einwand": str(e.get("einwand") or ""), "antwort": str(e.get("antwort") or "")} for e in (w.get("einwaende") or []) if isinstance(e, dict)][:MAX_EINWAENDE]
    return out


def block(w: dict | None) -> str:
    """Textblock für den System-Prompt der KI. Leer, wenn nichts gepflegt ist."""
    if not w:
        return ""
    teile = []
    for k, titel in (("ueber", "Über Markentrix"), ("leistungen", "Leistungen und Pakete (ohne Preise)"), ("referenzen", "Referenzen, die genannt werden dürfen"),
                     ("ton", "So klingt Markentrix"), ("termin", "So wird ein Termin vorgeschlagen"), ("tabus", "Das wird nie gesagt oder versprochen")):
        if (w.get(k) or "").strip():
            teile.append(f"{titel}:\n{w[k].strip()}")
    ein = [e for e in (w.get("einwaende") or []) if (e.get("einwand") or "").strip() and (e.get("antwort") or "").strip()]
    if ein:
        teile.append("Bewährte Antworten des Inhabers auf Einwände:\n" + "\n".join(f"- Einwand: {e['einwand'].strip()}\n  Antwort: {e['antwort'].strip()}" for e in ein))
    if not teile:
        return ""
    return ("\n\nFIRMENWISSEN VOM INHABER (verbindlich, geht Annahmen vor): Nutze die Formulierungen und Antworten daraus, wo sie zum Betrieb passen, und übernimm bewährte Einwand-Antworten möglichst wörtlich. "
            "Nenne Referenzen nur, wenn sie hier stehen. Was unter „nie gesagt“ steht, kommt nicht vor. Ergänze nichts, was hier und in den Betriebsdaten nicht steht.\n<firmenwissen>\n" + "\n\n".join(teile) + "\n</firmenwissen>")


@router.get("")
def holen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return lesen(cur)


@router.put("")
def speichern(d: WissenIn, user: dict = Depends(require_admin)):
    neu = {k: getattr(d, k).strip() for k in GRENZEN}
    neu["einwaende"] = [{"einwand": e.einwand.strip(), "antwort": e.antwort.strip()} for e in d.einwaende if e.einwand.strip() or e.antwort.strip()]
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "wissen", neu)
        audit(cur, user, "einstellungen_wissen", None, {"zeichen": sum(len(str(v)) for v in neu.values()), "einwaende": len(neu["einwaende"])})
    return {"ok": True}
