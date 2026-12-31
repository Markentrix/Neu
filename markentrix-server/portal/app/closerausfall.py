"""Closer fällt aus (deaktiviert, abwesend, gesperrt): Der Admin bekommt je betroffenes Gespräch eine sichtbare Aufgabe. Es wird nichts automatisch umverteilt (Entscheidung B06)."""
from . import closerzeiten, push
from .db import tx


def auto_lauf() -> int:
    """Legt je künftigem Gespräch eines ausgefallenen Closers eine Aufgabe an (einmal je Gespräch). Gibt die Zahl neuer Aufgaben zurück."""
    from .routes_buchung import TZ                                   # verzögert: Routen dürfen beim Laden nicht importiert werden
    from .routes_zusammenarbeit import admin_empfaenger
    neu = 0
    with tx("system") as cur:
        cur.execute("""SELECT g.id, g.start, g.ende, g.name, g.lead_id, v.name AS closer, v.status, v.abwesend_von, v.abwesend_bis, v.sperrzeiten
                       FROM gespraechstermine g JOIN vertriebspartner v ON v.id = g.closer_id
                       WHERE g.status='gebucht' AND g.start > now() AND g.start < now() + interval '30 days' ORDER BY g.start""")
        for g in cur.fetchall():
            tag = g["start"].astimezone(TZ).date()
            if g["status"] != "aktiv":
                grund = "ist deaktiviert"
            elif g["abwesend_von"] and g["abwesend_bis"] and g["abwesend_von"] <= tag <= g["abwesend_bis"]:
                grund = "ist an diesem Tag abwesend"
            elif closerzeiten.gesperrt(g["sperrzeiten"], g["start"], g["ende"]):
                grund = "hat zu dieser Zeit eine Sperrzeit"
            else:
                continue
            wann = g["start"].astimezone(TZ).strftime("%d.%m.%Y %H:%M")
            cur.execute("""INSERT INTO aufgaben (kunden_id, titel, beschreibung, zustaendig, quelle, auto_schluessel)
                           VALUES (NULL, %s, %s, %s, 'auto', %s) ON CONFLICT (auto_schluessel) DO NOTHING""",
                        (f"Gespräch ohne Closer: {g['name'][:60]} am {wann}",
                         f"{g['closer']} {grund}. Bitte das Gespräch einem anderen Closer zuteilen oder verschieben (Lead öffnen → Closer ändern).",
                         admin_empfaenger(cur), f"closer-ausfall-{g['id']}"))
            if cur.rowcount:
                neu += 1
                push.senden(push.admins(cur), "Gespräch ohne Closer", f"{g['name'][:60]} am {wann}: {g['closer']} {grund}.", "/admin#aufgaben", "closerausfall")
    return neu
