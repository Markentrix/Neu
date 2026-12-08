"""Zufriedenheitsumfrage nach Projektabschluss: Einige Tage nach der Schlussrechnung liegt im Kundenportal eine kurze Umfrage bereit.
Eine Mail gibt es nur mit Einwilligung des Kunden (Werbung im Sinne des UWG). Standard aus; Einstellung „umfrage“ (projekt_aktiv, projekt_tage)."""
import logging

from . import einstellungen, mailer
from .db import tx

log = logging.getLogger("projektumfrage")
STANDARD = {"projekt_aktiv": False, "projekt_tage": 5, "link_allen": False}


def einst(cur) -> dict:
    return {**STANDARD, **(einstellungen.lesen(cur, "umfrage") or {})}


def lauf() -> int:
    """Legt für abgeschlossene Projekte (ausgestellte Schlussrechnung, genug Tage her) eine Umfrage an. Gibt die Anzahl zurück."""
    with tx("system") as cur:
        e = einst(cur)
        if not e["projekt_aktiv"]:
            return 0
        tage = max(1, min(60, int(e["projekt_tage"])))
        cur.execute("""INSERT INTO kunden_umfragen (kunden_id, art, beleg_id)
                       SELECT DISTINCT ON (b.kunden_id) b.kunden_id, 'projekt', b.id FROM belege b JOIN kunden k ON k.id = b.kunden_id
                       WHERE b.art='rechnung' AND b.rechnungsart='schluss' AND b.status IN ('gestellt','versendet','bezahlt') AND b.storno_von IS NULL
                         AND b.datum <= current_date - %s AND b.datum >= current_date - 90 AND k.status = 'aktiv' AND NOT k.referenzkunde
                         AND NOT EXISTS (SELECT 1 FROM kunden_umfragen u WHERE u.beleg_id = b.id)
                         AND NOT EXISTS (SELECT 1 FROM kunden_umfragen u WHERE u.kunden_id = b.kunden_id AND u.beantwortet_am IS NULL AND NOT u.verfallen)
                         AND NOT EXISTS (SELECT 1 FROM kunden_umfragen u WHERE u.kunden_id = b.kunden_id AND u.angelegt_am > now() - interval '30 days')
                       ORDER BY b.kunden_id, b.datum DESC LIMIT 30 RETURNING id, kunden_id""", (tage,))
        neu = cur.fetchall()
        ziele = []
        for u in neu:
            cur.execute("SELECT erteilt FROM kunden_einwilligungen WHERE kunden_id=%s AND art='umfrage_mail' ORDER BY zeit DESC LIMIT 1", (u["kunden_id"],))
            z = cur.fetchone()
            if z and z["erteilt"]:
                cur.execute("SELECT ansprechpartner, email FROM kunden WHERE id=%s", (u["kunden_id"],))
                k = cur.fetchone()
                ziele.append((u["id"], k["email"], k["ansprechpartner"]))
    for uid, an, name in ziele:
        try:
            if (an or "").strip():
                mailer.umfrage_projekt_einladung(an.strip(), name)
                with tx("system") as cur:
                    cur.execute("UPDATE kunden_umfragen SET mail_gesendet_am = now() WHERE id=%s", (uid,))
        except Exception:  # noqa: BLE001
            log.exception("Projektumfrage-Mail %s", uid)
    return len(neu)
