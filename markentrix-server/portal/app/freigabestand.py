"""A06: Eine Kundenfreigabe gehört eindeutig zu dem Stand, den der Kunde gesehen hat. Der Stand (Titel, Art, Inhalt, Version, Dateien mit Prüfsumme)
wird als Prüfsumme berechnet; beim Entscheiden wird er festgehalten. Ändert sich der Inhalt zwischen Ansehen und Entscheiden, gilt die Entscheidung nicht."""
import hashlib
import json

from fastapi import HTTPException


MAX_DATEIEN = 5000
MAX_BYTES = 300 * 1024 * 1024


def demo_stand(name: str) -> dict | None:
    """B13: Dateistand einer Demo (Prüfsumme über alle Dateien mit Pfad). None, wenn die Demo nicht (mehr) existiert. Große Demos werden abgelehnt statt unvollständig geprüft."""
    from pathlib import Path

    from . import config
    wurzel = Path(config.SITES_ROOT) / "demos" / name
    if wurzel.is_symlink() or not wurzel.is_dir():
        return None
    h, n, gesamt = hashlib.sha256(), 0, 0
    for pfad in sorted(wurzel.rglob("*")):
        if pfad.is_symlink():
            raise HTTPException(400, "Die Demo enthält einen Verweis (Symlink) und kann nicht festgehalten werden.")
        if not pfad.is_file():
            continue
        n += 1
        gesamt += pfad.stat().st_size
        if n > MAX_DATEIEN or gesamt > MAX_BYTES:
            raise HTTPException(409, "Die Demo ist zu groß, um ihren Stand festzuhalten.")
        h.update(str(pfad.relative_to(wurzel)).encode() + b"\0")
        with pfad.open("rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                h.update(block)
        h.update(b"\1")
    return {"name": name, "dateien": n, "bytes": gesamt, "sha256": h.hexdigest()}


def stand(cur, fid) -> dict:
    cur.execute("SELECT titel, art, inhalt, version, demo_name FROM kundenfreigaben WHERE id=%s", (str(fid),))
    f = cur.fetchone()
    if not f:
        raise HTTPException(404, "Freigabe nicht gefunden.")
    cur.execute("SELECT name, mime, groesse, encode(sha256(daten), 'hex') AS sha256 FROM dateien WHERE freigabe_id=%s ORDER BY name, erstellt_am, id", (str(fid),))
    s = {"titel": f["titel"], "art": f["art"], "inhalt": f["inhalt"] or "", "version": f["version"], "dateien": cur.fetchall()}
    if f["demo_name"]:
        s["demo"] = demo_stand(f["demo_name"]) or {"name": f["demo_name"], "fehlt": True}      # B13: der Website-Stand gehört zum Freigabestand
    return s


def pruefsumme(s: dict) -> str:
    return hashlib.sha256(json.dumps(s, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def aktuell(cur, fid) -> tuple[dict, str]:
    s = stand(cur, fid)
    return s, pruefsumme(s)


def vor_entscheidung(cur, fid, angegeben: str | None) -> tuple[dict, str]:
    """Prüft vor dem Entscheiden (Zeile ist gesperrt): neuere Version vorhanden? Inhalt seit dem Ansehen geändert? Gibt (Stand, Prüfsumme) zurück."""
    cur.execute("SELECT 1 FROM kundenfreigaben WHERE vorgaenger_id=%s", (str(fid),))
    if cur.fetchone():
        raise HTTPException(409, "Dazu gibt es eine neuere Version. Bitte öffnen Sie die aktuelle Freigabe.")
    s, h = aktuell(cur, fid)
    if angegeben and angegeben != h:
        raise HTTPException(409, "Der Inhalt wurde seit Ihrem Ansehen geändert. Bitte laden Sie die Seite neu und prüfen Sie den aktuellen Stand.")
    return s, h


def festhalten(cur, fid, s: dict, h: str) -> None:
    cur.execute("UPDATE kundenfreigaben SET stand_hash=%s, freigegebener_stand=%s::jsonb WHERE id=%s", (h, json.dumps(s, ensure_ascii=False, default=str), str(fid)))


def gueltig(cur, fid) -> tuple[bool, str]:
    """B13/B14: Gilt die Freigabe noch für den heutigen Stand? Freigegeben, nicht überholt und der festgehaltene Stand (inkl. Website-Dateien der Demo) stimmt mit dem heutigen überein.
    Freigaben aus der Zeit vor der Bindung an die Demo-Dateien (ohne „demo“ im festgehaltenen Stand) werden ohne Demo-Anteil verglichen; nichts wird nachträglich ungültig geschrieben."""
    cur.execute("SELECT status, stand_hash, freigegebener_stand FROM kundenfreigaben WHERE id=%s", (str(fid),))
    f = cur.fetchone()
    if not f:
        return False, "Freigabe nicht gefunden."
    if f["status"] != "freigegeben":
        return False, "Die Freigabe liegt nicht vor (Status: " + f["status"] + ")."
    cur.execute("SELECT 1 FROM kundenfreigaben WHERE vorgaenger_id=%s", (str(fid),))
    if cur.fetchone():
        return False, "Es gibt eine neuere Version; die Freigabe gilt für den alten Stand."
    if not f["stand_hash"]:
        return True, "Freigabe liegt vor (ohne festgehaltenen Stand, Altbestand)."
    s, h = aktuell(cur, fid)
    if "demo" not in (f["freigegebener_stand"] or {}):
        s.pop("demo", None)
        h = pruefsumme(s)
    if h != f["stand_hash"]:
        return False, "Der freigegebene Stand (Text, Dateien oder Website-Demo) wurde nach der Freigabe geändert. Neue Freigabe erforderlich."
    return True, "Freigabe liegt zum aktuellen Stand vor."
