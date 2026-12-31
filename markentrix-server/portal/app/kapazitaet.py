"""Gesprächs-Kapazität je Closer (Entscheidung B02): Mehrere Closer dürfen gleichzeitig Gespräche führen, ein Closer nur eines.
Ein Zeitfenster ist frei, wenn weniger Gespräche überlappen, als Closer zu dieser Zeit da sind (mindestens 1: der Admin/ein nicht zugeteilter Termin).
Gibt es keine aktiven Closer, gilt wie bisher: ein Gespräch zur Zeit. Blockaden im Admin-Kalender sperren das Zeitfenster für alle."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import closerzeiten

TZ = ZoneInfo("Europe/Berlin")


def closer_laden(cur) -> list[dict]:
    cur.execute("""SELECT v.id, v.abwesend_von, v.abwesend_bis, v.sperrzeiten FROM vertriebspartner v
                   WHERE v.status='aktiv' AND v.unterrolle IN ('closer','beides')
                     AND EXISTS (SELECT 1 FROM benutzer b WHERE b.vertriebspartner_id = v.id AND b.aktiv AND b.passwort_hash IS NOT NULL)""")
    return cur.fetchall()


def closer_da(c: dict, start: datetime, ende: datetime) -> bool:
    tag = start.astimezone(TZ).date()
    if c["abwesend_von"] and c["abwesend_bis"] and c["abwesend_von"] <= tag <= c["abwesend_bis"]:
        return False
    return not closerzeiten.gesperrt(c["sperrzeiten"], start, ende)


def belegung(cur, von: datetime, bis: datetime) -> tuple[list, list]:
    """(Gespräche [(start, ende, closer_id, id)], Admin-Kalender-Blockaden [(start, ende)]) im Zeitraum."""
    cur.execute("SELECT start, ende, closer_id, id FROM gespraechstermine WHERE status='gebucht' AND ende > %s AND start < %s", (von, bis))
    g = [(r["start"], r["ende"], r["closer_id"], r["id"]) for r in cur.fetchall()]
    cur.execute("SELECT start, ende FROM kalender_eintraege WHERE ende > %s AND start < %s", (von, bis))
    return g, [(r["start"], r["ende"]) for r in cur.fetchall()]


def frei(closers: list, gespraeche: list, sperren: list, start: datetime, ende: datetime, closer_id=None, ausser_id=None, sperren_beachten=True) -> bool:
    if sperren_beachten and any(b0 < ende and b1 > start for b0, b1 in sperren):
        return False
    ueber = [g for g in gespraeche if str(g[3]) != str(ausser_id) and g[0] < ende and g[1] > start]
    if closer_id:
        # N06: Ist ein Closer fest zugeordnet, zählt genau dieser: aktiv, Rolle Closer, nicht abwesend, keine Sperrzeit, kein überschneidender eigener Termin.
        # Die Kapazität anderer Closer darf einen belegten oder nicht verfügbaren zugeordneten Closer nie „freimachen“.
        mein = next((c for c in closers if str(c["id"]) == str(closer_id)), None)
        if mein is None or not closer_da(mein, start, ende):
            return False
        return not any(str(g[2]) == str(closer_id) for g in ueber)
    if not closers:
        return not ueber
    da = sum(1 for c in closers if closer_da(c, start, ende))
    return len(ueber) < max(1, da)


def frei_db(cur, start: datetime, ende: datetime, closer_id=None, ausser_id=None, sperren_beachten=True) -> bool:
    g, s = belegung(cur, start - timedelta(hours=1), ende + timedelta(hours=1))
    return frei(closer_laden(cur), g, s, start, ende, closer_id, ausser_id, sperren_beachten)
