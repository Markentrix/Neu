"""Textbausteine für Vertriebler: Der Admin pflegt fertige Nachrichten (Sie-Anrede), Vertriebler wählen sie im Lead und senden per WhatsApp, Mail-Programm oder Kopieren.
Platzhalter: {anrede} {ansprechpartner} {firma} {mein_name} {videolink}. Gespeichert verschlüsselt in den Einstellungen (Schlüssel `textbausteine`)."""
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import einstellungen
from .db import tx
from .security import audit, require_admin
from .startfreigabe import frei

admin = APIRouter(prefix="/api/admin/einstellungen")
vertrieb = APIRouter(prefix="/api/vertrieb")

STANDARD = [
    {"id": "danke", "titel": "Danke für das Gespräch",
     "text": "{anrede},\n\nvielen Dank für das nette Gespräch heute. Wie besprochen melde ich mich bei Ihnen. Bei Fragen erreichen Sie mich jederzeit unter dieser Nummer.\n\nFreundliche Grüße\n{mein_name}, Markentrix"},
    {"id": "nicht_erreicht", "titel": "Nicht erreicht: kurze Nachricht",
     "text": "{anrede},\n\nich habe heute versucht, Sie telefonisch zu erreichen. Passt es Ihnen morgen kurz zu einem Rückruf? Sagen Sie mir gern eine Uhrzeit.\n\nFreundliche Grüße\n{mein_name}, Markentrix"},
    {"id": "termin", "titel": "Termin bestätigen",
     "text": "{anrede},\n\nich bestätige gern unseren Termin. Den Link für das Videogespräch finden Sie hier: {videolink}\n\nFalls etwas dazwischenkommt, geben Sie mir bitte kurz Bescheid.\n\nFreundliche Grüße\n{mein_name}, Markentrix"},
    {"id": "rueckruf", "titel": "Rückruf wie besprochen",
     "text": "{anrede},\n\nich rufe Sie wie besprochen zurück. Falls es gerade ungünstig ist, schreiben Sie mir einfach, wann es besser passt.\n\nFreundliche Grüße\n{mein_name}, Markentrix"},
]
_ID = re.compile(r"^[a-z0-9_-]{1,40}$")


class BausteinIn(BaseModel):
    id: str = Field(default="", max_length=40)
    titel: str = Field(min_length=1, max_length=60)
    text: str = Field(min_length=1, max_length=800)


class TextbausteineIn(BaseModel):
    liste: list[BausteinIn] = Field(max_length=20)


def lesen(cur) -> list[dict]:
    d = einstellungen.lesen(cur, "textbausteine") or {}
    return d.get("liste") if isinstance(d.get("liste"), list) else STANDARD


@admin.get("/textbausteine")
def admin_lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return {"liste": lesen(cur), "standard": STANDARD}


@admin.put("/textbausteine")
def admin_speichern(data: TextbausteineIn, user: dict = Depends(require_admin)):
    liste, belegt = [], set()
    for i, b in enumerate(data.liste):
        bid = b.id if _ID.match(b.id or "") and b.id not in belegt else f"b{i + 1}"
        while bid in belegt:
            bid += "x"
        belegt.add(bid)
        liste.append({"id": bid, "titel": b.titel.strip(), "text": b.text.strip()})
    if any("http://" in b["text"] for b in liste):
        raise HTTPException(400, "Links in Textbausteinen müssen mit https:// beginnen.")
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "textbausteine", {"liste": liste})
        audit(cur, user, "einstellungen_textbausteine", None, {"anzahl": len(liste)})
    return {"ok": True}


@vertrieb.get("/textbausteine")
def meine(user: dict = Depends(frei)):
    with tx("system") as cur:
        cur.execute("SELECT name, video_link FROM vertriebspartner WHERE id=%s", (user["vertriebspartner_id"],))
        p = cur.fetchone() or {}
        return {"liste": lesen(cur), "mein_name": (p.get("name") or "").strip(), "videolink": p.get("video_link") or ""}
