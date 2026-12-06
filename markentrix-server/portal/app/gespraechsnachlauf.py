"""Nachlauf nach dem Erstgespräch: Wird das Ergebnis nicht festgehalten, erinnert das Portal Setter und Closer und setzt den Lead wieder auf Wiedervorlage.
1 Stunde nach dem Termin: Push „Wie lief das Gespräch?“. 24 Stunden danach: Lead bleibt nicht auf „Termin“ hängen, Wiedervorlage heute, Eintrag im Verlauf."""
from datetime import datetime, timedelta, timezone

from . import push
from .db import tx

OFFEN = "('termin','antwort','neu','kontaktiert')"   # Lead noch nicht weiterbewegt = Ergebnis fehlt


def gespraech_nachlauf(cfg):
    with tx("system") as cur:
        cur.execute(f"""SELECT g.id, g.name, g.lead_id, g.nachlauf, g.start, l.firma, l.vertriebspartner_id, l.closer_id
                        FROM gespraechstermine g JOIN leads l ON l.id = g.lead_id
                        WHERE g.status='gebucht' AND g.nachlauf < 2 AND g.start < now() - interval '1 hour' AND g.start > now() - interval '5 days' AND l.status IN {OFFEN}
                        ORDER BY g.start LIMIT 100 FOR UPDATE OF g SKIP LOCKED""")
        zeilen = cur.fetchall()
        meldungen = []
        for z in zeilen:
            spaet = z["start"] < datetime.now(timezone.utc) - timedelta(hours=24)
            stufe = 2 if spaet else 1
            if stufe == z["nachlauf"]:
                continue
            cur.execute("UPDATE gespraechstermine SET nachlauf=%s WHERE id=%s", (stufe, z["id"]))
            ids = push.partner(cur, z["vertriebspartner_id"]) if z["vertriebspartner_id"] else push.admins(cur)
            if z["closer_id"]:
                ids = ids + [i for i in push.partner(cur, z["closer_id"]) if i not in ids]
            if stufe == 2:
                cur.execute("UPDATE leads SET wiedervorlage_am=current_date, status=CASE WHEN status='termin' THEN 'antwort' ELSE status END WHERE id=%s", (z["lead_id"],))
                cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,'system')",
                            (z["lead_id"], "Zum Gespräch wurde kein Ergebnis festgehalten (Termin ggf. nicht stattgefunden). Lead steht auf Wiedervorlage: bitte nachfassen und einen neuen Termin anbieten."))
            meldungen.append((ids, stufe, z))
    for ids, stufe, z in meldungen:
        if stufe == 1:
            push.senden(ids, "Wie lief das Gespräch?", f"{z['firma']}: Bitte Ergebnis festhalten (Kontakt festhalten oder Angebot anfragen).", f"/vertrieb#lead/{z['lead_id']}", f"nachlauf-{z['id']}")
        else:
            push.senden(ids, "Gespräch ohne Ergebnis", f"{z['firma']}: Kein Ergebnis erfasst. Der Lead steht heute auf Wiedervorlage: nachfassen oder neu terminieren.", f"/vertrieb#lead/{z['lead_id']}", f"nachlauf-{z['id']}")
