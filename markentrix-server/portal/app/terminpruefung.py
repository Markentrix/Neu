"""N06/N07: Eine gemeinsame Prüfung für alle Wege, auf denen ein Gespräch einem Closer gehört oder gehören soll
(Übergabe, Admin-Zuteilung, Sammelzuteilung, Neuverteilung, Zurücknehmen, Terminvorschlag, öffentliche Buchung).
Regel: Ein zugeordneter Closer muss aktiv und als Closer angelegt sein, darf zur Gesprächszeit nicht abwesend oder gesperrt sein und kein anderes Gespräch haben,
das sich überschneidet. Alle Schreibwege nehmen vorher dieselbe Sperre wie die Terminbuchung, damit zwei parallele Vorgänge nicht beide „frei“ sehen."""
from datetime import timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from . import kapazitaet

TZ = ZoneInfo("Europe/Berlin")
SPERR_SCHLUESSEL = 7270001      # derselbe Schlüssel wie routes_buchung.termin_sperre


def sperre(cur):
    cur.execute("SELECT pg_advisory_xact_lock(%s)", (SPERR_SCHLUESSEL,))


def _wann(d) -> str:
    return d.astimezone(TZ).strftime("%d.%m.%Y %H:%M")


def konflikte(cur, lid, closer_id) -> list[dict]:
    """Künftige Gespräche des Leads, die der Closer nicht führen kann (mit Grund). Leer = alles in Ordnung (oder kein Closer)."""
    if not closer_id:
        return []
    cur.execute("SELECT id, start, ende FROM gespraechstermine WHERE lead_id=%s AND status='gebucht' AND start > now() ORDER BY start", (str(lid),))
    termine = cur.fetchall()
    if not termine:
        return []
    closers = kapazitaet.closer_laden(cur)
    mein = next((c for c in closers if str(c["id"]) == str(closer_id)), None)
    out = []
    for t in termine:
        if mein is None:
            grund = "ist nicht als aktiver Closer mit Zugang eingerichtet"
        elif not kapazitaet.closer_da(mein, t["start"], t["ende"]):
            grund = "ist zu dieser Zeit abwesend oder gesperrt"
        else:
            g, s = kapazitaet.belegung(cur, t["start"], t["ende"])
            if not kapazitaet.frei(closers, g, s, t["start"], t["ende"], closer_id=closer_id, ausser_id=t["id"], sperren_beachten=False):
                grund = "hat zu dieser Zeit schon ein anderes Gespräch"
            else:
                continue
        out.append({"id": str(t["id"]), "start": t["start"].astimezone(timezone.utc).isoformat(), "wann": _wann(t["start"]), "grund": grund})
    return out


def lead_closer_frei(cur, lid, start, ende, ausser_id=None) -> bool:
    """Neues Gespräch für einen Lead: Ist der zugeteilte Closer (falls vorhanden) zu dieser Zeit frei? Ohne Closer immer True (Kapazität prüft der Aufrufer)."""
    cur.execute("SELECT closer_id FROM leads WHERE id=%s", (str(lid),))
    l = cur.fetchone()
    if not l or not l["closer_id"]:
        return True
    return kapazitaet.frei_db(cur, start, ende, closer_id=l["closer_id"], ausser_id=ausser_id, sperren_beachten=False)


def pruefen(cur, lid, closer_id, uebersteuern: bool = False, grund: str | None = None) -> list[dict]:
    """Nimmt die Sperre und prüft. Bei Konflikt: 409 mit Liste, außer ein Admin übersteuert mit Begründung (dann Rückgabe der übersteuerten Konflikte; der Aufrufer protokolliert)."""
    sperre(cur)
    k = konflikte(cur, lid, closer_id)
    if not k:
        return []
    if uebersteuern:
        if not (grund or "").strip() or len(grund.strip()) < 5:
            raise HTTPException(400, "Zum Übersteuern bitte eine Begründung (mindestens 5 Zeichen) angeben.")
        return k
    raise HTTPException(409, {"fehler": "termin_konflikt", "meldung": "Der Closer kann das Gespräch nicht übernehmen: " + "; ".join(f"{x['wann']} {x['grund']}" for x in k[:3]) + ".", "konflikte": k})


def uebersteuert_protokollieren(cur, lid, konflikte_liste: list, grund: str, wer: str):
    cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,%s)",
                (str(lid), "Admin hat die Terminprüfung übersteuert (" + "; ".join(f"{x['wann']} {x['grund']}" for x in konflikte_liste[:3]) + "). Begründung: " + grund.strip(), wer))
