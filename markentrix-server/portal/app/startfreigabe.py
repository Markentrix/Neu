"""Geführter Start für Vertriebler: Optionale Sperre („Leads erst nach den Startschritten“, Standard aus, Schalter unter Einstellungen → Spielregeln).
Pflicht sind: Fragebogen und Einführung (nur wo verlangt), Handelsvertretervertrag (außer bei Praktikanten/Testvertrieblern) und Spielregeln gelesen. Alles andere bleibt nur Hinweis."""
from fastapi import Depends, HTTPException

from . import einstellungen, pruefung, verpflichtung
from .db import tx
from .security import require_vertrieb


def pflicht_aktiv(cur) -> bool:
    return bool((einstellungen.lesen(cur, "spielregeln") or {}).get("pflicht_start"))


def offen(cur, pid) -> list[str]:
    """Namen der noch offenen Pflichtschritte."""
    cur.execute("SELECT vereinbarung_am, spielregeln_gelesen_am, eignung_erforderlich, einfuehrung_am, vertrag_erforderlich FROM vertriebspartner WHERE id=%s", (pid,))
    p = cur.fetchone()
    if not p:
        return []
    fehlt = []
    if p["eignung_erforderlich"]:
        cur.execute("SELECT 1 FROM vertrieb_eignung WHERE partner_id=%s", (pid,))
        if not cur.fetchone():
            fehlt.append("Kurzen Fragebogen ausfüllen")
        if not p["einfuehrung_am"]:
            fehlt.append("Einführung durcharbeiten")
    if p["vertrag_erforderlich"] and not p["vereinbarung_am"]:
        fehlt.append("Handelsvertretervertrag unterschreiben")
    if not verpflichtung.ok(cur, pid):
        fehlt.append("Verpflichtung auf Vertraulichkeit und Datenschutz bestätigen")
    if not p["spielregeln_gelesen_am"]:
        fehlt.append("Spielregeln lesen")
    return fehlt + pruefung.offen(cur, pid)


def frei(user: dict = Depends(require_vertrieb)) -> dict:
    """Wie require_vertrieb, sperrt aber die Lead-Arbeit, solange die Sperre an ist und Pflichtschritte offen sind."""
    with tx("system") as cur:
        fehlt = offen(cur, user["vertriebspartner_id"]) if pflicht_aktiv(cur) else []
    if fehlt:
        raise HTTPException(403, "Bitte zuerst die Startschritte erledigen: " + ", ".join(fehlt) + ". Du findest sie unter „So geht’s“.")
    return user
