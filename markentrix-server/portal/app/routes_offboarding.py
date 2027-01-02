"""Vertragsende: Datenexport und Löschung (nur Admin)."""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from psycopg import errors
from psycopg.types.json import Jsonb
from datetime import date

from pydantic import BaseModel, Field

from . import offboarding, routes_websites
from .db import tx
from .security import audit, darf_bereich, require_admin, require_voll

router = APIRouter(prefix="/api/admin")


@router.get("/kunden/{kid}/export.zip")
def export(kid: str, user: dict = Depends(require_admin)):
    try:
        with tx("admin") as cur:
            cur.execute("SELECT kundennummer FROM kunden WHERE id=%s", (kid,))
            k = cur.fetchone()
            if not k:
                raise HTTPException(404, "Kunde nicht gefunden.")
            daten = offboarding.export_zip(cur, kid, mit_finanzen=darf_bereich(user, "finanzen"))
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
                offen_z = offboarding.zugaenge_offen(cur, kid)
                if offen_z:       # B15: die Zugangsdokumentation darf erst verschwinden, wenn Übergabe bzw. Entzug erledigt ist
                    raise HTTPException(400, "Vor der Löschung sind diese Zugänge zu klären (übergeben, Zugriff entzogen, bewusst behalten oder begründete Ausnahme): " + "; ".join(offen_z[:10]) + ". Bitte in der Auftragsakte (Zugänge) bearbeiten, danach löschen.")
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


def _pruefung_ermitteln(cur) -> dict:
    """N05: Bestandsprüfung. Findet Löschreste, auch bei Fällen aus der Zeit vor dem gespeicherten Löschauftrag (nur lesend)."""
    import re
    from . import config
    cur.execute("SELECT id, kundennummer, firma, loeschung_rest, geloescht_am, loeschauftrag FROM kunden WHERE geloescht_am IS NOT NULL OR loeschung_rest IS NOT NULL ORDER BY geloescht_am")
    offen, altfaelle = [], []
    for k in cur.fetchall():
        hat_uploads = (offboarding._upload_dir(k["id"])).exists()
        eintrag = {"id": str(k["id"]), "kundennummer": k["kundennummer"], "firma": k["firma"], "loeschung_rest": k["loeschung_rest"], "uploads_vorhanden": hat_uploads}
        if k["loeschung_rest"]:
            offen.append(eintrag)
        if k["geloescht_am"] and not k["loeschauftrag"]:
            altfaelle.append(eintrag)     # vor dem gespeicherten Löschauftrag gelöscht: Website-Ziele sind nicht mehr bekannt
    cur.execute("SELECT id FROM kunden WHERE geloescht_am IS NULL")
    aktiv = {str(r["id"]) for r in cur.fetchall()}
    waisen_uploads = []
    if config.UPLOAD_DIR.is_dir():
        for p in sorted(config.UPLOAD_DIR.iterdir()):
            if p.is_dir() and re.fullmatch(r"[0-9a-f-]{36}", p.name) and p.name not in aktiv:
                waisen_uploads.append(p.name)
    cur.execute("SELECT domain FROM websites WHERE art='live'")
    bekannt = {r["domain"] for r in cur.fetchall()}
    live = routes_websites.SITES / "live"
    waisen_sites = [p.name for p in sorted(live.iterdir()) if p.is_dir() and not p.is_symlink() and p.name not in bekannt] if live.is_dir() else []
    return {"offen": offen, "altfaelle": altfaelle, "waisen_uploads": waisen_uploads, "waisen_websites": waisen_sites,
            "sauber": not (offen or waisen_uploads or waisen_sites) and not any(a["uploads_vorhanden"] for a in altfaelle)}


