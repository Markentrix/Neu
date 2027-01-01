"""E02/E10: Wiederholungsschutz. Der Browser schickt je Eintrag eine feste Kennung (Kopfzeile X-MK-Vorgang).
Kam dieselbe Kennung desselben Benutzers schon an, wird die gespeicherte Antwort geliefert und nichts doppelt geschrieben."""
import json
import re

from fastapi import HTTPException, Request

_OK = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def kennung(request: Request) -> str | None:
    k = request.headers.get("x-mk-vorgang")
    if not k:
        return None
    if not _OK.match(k):
        raise HTTPException(400, "Ungültige Vorgangskennung.")
    return k


def gespeichert(cur, user: dict, k: str | None, pfad: str):
    """Sperrt die Kennung für die Transaktion. Liefert (True, Antwort), wenn der Vorgang schon verarbeitet wurde, sonst (False, None)."""
    if not k:
        return False, None
    cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (str(user["id"]) + ":" + k,))
    cur.execute("SELECT pfad, antwort FROM vorgangskennungen WHERE benutzer_id=%s AND kennung=%s", (str(user["id"]), k))
    r = cur.fetchone()
    if not r:
        return False, None
    if r["pfad"] != pfad:
        raise HTTPException(409, "Diese Vorgangskennung gehört zu einer anderen Anfrage.")
    return True, r["antwort"]


def merken(cur, user: dict, k: str | None, pfad: str, antwort) -> None:
    if k:
        cur.execute("INSERT INTO vorgangskennungen (kennung, benutzer_id, pfad, antwort) VALUES (%s,%s,%s,%s::jsonb) ON CONFLICT DO NOTHING",
                    (k, str(user["id"]), pfad, json.dumps(antwort, default=str)))
