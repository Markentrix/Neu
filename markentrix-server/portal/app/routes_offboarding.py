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


def _site_vorhanden(domain: str) -> bool:
    """Liegt der Website-Ordner noch auf dem Server? Nur wenn nicht mehr, gilt die Website als tatsächlich entfernt (in den Papierkorb verschoben)."""
    return (routes_websites.SITES / "live" / domain).is_dir()


def _aufraeumen(kid: str, auftrag: dict) -> tuple[dict, dict]:
    """Führt die offenen Aktionen aus dem gespeicherten Löschauftrag aus (wiederholbar) und gibt (rest, neuer Auftrag) zurück.
    uploads: Dateien entfernt. Website: Auftrag an den Worker abgelegt UND der Ordner ist verschwunden – ein bloß angenommener Auftrag ist noch kein Nachweis."""
    from datetime import datetime, timedelta, timezone
    jetzt = datetime.now(timezone.utc)
    rest: dict = {}
    neu = {**auftrag, "websites": [dict(w) for w in auftrag.get("websites", [])]}
    if auftrag.get("uploads"):
        if offboarding.dateien_entfernen(kid):
            neu["uploads"] = False
        else:
            rest["uploads"] = True
    fehl, wartet = [], []
    for w in neu["websites"]:
        if w.get("erledigt"):
            continue
        d = w["domain"]
        if not _site_vorhanden(d):
            w["erledigt"] = True                   # Nachweis: Ordner ist weg (Papierkorb)
            continue
        zuletzt = w.get("eingereicht_am")
        if zuletzt and jetzt - datetime.fromisoformat(zuletzt) < timedelta(minutes=5):
            wartet.append(d)                       # Auftrag liegt vor, Worker hat noch nicht aufgeräumt
            continue
        try:
            routes_websites.auftrag({"aktion": "loeschen", "art": w.get("art") or "live", "name": d})
            w["eingereicht_am"] = jetzt.isoformat(timespec="seconds")
            if _site_vorhanden(d):
                wartet.append(d)
            else:
                w["erledigt"] = True
        except HTTPException:
            fehl.append(d)
    if fehl:
        rest["websites"] = fehl
    if wartet:
        rest["websites_wartet"] = wartet
    return rest, neu


@router.post("/kunden/{kid}/loeschen")
def loeschen(kid: str, data: LoeschIn, user: dict = Depends(require_admin)):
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
                cur.execute("SELECT loeschauftrag FROM kunden WHERE id=%s", (kid,))
                auftrag = cur.fetchone()["loeschauftrag"]
                if not auftrag:       # Altfall ohne gespeicherten Auftrag: nur Upload-Dateien erneut prüfen, Websites sind nicht mehr bekannt
                    auftrag = {"uploads": True, "websites": [], "altfall": True}
                ergebnis = {"zaehler": {}}
            else:
                cur.execute("SELECT domain, art FROM websites WHERE kunden_id=%s", (kid,))
                ziele = cur.fetchall()
                from datetime import datetime, timezone
                auftrag = {"uploads": True, "websites": [{"domain": w["domain"], "art": w["art"]} for w in ziele if w["art"] == "live" and w["domain"]],
                           "gespeichert_am": datetime.now(timezone.utc).isoformat(timespec="seconds")}
                ergebnis = offboarding.loeschen(cur, kid, user["email"])
                # Ziele und „noch offen“ stehen in derselben Transaktion wie die Datenbanklöschung: bricht der Prozess danach ab, geht nichts verloren
                cur.execute("UPDATE kunden SET loeschauftrag=%s, loeschung_rest=%s WHERE id=%s",
                            (Jsonb(auftrag), Jsonb({"uploads": True, **({"websites": [w["domain"] for w in auftrag["websites"]]} if auftrag["websites"] else {})}), kid))
                audit(cur, user, "kunde_inhalte_geloescht", kid, {"zaehler": {t: n for t, n in ergebnis["zaehler"].items() if n}})
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Kunde nicht gefunden.")
    rest, neu_auftrag = _aufraeumen(kid, auftrag)
    with tx("admin") as cur:
        cur.execute("UPDATE kunden SET loeschung_rest=%s, loeschauftrag=%s WHERE id=%s", (Jsonb(rest) if rest else None, Jsonb(neu_auftrag), kid))
        audit(cur, user, "kunde_loeschung_offen" if rest else "kunde_loeschung_abgeschlossen", kid, {"rest": rest} if rest else {})
    antwort = {"ok": True, "vollstaendig": not rest, "offen": rest, "geloescht": {t: n for t, n in ergebnis["zaehler"].items() if n},
               "hinweis": "Website-Ordner landen 14 Tage im Papierkorb. Sicherungen enthalten die Daten bis zu 14 Tage (lokal) bzw. entsprechend lange extern."}
    if rest:
        teile = []
        if rest.get("uploads"):
            teile.append("Upload-Dateien konnten noch nicht entfernt werden")
        if rest.get("websites"):
            teile.append("der Auftrag zum Entfernen der Website(s) " + ", ".join(rest["websites"]) + " konnte nicht abgelegt werden")
        if rest.get("websites_wartet"):
            teile.append("der Auftrag für " + ", ".join(rest["websites_wartet"]) + " liegt beim Server vor, der Ordner ist aber noch nicht entfernt (meist nach etwa einer Minute)")
        antwort["hinweis"] = ("Noch nicht vollständig: Die Datenbank ist bereinigt, aber " + "; ".join(teile) + ". Bitte „Inhalte endgültig löschen“ später erneut ausführen: Erst wenn alles nachgewiesen entfernt ist, gilt die Löschung als abgeschlossen.")
    return antwort
