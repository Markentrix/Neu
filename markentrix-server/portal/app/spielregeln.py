"""Spielregeln für Vertriebler: Der Admin pflegt die Texte (verschlüsselt in den Einstellungen), die Vertriebler lesen sie im Portal und bestätigen es.
Dazu Erreichbarkeit des Teams und ein optionaler Link zum Einführungsvideo. Gelesen und Übungsmodus erscheinen in der Einarbeitungs-Checkliste (nur Anzeige, keine Sperre)."""
import re

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from . import einstellungen, verpflichtung
from .db import tx
from .security import audit, require_admin, require_vertrieb

admin = APIRouter(prefix="/api/admin/einstellungen")
vertrieb = APIRouter(prefix="/api/vertrieb")

BLOECKE = (
    ("ablauf", "So läuft ein Anruf",
     "1. Öffne „Heute anrufen“ und beginne mit den heißen Leads ganz oben.\n2. Sieh dir vor dem Anruf kurz den Gesprächsleitfaden im Lead an.\n3. Stelle dich vor, nenne den Grund des Anrufs und frage, ob es gerade passt.\n"
     "4. Höre zu, stelle die Fragen aus dem Leitfaden und beantworte Einwände ruhig und ehrlich.\n5. Dein Ziel ist ein kurzes Erstgespräch (etwa 15 Minuten), nicht der Verkauf.\n6. Halte direkt nach dem Anruf Ergebnis und Wiedervorlage fest."),
    ("sagen", "Was du sagen darfst und was nie",
     "Erlaubt: ehrlich beschreiben, was Markentrix für den Betrieb tun kann, Fragen stellen, einen Termin vorschlagen.\nNie: Preise am Telefon nennen, Garantien geben (zum Beispiel „Platz 1 bei Google“), Mitbewerber schlechtmachen, Druck oder Verknappung aufbauen, "
     "Zahlen oder Referenzen erfinden. Nenne nur Referenzen, die Markentrix dir freigegeben hat."),
    ("datenschutz", "Datenschutz und Sperrliste",
     "Rufe nur Leads an, die im Portal stehen. Wer nicht angerufen werden möchte, wird sofort respektiert: „Kein Interesse“ eintragen, nicht noch einmal anrufen. Beachte die Hinweise zur Sperrliste und zur Grundlage der Ansprache im Lead. "
     "Sammle keine Kontaktdaten außerhalb des Portals (kein privater Zettel, keine Chat-Gruppen mit Kundendaten)."),
    ("nach_termin", "Nach der Terminbuchung",
     "Buche einen Termin nur, wenn der Interessent am Telefon zugestimmt hat und die E-Mail-Adresse im Lead stimmt. Bestätigung, Erinnerungen und Videolink gehen automatisch raus. Trage die Übergabe für den Closer ein. "
     "Nach dem Gespräch hältst du das Ergebnis fest. Fehlt es, steht der Lead nach 24 Stunden wieder auf deiner Wiedervorlage."),
    ("hilfe", "Hilfe und Notfälle",
     "Fragen: Hilfe-Suche oben auf jeder Seite, der runde „?“-Knopf unten rechts und „Frage an das Team“. Bei technischen Fehlern beschreibe, was du gemacht hast und auf welcher Seite es passiert ist. "
     "Melde sofort bei Markentrix: Beschwerden von Angerufenen, Verdacht auf eine Datenpanne, jede Drohung."),
)
STANDARD = {k: t for k, _, t in BLOECKE} | {"erreichbar": "", "video_link": "", "pflicht_start": False}
_URL = re.compile(r"^https://[^\s<>\"']{4,290}$")


class SpielregelnIn(BaseModel):
    ablauf: str = Field(default="", max_length=3000)
    sagen: str = Field(default="", max_length=3000)
    datenschutz: str = Field(default="", max_length=3000)
    nach_termin: str = Field(default="", max_length=3000)
    hilfe: str = Field(default="", max_length=3000)
    erreichbar: str = Field(default="", max_length=300)
    video_link: str = Field(default="", max_length=300)
    pflicht_start: bool = False   # Leads erst nach Fragebogen/Einführung, Vertrag und Spielregeln


def lesen(cur) -> dict:
    d = einstellungen.lesen(cur, "spielregeln") or {}
    return {k: (d.get(k) if d.get(k) is not None else v) for k, v in STANDARD.items()}


@admin.get("/spielregeln")
def admin_lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return {**lesen(cur), "titel": {k: t for k, t, _ in BLOECKE}, "standard": STANDARD}


@admin.put("/spielregeln")
def admin_speichern(data: SpielregelnIn, user: dict = Depends(require_admin)):
    from fastapi import HTTPException
    d = {k: (v.strip() if isinstance(v, str) else v) for k, v in data.model_dump().items()}
    if d["video_link"] and not _URL.match(d["video_link"]):
        raise HTTPException(400, "Der Videolink muss mit https:// beginnen und darf keine Leerzeichen enthalten.")
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "spielregeln", d)
        audit(cur, user, "einstellungen_spielregeln", None, {"felder": [k for k, v in d.items() if v]})
    return {"ok": True}


@vertrieb.get("/spielregeln")
def meine_spielregeln(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        s = lesen(cur)
        cur.execute("SELECT spielregeln_gelesen_am, uebung_am FROM vertriebspartner WHERE id=%s", (user["vertriebspartner_id"],))
        p = cur.fetchone()
    return {"bloecke": [{"code": k, "titel": t, "text": s[k]} for k, t, _ in BLOECKE if s[k]], "erreichbar": s["erreichbar"], "video_link": s["video_link"],
            "gelesen": bool(p and p["spielregeln_gelesen_am"]), "uebung": bool(p and p["uebung_am"])}


@vertrieb.post("/einarbeitung/spielregeln-gelesen")
def gelesen(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        verpflichtung.pflicht(cur, user["vertriebspartner_id"])
        cur.execute("UPDATE vertriebspartner SET spielregeln_gelesen_am = COALESCE(spielregeln_gelesen_am, now()) WHERE id=%s", (user["vertriebspartner_id"],))
    return {"ok": True}


@vertrieb.post("/einarbeitung/uebung-gemacht")
def uebung(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        verpflichtung.pflicht(cur, user["vertriebspartner_id"])
        cur.execute("UPDATE vertriebspartner SET uebung_am = COALESCE(uebung_am, now()) WHERE id=%s", (user["vertriebspartner_id"],))
    return {"ok": True}
