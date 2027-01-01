"""A06: Eine Kundenfreigabe gehört eindeutig zu dem Stand, den der Kunde gesehen hat. Der Stand (Titel, Art, Inhalt, Version, Dateien mit Prüfsumme)
wird als Prüfsumme berechnet; beim Entscheiden wird er festgehalten. Ändert sich der Inhalt zwischen Ansehen und Entscheiden, gilt die Entscheidung nicht."""
import hashlib
import json

from fastapi import HTTPException


def stand(cur, fid) -> dict:
    cur.execute("SELECT titel, art, inhalt, version FROM kundenfreigaben WHERE id=%s", (str(fid),))
    f = cur.fetchone()
    if not f:
        raise HTTPException(404, "Freigabe nicht gefunden.")
    cur.execute("SELECT name, mime, groesse, encode(sha256(daten), 'hex') AS sha256 FROM dateien WHERE freigabe_id=%s ORDER BY name, erstellt_am, id", (str(fid),))
    return {"titel": f["titel"], "art": f["art"], "inhalt": f["inhalt"] or "", "version": f["version"], "dateien": cur.fetchall()}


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
