"""„Dein nächster Schritt“ auf Heute (Vertrieb): das, was nicht der nächste Anruf ist, aber als Nächstes Wirkung hat.
Reihenfolge: Gespräch in den nächsten 2 Stunden, Angebot ohne Reaktion seit 3 Tagen, Gespräch heute oder morgen. Nichts davon: keine Karte."""
from fastapi import APIRouter, Depends

from .db import tx
from .security import require_vertrieb

router = APIRouter(prefix="/api/vertrieb")


@router.get("/naechster-schritt")
def naechster_schritt(user: dict = Depends(require_vertrieb)):
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        cur.execute("""SELECT g.start, g.lead_id, coalesce(l.firma, g.name) AS firma, extract(epoch FROM g.start - now()) / 60 AS minuten
                       FROM gespraechstermine g JOIN leads l ON l.id = g.lead_id
                       WHERE g.status='gebucht' AND g.start >= now() - interval '30 minutes' AND g.start < now() + interval '36 hours'
                         AND (l.vertriebspartner_id=%s OR l.closer_id=%s) ORDER BY g.start LIMIT 1""", (pid, pid))
        g = cur.fetchone()
        if g and g["minuten"] < 120:
            return {"schritt": {"art": "gespraech", "titel": "Gespräch gleich vorbereiten", "text": f"{g['firma']} um {g['start'].astimezone().strftime('%H:%M')} Uhr. Notizen und Leitfaden ansehen.", "link": "#lead/" + str(g["lead_id"]), "knopf": "Vorbereiten"}}
        cur.execute("""SELECT b.lead_id, coalesce(l.firma,'') AS firma, (current_date - b.versendet_am::date) AS tage FROM belege b JOIN leads l ON l.id=b.lead_id
                       WHERE b.art='angebot' AND b.status IN ('gestellt','versendet') AND b.versendet_am < now() - interval '3 days'
                         AND (l.vertriebspartner_id=%s OR l.closer_id=%s) AND l.status NOT IN ('gewonnen','verloren','tot','gesperrt') ORDER BY b.versendet_am LIMIT 1""", (pid, pid))
        a = cur.fetchone()
        if a:
            return {"schritt": {"art": "angebot", "titel": "Angebot nachfassen", "text": f"{a['firma']}: Das Angebot liegt seit {a['tage']} Tagen ohne Antwort. Ein kurzer Anruf klärt es.", "link": "#lead/" + str(a["lead_id"]), "knopf": "Lead öffnen"}}
        if g:
            return {"schritt": {"art": "gespraech", "titel": "Nächstes Gespräch", "text": f"{g['firma']} am {g['start'].astimezone().strftime('%d.%m. um %H:%M')} Uhr.", "link": "#lead/" + str(g["lead_id"]), "knopf": "Ansehen"}}
    return {"schritt": None}