@router.get("/loeschpruefung")
def loeschpruefung(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return _pruefung_ermitteln(cur)


@router.post("/loeschpruefung/uploads-bereinigen")
def loeschpruefung_bereinigen(user: dict = Depends(require_admin)):
    """Entfernt Upload-Ordner, die zu keinem aktiven Kunden gehören (gelöschte Kunden, Altfälle). Website-Ordner werden nie automatisch entfernt: dafür gibt es „Website löschen“ mit Namensbestätigung."""
    with tx("admin") as cur:
        p = _pruefung_ermitteln(cur)
    entfernt, fehl = [], []
    for name in p["waisen_uploads"]:
        (entfernt if offboarding.dateien_entfernen(name) else fehl).append(name)
    with tx("admin") as cur:
        audit(cur, user, "loeschpruefung_uploads_bereinigt", None, {"entfernt": len(entfernt), "fehlgeschlagen": len(fehl)})
        for k in p["altfaelle"]:
            if k["id"] in entfernt or not offboarding._upload_dir(k["id"]).exists():
                cur.execute("UPDATE kunden SET loeschung_rest = NULL WHERE id=%s AND loeschung_rest IS NOT NULL AND NOT (loeschung_rest ? 'websites' OR loeschung_rest ? 'websites_wartet')", (k["id"],))
    return {"ok": not fehl, "entfernt": len(entfernt), "fehlgeschlagen": fehl, "waisen_websites": p["waisen_websites"]}


class BelegFristIn(BaseModel):
    aufbewahrung_bis: date
    begruendung: str = Field(min_length=10, max_length=500)


@router.get("/kunden/{kid}/shop-belege")
def shop_belege(kid: str, user: dict = Depends(require_admin)):
    """Aufbewahrte Shop-Belege (Rechnung, Stornobeleg, Zahlungsnachweis) eines Kunden: nur mit Bereich „finanzen“. Enthält den gespeicherten Ausstellungsstand."""
    if not darf_bereich(user, "finanzen"):
        raise HTTPException(403, "Kein Zugriff auf Finanzdaten.")
    try:
        with tx("admin") as cur:
            cur.execute(f"""SELECT id, ref, status, name, email, summe_cent, rechnung_nummer, rechnung_am, storno_nummer, storno_am, bezahlt_am, aufbewahrung_bis, aufbewahrung_grund, aufbewahrung_von,
                                   rechnung_stand, storno_stand FROM shop_bestellungen WHERE kunden_id=%s AND {offboarding.SHOP_BELEG_BEDINGUNG} ORDER BY erstellt_am""", (kid,))
            zeilen = cur.fetchall()
            audit(cur, user, "shop_belege_gelesen", kid, {"anzahl": len(zeilen)})
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Kunde nicht gefunden.")
    return {"belege": zeilen, "hinweis": "Aufbewahrungsfristen sind nicht festgelegt. Erst nach Klärung (Steuerberatung/Anwalt) das Ende der Aufbewahrung eintragen."}


@router.put("/kunden/{kid}/shop-belege/{bid}/aufbewahrung")
def shop_beleg_frist(kid: str, bid: str, data: BelegFristIn, user: dict = Depends(require_voll)):
    """Volladmin trägt das geklärte Ende der Aufbewahrung ein (mit Begründung). Ohne Eintrag wird ein Beleg nie gelöscht."""
    try:
        with tx("admin") as cur:
            cur.execute(f"UPDATE shop_bestellungen SET aufbewahrung_bis=%s, aufbewahrung_grund=%s, aufbewahrung_von=%s WHERE id=%s AND kunden_id=%s AND {offboarding.SHOP_BELEG_BEDINGUNG} RETURNING ref",
                        (data.aufbewahrung_bis, data.begruendung.strip(), user["email"], bid, kid))
            r = cur.fetchone()
            if not r:
                raise HTTPException(404, "Beleg nicht gefunden.")
            audit(cur, user, "shop_beleg_aufbewahrung", kid, {"ref": r["ref"], "bis": data.aufbewahrung_bis.isoformat()})
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Beleg nicht gefunden.")
    return {"ok": True}


class BelegLoeschIn(BaseModel):
    bestaetigung: str = Field(min_length=1, max_length=40)


@router.post("/kunden/{kid}/shop-belege/loeschen")
def shop_belege_loeschen(kid: str, data: BelegLoeschIn, user: dict = Depends(require_voll)):
    """Löscht nur Belege, deren eingetragene Aufbewahrung abgelaufen ist (aufbewahrung_bis <= heute). Bestätigung = Kundennummer. Alles andere bleibt."""
    try:
        with tx("admin") as cur:
            cur.execute("SELECT kundennummer, geloescht_am FROM kunden WHERE id=%s", (kid,))
            k = cur.fetchone()
            if not k:
                raise HTTPException(404, "Kunde nicht gefunden.")
            if data.bestaetigung.strip() != k["kundennummer"]:
                raise HTTPException(400, "Zur Bestätigung muss die Kundennummer genau eingetippt werden.")
            cur.execute("DELETE FROM shop_bestellungen WHERE kunden_id=%s AND aufbewahrung_bis IS NOT NULL AND aufbewahrung_bis <= current_date RETURNING ref", (kid,))
            refs = [r["ref"] for r in cur.fetchall()]
            cur.execute("SELECT count(*) AS n FROM shop_bestellungen WHERE kunden_id=%s", (kid,))
            bleiben = cur.fetchone()["n"]
            if refs:
                cur.execute("INSERT INTO loeschprotokoll (tabelle, geloescht_anzahl, ausgeloest_durch) VALUES (%s,%s,%s)", (f"shop_bestellungen nach Ablauf der Aufbewahrung (Kunde {kid})", len(refs), user["email"]))
            audit(cur, user, "shop_belege_geloescht", kid, {"refs": refs})
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Kunde nicht gefunden.")
    return {"ok": True, "geloescht": len(refs), "verbleibend": bleiben}
