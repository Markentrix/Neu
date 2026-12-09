"""Stillstand in der Einarbeitung: Bleibt ein Vertriebler mehr als 3 Tage ohne Fortschritt hängen, kann Markentrix eine Aufgabe bekommen („Nachfragen bei …, hängt bei Schritt …“).
Schalter unter Vertrieb → Einarbeitung, Standard AUS. Es entsteht nur eine Aufgabe für das Team, nie eine Mail an den Vertriebler. Je Vertriebler und Schritt höchstens eine Aufgabe."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from . import einstellungen
from .db import tx
from .einarbeitung_auswertung import HAENGT_AB_TAGEN, berechne
from .routes_zusammenarbeit import admin_empfaenger
from .security import audit, require_admin, require_voll

router = APIRouter(prefix="/api/admin/vertrieb")


def aktiv(cur) -> bool:
    return bool((einstellungen.lesen(cur, "einarbeitung") or {}).get("stillstand_aufgabe"))


class EinstellungIn(BaseModel):
    stillstand_aufgabe: bool


@router.get("/einarbeitung-einstellung")
def lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return {"stillstand_aufgabe": aktiv(cur), "tage": HAENGT_AB_TAGEN}


@router.put("/einarbeitung-einstellung")
def speichern(d: EinstellungIn, user: dict = Depends(require_voll)):
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "einarbeitung", {"stillstand_aufgabe": d.stillstand_aufgabe})
        audit(cur, user, "einarbeitung_stillstand_einstellung", None, {"aktiv": d.stillstand_aufgabe})
    return {"ok": True}


@router.post("/einarbeitung-stillstand/pruefen")
def jetzt_pruefen(user: dict = Depends(require_voll)):
    """Sofort prüfen (nur wirksam, wenn der Schalter an ist). Gibt die Zahl der neu angelegten Aufgaben zurück."""
    return {"neu": auto_lauf()}


def auto_lauf() -> int:
    """Legt für hängende Vertriebler je eine Aufgabe an (nur wenn eingeschaltet). Gibt die Zahl der neuen Aufgaben zurück."""
    neu = 0
    with tx("system") as cur:
        if not aktiv(cur):
            return 0
        for p in berechne(cur)["haengen"]:
            cur.execute("""INSERT INTO aufgaben (kunden_id, titel, beschreibung, zustaendig, quelle, auto_schluessel)
                           VALUES (NULL, %s, %s, %s, 'auto', %s) ON CONFLICT (auto_schluessel) DO NOTHING""",
                        (f"Einarbeitung hängt: {p['name'][:80]} bei „{p['naechster']}“",
                         f"{p['name']} macht seit mehr als {HAENGT_AB_TAGEN} Tagen keinen Fortschritt in der Einarbeitung (offen: {p['naechster']}). Kurz nachfragen, ob etwas unklar ist.",
                         admin_empfaenger(cur), f"einarbeitung-stillstand-{p['id']}-{p['naechster_code']}"))
            neu += cur.rowcount
    return neu
