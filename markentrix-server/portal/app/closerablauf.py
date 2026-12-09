"""Closer-Ablauf: Termin gehört dem Closer, Übergabe-Vorschlag aus dem Gesprächsbogen, Liste „Neu übergeben“ mit Wartezeit
und Erinnerungen (Übergabe noch nicht angesehen, Gespräch war, Ergebnis fehlt). Keine Geld- oder Provisionslogik."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from psycopg import errors

import re

from . import config, mailer, push, uebergabe as ueb
from .db import tx
from .security import require_vertrieb

router = APIRouter(prefix="/api/vertrieb")
TZ = ZoneInfo("Europe/Berlin")
ABGESCHLOSSEN = ("gewonnen", "verloren", "tot", "gesperrt", "consent_ausstehend")


def termin_zuordnen(cur, lid) -> int:
    """Bestehende künftige Gespräche des Leads gehören ab jetzt dem Closer des Leads (oder niemandem, wenn keiner zugeteilt ist)."""
    cur.execute("""UPDATE gespraechstermine g SET closer_id = l.closer_id FROM leads l
                   WHERE g.lead_id = l.id AND l.id = %s AND g.status = 'gebucht' AND g.start > now() AND g.closer_id IS DISTINCT FROM l.closer_id""", (str(lid),))
    return cur.rowcount


def closer_von_lead(cur, lid) -> dict | None:
    """Der Closer des Leads (Name, Mail, Id) oder None."""
    cur.execute("SELECT c.id, c.name, c.email FROM leads l JOIN vertriebspartner c ON c.id = l.closer_id WHERE l.id = %s", (str(lid),))
    return cur.fetchone()


def rueckmeldung(cur, l: dict, user: dict, was: str):
    """Hält der Closer ein Ergebnis fest, erfährt es der Setter. Rückgabe = Meldung für push.senden oder None (nicht der Closer, kein Setter, derselbe Mensch)."""
    pid = str(user.get("vertriebspartner_id") or "")
    if not pid or str(l.get("closer_id") or "") != pid or not l.get("vertriebspartner_id") or str(l["vertriebspartner_id"]) == pid:
        return None
    cur.execute("SELECT name FROM vertriebspartner WHERE id = %s", (pid,))
    n = (cur.fetchone() or {}).get("name") or "Der Closer"
    return (push.partner(cur, l["vertriebspartner_id"]), "Rückmeldung vom Closer", f"{l['firma']}: {n} hat festgehalten: {was}", f"/vertrieb#lead/{l['id']}", f"rueck-{l['id']}")


def vorschlag(cur, lid) -> dict:
    """Übergabetext aus dem Gesprächsbogen (höchstens 1000 Zeichen) und was dazu noch fehlt."""
    u = ueb.uebersicht(cur, lid)
    felder = [("Termin", u["termin"]), ("Gesehen", u["gesehen"]), ("Er sagt", u["zitate"]), ("Verlust", u["verlust"]), ("Zahlen", u["zahlen"]),
              ("Ziel", " – ".join(x for x in (u["ziel"], u["ziel_nach"]) if x)), ("Entscheidung", " – ".join(x for x in (u["entscheidung"], u["entscheidung_nach"]) if x)),
              ("Einwände", u["einwaende"]), ("Hinweise", u["hinweise"])]
    text = ""
    for k, v in felder:
        v = " ".join(str(v or "").split())
        if not v:
            continue
        zeile = f"{k}: {v[:230]}{'…' if len(v) > 230 else ''}"
        rest = 1000 - len(text) - (1 if text else 0)
        if rest < 40:
            break
        if len(zeile) > rest:
            zeile = zeile[:rest - 1].rstrip() + "…"
        text += ("\n" if text else "") + zeile
    hinweise = []
    if not any(u[k] for k in ("verlust", "ziel", "entscheidung", "zahlen")):
        hinweise.append("Im Gesprächsbogen steht noch nichts. Der Closer weiß dann nur, was du hier schreibst.")
    if not u["termin"]:
        hinweise.append("Es ist noch kein Gespräch gebucht. Buche zuerst den Termin, dann steht er beim Closer im Kalender.")
    cur.execute("SELECT email, abgemeldet FROM leads WHERE id = %s", (str(lid),))
    l = cur.fetchone() or {}
    mail_ok = bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", (l.get("email") or "").strip())) and not l.get("abgemeldet")
    return {"text": text, "hinweise": hinweise, "termin": u["termin"], "kunde_mail_moeglich": bool(u["termin"]) and mail_ok}


@router.get("/leads/{lid}/uebergabe-vorschlag")
def uebergabe_vorschlag(lid: str, user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        try:
            cur.execute("SELECT id FROM leads WHERE id=%s AND (vertriebspartner_id=%s OR closer_id=%s)", (lid, user["vertriebspartner_id"], user["vertriebspartner_id"]))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Lead nicht gefunden.")
        l = cur.fetchone()
        if not l:
            raise HTTPException(404, "Lead nicht gefunden.")
        return vorschlag(cur, l["id"])


def _stunden(t) -> int | None:
    return int((datetime.now(timezone.utc) - t).total_seconds() // 3600) if t else None


@router.get("/closer/uebersicht")
def uebersicht(user: dict = Depends(require_vertrieb)):
    """Für den Closer: neu übergebene Leads (noch nicht angesehen), Gespräche ohne Ergebnis und die nächsten Gespräche."""
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        cur.execute("""SELECT l.id, l.firma, l.closer_zugeteilt_am AS seit, l.closer_gesehen_am AS gesehen, s.name AS setter,
                              (SELECT g.start FROM gespraechstermine g WHERE g.lead_id = l.id AND g.status = 'gebucht' AND g.start > now() ORDER BY g.start LIMIT 1) AS termin
                       FROM leads l LEFT JOIN vertriebspartner s ON s.id = l.vertriebspartner_id
                       WHERE l.closer_id = %s AND l.closer_gesehen_am IS NULL AND l.status <> ALL(%s) ORDER BY l.closer_zugeteilt_am NULLS LAST LIMIT 50""", (pid, list(ABGESCHLOSSEN)))
        neu = [{"id": str(r["id"]), "firma": r["firma"], "setter": r["setter"] or "", "wartet_stunden": _stunden(r["seit"]), "termin": r["termin"].isoformat() if r["termin"] else None} for r in cur.fetchall()]
        cur.execute("""SELECT l.id, l.firma, max(g.ende) AS ende FROM leads l JOIN gespraechstermine g ON g.lead_id = l.id AND g.status = 'gebucht' AND g.ende < now()
                       WHERE l.closer_id = %s AND l.status = 'termin' GROUP BY l.id, l.firma ORDER BY max(g.ende) LIMIT 50""", (pid,))
        offen = [{"id": str(r["id"]), "firma": r["firma"], "ende": r["ende"].isoformat()} for r in cur.fetchall()]
        cur.execute("""SELECT l.id, l.firma, g.start FROM gespraechstermine g JOIN leads l ON l.id = g.lead_id
                       WHERE g.closer_id = %s AND g.status = 'gebucht' AND g.start > now() AND g.start < now() + interval '14 days' ORDER BY g.start LIMIT 50""", (pid,))
        kommend = [{"id": str(r["id"]), "firma": r["firma"], "start": r["start"].isoformat()} for r in cur.fetchall()]
    return {"neu": neu, "ergebnis_offen": offen, "kommend": kommend}


def auto_lauf(stunde: int | None = None):
    """Jede Minute: (1) Übergabe seit 3 Stunden nicht angesehen → Meldung an den Closer, (2) Gespräch seit 2 Stunden vorbei, Lead noch auf „Termin“ → Meldung zum Ergebnis.
    Nur zwischen 8 und 20 Uhr, jede Meldung genau einmal."""
    if not 8 <= (datetime.now(TZ).hour if stunde is None else stunde) < 20:
        return
    meldungen = []
    with tx("system") as cur:
        cur.execute("""SELECT id, firma, closer_id FROM leads WHERE closer_id IS NOT NULL AND closer_gesehen_am IS NULL AND NOT uebergabe_erinnert
                       AND closer_zugeteilt_am < now() - interval '3 hours' AND status <> ALL(%s) LIMIT 50""", (list(ABGESCHLOSSEN),))
        for l in cur.fetchall():
            cur.execute("UPDATE leads SET uebergabe_erinnert = true WHERE id = %s", (l["id"],))
            meldungen.append((push.partner(cur, l["closer_id"]), "Übergabe wartet auf dich", f"{l['firma']}: Die Übergabe ist noch nicht angesehen. Bitte kurz lesen, der Kunde wartet.", f"/vertrieb#lead/{l['id']}", f"uebergabe-{l['id']}"))
        cur.execute("""SELECT g.id AS gid, l.id, l.firma, coalesce(l.closer_id, l.vertriebspartner_id) AS wer FROM gespraechstermine g JOIN leads l ON l.id = g.lead_id
                       WHERE g.status = 'gebucht' AND NOT g.nachgefragt AND g.ende < now() - interval '2 hours' AND g.ende > now() - interval '7 days' AND l.status = 'termin' LIMIT 50""")
        for g in cur.fetchall():
            cur.execute("UPDATE gespraechstermine SET nachgefragt = true WHERE id = %s", (g["gid"],))
            if g["wer"]:
                meldungen.append((push.partner(cur, g["wer"]), "Gespräch war: Ergebnis eintragen", f"{g['firma']}: Wie ist es gelaufen? Bitte Ergebnis, Angebot oder Wiedervorlage eintragen.", f"/vertrieb#lead/{g['id']}", f"nachgefragt-{g['gid']}"))
    for ids, titel, text, link, tag in meldungen:
        push.senden(ids, titel, text, link, tag)
        _mail_ohne_push(ids, titel, text, link)


def _mail_ohne_push(ids: list, titel: str, text: str, link: str):
    """Hat der Empfänger kein Gerät für Push eingerichtet, bekommt er die Erinnerung stattdessen per Mail."""
    if not ids:
        return
    with tx("system") as cur:
        cur.execute("SELECT count(*) AS n FROM push_abos WHERE benutzer_id = ANY(%s::uuid[])", ([str(i) for i in ids],))
        if cur.fetchone()["n"]:
            return
        cur.execute("SELECT email FROM benutzer WHERE id = ANY(%s::uuid[]) AND email IS NOT NULL", ([str(i) for i in ids],))
        adressen = [r["email"] for r in cur.fetchall()]
    for a in adressen:
        mailer.senden(a, titel, f"Hallo,\n\n{text}\n\nZum Lead: {config.BASE_URL}{link}\n\nViele Grüße\nDein Markentrix-Team", art="erinnerung", automatisch=True)


def gespraech_gleich():
    """Zehn Minuten vor dem Gespräch: Meldung an den Closer mit Tipp auf den Lead (dort steht der Knopf für den Videolink). Jede Meldung einmal, rund um die Uhr."""
    meldungen = []
    with tx("system") as cur:
        cur.execute("""SELECT g.id AS gid, l.id, l.firma, g.closer_id FROM gespraechstermine g JOIN leads l ON l.id = g.lead_id
                       WHERE g.status = 'gebucht' AND NOT g.erinnert_10 AND g.closer_id IS NOT NULL AND g.start > now() AND g.start <= now() + interval '10 minutes' LIMIT 50""")
        for g in cur.fetchall():
            cur.execute("UPDATE gespraechstermine SET erinnert_10 = true WHERE id = %s", (g["gid"],))
            meldungen.append((push.partner(cur, g["closer_id"]), "Gespräch in 10 Minuten", f"{g['firma']}: Gleich geht es los. Tippe, um Übergabe und Videolink zu öffnen.", f"/vertrieb#lead/{g['id']}", f"gleich-{g['gid']}"))
    for ids, titel, text, link, tag in meldungen:
        push.senden(ids, titel, text, link, tag)
