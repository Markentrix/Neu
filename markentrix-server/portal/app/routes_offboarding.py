"""Vertragsende: Datenexport und Löschung (nur Admin)."""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from psycopg import errors
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from . import offboarding, routes_websites
from .db import tx
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin")


@router.get("/kunden/{kid}/export.zip")
def export(kid: str, user: dict = Depends(require_admin)):
    try:
        with tx("admin") as cur:
            cur.execute("SELECT kundennummer FROM kunden WHERE id=%s", (kid,))
            k = cur.fetchone()
            if not k:
                raise HTTPException(404, "Kunde nicht gefunden.")
            daten = offboarding.export_zip(cur, kid)
            audit(cur, user, "kunde_export", kid)
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Kunde nicht gefunden.")
    return Response(daten, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="Datenexport-{k["kundennummer"]}.zip"'})


class LoeschIn(BaseModel):
    bestaetigung: str
    export_uebergeben: bool = False


def _aufraeumen(kid: str, sites: list, nur: dict | None = None) -> dict:
    """Dateien außerhalb der Datenbank entfernen. Gibt zurück, was NICHT geklappt hat (leer = alles erledigt). Website-Ordner räumt der Worker auf; hier wird nur der Auftrag abgelegt."""
    rest: dict = {}
    if nur is None or nur.get("uploads"):
        if not offboarding.dateien_entfernen(kid):
            rest["uploads"] = True
    fehl = []
    for s in sites:
        if s["art"] == "live" and s["domain"] and (nur is None or s["domain"] in (nur.get("websites") or [])):
            try:
                routes_websites.auftrag({"aktion": "loeschen", "art": "live", "name": s["domain"]})
            except HTTPException:
                fehl.append(s["domain"])
    if fehl:
        rest["websites"] = fehl
    return rest


@router.post("/kunden/{kid}/loeschen")
def loeschen(kid: str, data: LoeschIn, user: dict = Depends(require_admin)):
    wiederholung = None
    try:
        with tx("admin") as cur:
            cur.execute("SELECT kundennummer, status, geloescht_am, loeschung_rest FROM kunden WHERE id=%s FOR UPDATE", (kid,))
            k = cur.fetchone()
            if not k:
                raise HTTPException(404, "Kunde nicht gefunden.")
            if k["geloescht_am"] and not k["loeschung_rest"]:
                raise HTTPException(400, "Die Daten dieses Kunden wurden bereits gelöscht.")
            if k["status"] not in ("gekuendigt", "beendet"):
                raise HTTPException(400, "Gelöscht werden kann erst, wenn der Status des Kunden „gekuendigt“ oder „beendet“ ist.")
            if data.bestaetigung.strip() != k["kundennummer"]:
                raise HTTPException(400, "Zur Bestätigung muss die Kundennummer genau eingetippt werden.")
            if not data.export_uebergeben:
                raise HTTPException(400, "Bitte bestätigen, dass der Datenexport an den Kunden übergeben wurde.")
            if not k["geloescht_am"]:
                cur.execute("""SELECT nummer FROM belege WHERE kunden_id=%s AND art='rechnung' AND storno_von IS NULL AND status IN ('gestellt','versendet')
                               AND brutto_cent - coalesce(bezahlt_cent,0) > 0 ORDER BY nummer""", (kid,))
                offen = [r["nummer"] or "Entwurf" for r in cur.fetchall()]
                if offen:       # B05: erst löschen, wenn nichts mehr offen ist
                    raise HTTPException(400, "Es sind noch Rechnungen offen: " + ", ".join(offen[:10]) + ". Bitte erst bezahlen lassen oder stornieren, danach löschen.")
            if k["geloescht_am"]:
                wiederholung = k["loeschung_rest"]          # Datenbankteil ist schon erledigt, nur die offenen Reste wiederholen
                cur.execute("SELECT domain, art FROM websites WHERE kunden_id=%s", (kid,))
                ergebnis = {"zaehler": {}, "websites": cur.fetchall()}
            else:
                ergebnis = offboarding.loeschen(cur, kid, user["email"])
                audit(cur, user, "kunde_inhalte_geloescht", kid, {"zaehler": {t: n for t, n in ergebnis["zaehler"].items() if n}})
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Kunde nicht gefunden.")
    rest = _aufraeumen(kid, ergebnis["websites"], wiederholung)
    with tx("admin") as cur:
        cur.execute("UPDATE kunden SET loeschung_rest=%s WHERE id=%s", (Jsonb(rest) if rest else None, kid))
        audit(cur, user, "kunde_loeschung_offen" if rest else "kunde_loeschung_abgeschlossen", kid, {"rest": rest} if rest else {})
    antwort = {"ok": True, "vollstaendig": not rest, "offen": rest, "geloescht": {t: n for t, n in ergebnis["zaehler"].items() if n},
               "hinweis": "Website-Ordner landen 14 Tage im Papierkorb. Sicherungen enthalten die Daten bis zu 14 Tage (lokal) bzw. entsprechend lange extern."}
    if rest:
        antwort["hinweis"] = ("Teilweise gelöscht: Die Datenbank ist bereinigt, aber " + ("Upload-Dateien" if rest.get("uploads") else "") + (" und " if len(rest) > 1 else "")
                              + (("Website-Aufträge für " + ", ".join(rest["websites"])) if rest.get("websites") else "") + " konnten nicht entfernt werden. Bitte „Inhalte endgültig löschen“ erneut ausführen.")
    return antwort
