"""Admin: Vertriebler entfernen.
Was aus Nachweis- oder Aufbewahrungsgründen bleiben muss (Provisionen, unterschriebene Verträge samt Signaturprotokoll, Abrechnungsfreigaben),
wird nie gelöscht. Gibt es solche Daten, wird der Vertriebler nur beendet und gesperrt (Zugang weg, Kontaktdaten und Notizen geleert).
Gibt es sie nicht, wird er vollständig gelöscht."""
from fastapi import APIRouter, Depends, HTTPException
from psycopg import errors

from .db import tx
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin/vertrieb/partner")

# Tabellen mit Daten, die bleiben müssen (feste Namen, nie aus Eingaben gebaut): (Tabelle, Spalte, Anzeigename)
BEHALTEN = (("provisionen", "vertriebspartner_id", "Provisionen"), ("vertragsdokumente", "partner_id", "Vertragsdokumente"),
            ("signaturen", "partner_id", "Signaturprotokolle"), ("abrechnung_freigaben", "vertriebspartner_id", "Abrechnungsfreigaben"))


def _lage(cur, pid: str) -> dict:
    try:
        cur.execute("SELECT id, name FROM vertriebspartner WHERE id=%s", (pid,))
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Vertriebler nicht gefunden.")
    p = cur.fetchone()
    if not p:
        raise HTTPException(404, "Vertriebler nicht gefunden.")
    behalten = {}
    for tabelle, spalte, anzeige in BEHALTEN:
        cur.execute(f"SELECT count(*) AS n FROM {tabelle} WHERE {spalte}=%s", (pid,))   # noqa: S608 - feste Namen aus BEHALTEN
        n = cur.fetchone()["n"]
        if n:
            behalten[anzeige] = n
    cur.execute("SELECT count(*) AS n FROM leads WHERE vertriebspartner_id=%s OR closer_id=%s", (pid, pid))
    leads = cur.fetchone()["n"]
    cur.execute("SELECT count(*) AS n FROM kunden WHERE vertriebspartner_id=%s", (pid,))
    kunden = cur.fetchone()["n"]
    return {"name": p["name"], "art": "beendet" if behalten else "geloescht", "behalten": behalten, "leads": leads, "kunden": kunden}


@router.get("/{pid}/loeschpruefung")
def loeschpruefung(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return _lage(cur, pid)


@router.delete("/{pid}")
def partner_entfernen(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        lage = _lage(cur, pid)
        cur.execute("DELETE FROM benutzer WHERE vertriebspartner_id=%s", (pid,))   # Zugang weg, laufende Anmeldungen enden
        if lage["art"] == "geloescht":
            cur.execute("UPDATE leads SET vertriebspartner_id=NULL WHERE vertriebspartner_id=%s", (pid,))
            cur.execute("UPDATE leads SET closer_id=NULL WHERE closer_id=%s", (pid,))
            cur.execute("UPDATE kunden SET vertriebspartner_id=NULL WHERE vertriebspartner_id=%s", (pid,))
            cur.execute("UPDATE kunden SET closer_id=NULL WHERE closer_id=%s", (pid,))
            cur.execute("DELETE FROM vertriebspartner WHERE id=%s", (pid,))
        else:
            # Offene Leads gehen zurück an dich. Die Zuordnung zu Kunden bleibt: laufende Provisionen hängen daran.
            cur.execute("UPDATE leads SET vertriebspartner_id=NULL WHERE vertriebspartner_id=%s", (pid,))
            cur.execute("UPDATE leads SET closer_id=NULL WHERE closer_id=%s", (pid,))
            cur.execute("UPDATE vertriebspartner SET status='beendet', beendet_am=coalesce(beendet_am, current_date), email=NULL, telefon=NULL, notiz=NULL,"
                        " video_link=NULL, kalender_token=NULL WHERE id=%s", (pid,))
        audit(cur, user, "partner_geloescht" if lage["art"] == "geloescht" else "partner_beendet_gesperrt", None, {"id": pid, "name": lage["name"], "behalten": list(lage["behalten"])})
    return lage
