"""Postfach-Abruf (IMAP, nur lesend). Liest ungelesene Mails mit BODY.PEEK: nichts wird als gelesen markiert, verschoben oder gelöscht.
Gespeichert werden nur Absender, Betreff und ein kurzer Textauszug (Datensparsamkeit, nach 90 Tagen gelöscht)."""
import email
import imaplib
import logging
import re
from email.header import decode_header, make_header
from email.utils import parseaddr

from . import einstellungen
from .db import tx

log = logging.getLogger("mk.postfach")
MAX_JE_LAUF = 50
VORSCHAU = 300
BOUNCE_ABSENDER = re.compile(r"^(mailer-daemon|postmaster)@", re.I)
BOUNCE_BETREFF = re.compile(r"undeliver|delivery status|zustellung|nicht zugestellt|returned mail|failure notice|delivery has failed", re.I)
ADRESSE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


def _kopf(wert) -> str:
    try:
        return str(make_header(decode_header(wert or ""))).strip()
    except Exception:  # noqa: BLE001
        return (wert or "").strip()


def _text(msg) -> str:
    teile = []
    for t in (msg.walk() if msg.is_multipart() else [msg]):
        if t.get_content_type() in ("text/plain", "message/delivery-status", "text/rfc822-headers"):
            try:
                teile.append((t.get_payload(decode=True) or b"").decode(t.get_content_charset() or "utf-8", "replace") if t.get_content_type() == "text/plain"
                             else str(t.get_payload()))
            except Exception:  # noqa: BLE001
                pass
    return re.sub(r"\s+", " ", " ".join(teile)).strip()


def auswerten(roh: bytes) -> dict | None:
    """Zerlegt eine Mail. Gibt None zurück, wenn keine Message-ID oder kein Absender da ist."""
    msg = email.message_from_bytes(roh)
    mid = (msg.get("Message-ID") or "").strip()
    absender = parseaddr(msg.get("From") or "")[1].lower()
    if not mid or not absender:
        return None
    betreff = re.sub(r"\s+", " ", _kopf(msg.get("Subject")))[:200]
    text = _text(msg)
    bounce = bool(BOUNCE_ABSENDER.match(absender) or (BOUNCE_BETREFF.search(betreff) and absender.split("@")[0] in ("mailer-daemon", "postmaster", "mail-daemon")))
    empfaenger = None
    if bounce:
        m = re.search(r"(?:Final-Recipient|Original-Recipient):\s*(?:rfc822;)?\s*<?([^\s<>;]+@[^\s<>;]+)", text, re.I) or re.search(r"(?:to|an)\s*:?\s*<?(" + ADRESSE.pattern + ")", text, re.I)
        if m:
            empfaenger = m.group(1).lower().strip(".,;")
    return {"message_id": mid[:300], "absender": absender[:254], "betreff": betreff, "vorschau": text[:VORSCHAU], "bounce": bounce, "empfaenger": empfaenger}


def _zuordnen(cur, adr: str):
    cur.execute("SELECT id FROM kunden WHERE lower(email)=%s UNION SELECT kunden_id FROM benutzer WHERE lower(email)=%s AND kunden_id IS NOT NULL LIMIT 1", (adr, adr))
    r = cur.fetchone()
    if r:
        return r["id"], None
    cur.execute("SELECT id, kunden_id FROM leads WHERE lower(email)=%s ORDER BY erstellt_am DESC LIMIT 1", (adr,))
    r = cur.fetchone()
    return (r["kunden_id"], r["id"]) if r and r["kunden_id"] else (None, r["id"] if r else None)


def verarbeiten(cur, m: dict) -> str:
    """Legt die Mail ab. Rückläufer markieren die zuletzt gesendete Mail an die Adresse als zurückgekommen."""
    if m["bounce"] and m["empfaenger"]:
        cur.execute("""UPDATE mail_verlauf SET zurueck=true, zurueck_am=now() WHERE id=(SELECT id FROM mail_verlauf WHERE lower(an)=%s AND ok AND NOT uebersprungen AND NOT zurueck ORDER BY zeit DESC LIMIT 1)
                       RETURNING kunden_id, lead_id""", (m["empfaenger"],))
        r = cur.fetchone()
        kid, lid = (r["kunden_id"], r["lead_id"]) if r else _zuordnen(cur, m["empfaenger"])
        art = "rueckblaeufer"
    else:
        kid, lid = _zuordnen(cur, m["absender"])
        art = "eingang"
    cur.execute("""INSERT INTO postfach_eingang (message_id, absender, betreff, vorschau, art, kunden_id, lead_id) VALUES (%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (message_id) DO NOTHING RETURNING id""", (m["message_id"], m["absender"], m["betreff"], m["vorschau"], art, kid, lid))
    if not cur.fetchone():
        return "doppelt"
    return art if (kid or lid) else "offen"


def _verbinden(c: dict):
    k = imaplib.IMAP4_SSL(c["host"], int(c.get("port") or 993), timeout=30)
    k.login(c["benutzer"], einstellungen.entschluesseln(c.get("passwort_verschluesselt")) or c.get("passwort", ""))
    return k


def abrufen(c: dict, verbinden=None) -> dict:
    """Ein Abruf. `verbinden` ist für Tests austauschbar (liefert ein imaplib-ähnliches Objekt)."""
    zaehler = {"gelesen": 0, "zugeordnet": 0, "offen": 0, "rueckblaeufer": 0, "doppelt": 0, "fehler": 0}
    k = (verbinden or _verbinden)(c)
    try:
        k.select(c.get("ordner") or "INBOX", readonly=True)
        typ, daten = k.search(None, "UNSEEN")
        nummern = (daten[0].split() if typ == "OK" and daten and daten[0] else [])[-MAX_JE_LAUF:]
        for n in nummern:
            try:
                typ, teile = k.fetch(n, "(BODY.PEEK[])")
                roh = next((t[1] for t in teile if isinstance(t, tuple)), None)
                m = auswerten(roh) if roh else None
                if not m:
                    continue
                with tx("system") as cur:
                    e = verarbeiten(cur, m)
                zaehler["gelesen"] += 1
                if e == "doppelt":
                    zaehler["doppelt"] += 1
                elif e == "offen":
                    zaehler["offen"] += 1
                else:
                    zaehler["rueckblaeufer" if e == "rueckblaeufer" else "zugeordnet"] += 1
            except Exception:  # noqa: BLE001
                zaehler["fehler"] += 1
                log.debug("Mail nicht verarbeitet", exc_info=True)
    finally:
        try:
            k.logout()
        except Exception:  # noqa: BLE001
            pass
    return zaehler
