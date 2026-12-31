"""Mail-Freigabe: Mails, die ein Hintergrundjob von allein an Kunden oder Leads schicken würde, warten auf deine Freigabe.
Ab Werk ist die volle Automatik aus. Mails an das eigene Team und Mails, die jemand selbst auslöst (Login-Link, Bestätigungen, Klick auf „Senden“), sind nicht betroffen."""
import contextvars
import logging

from . import einstellungen, push
from .db import tx

log = logging.getLogger("mk.mailfreigabe")

class FreigabeFehler(Exception):
    """Die Mail konnte nicht zur Freigabe vorgemerkt werden. Sie darf dann auch nicht von allein rausgehen."""


QUELLE = contextvars.ContextVar("mk_mail_quelle", default=None)   # Name des laufenden Hintergrundjobs, sonst None
VORGEMERKT = "Zur Freigabe vorgemerkt."
# Zeitkritische Meldungen laufen immer von allein (sonst kämen sie zu spät): neue Anfragen, Terminerinnerungen
IMMER_AUTOMATISCH = {"anfragen_mails", "termin_erinnerungen", "gespraech_erinnerungen"}
QUELLEN_TEXT = {
    "lead_folgemails": "Nachfassen bei Interessenten", "funnel_folgemails": "Nachfassen nach dem Website-Check", "angebote_erinnern": "Angebot nachfassen",
    "angebote_abgelaufen": "Angebot abgelaufen", "mahnungen_automatisch": "Zahlungserinnerung / Mahnung", "avv_erinnerung": "Erinnerung Datenschutz-Vertrag",
    "avv_kunde_erinnerung": "Erinnerung Datenschutz-Vertrag", "vertrag_erinnerung": "Erinnerung Vertrag", "monatsberichte": "Monatsbericht",
    "kunden_feedback": "Zufriedenheitsumfrage", "umfragen_anlegen": "Zufriedenheitsumfrage", "aufgaben_automatisch": "Automatische Aufgabe",
    "website_erinnerungen": "Erinnerung Website", "website_bewertungen": "Bewertungsanfrage", "website_still": "Website ohne Anfragen",
    "website_online_meldungen": "Website ist online", "domain_erinnerung": "Erinnerung Domain", "gutschein_erinnerungen": "Erinnerung Gutschein",
    "anzahlung_fristen": "Erinnerung Anzahlung", "provisionsvorschau": "Provisionsvorschau",
}


def automatik_an(cur) -> bool:
    return bool((einstellungen.lesen(cur, "mailfreigabe") or {}).get("automatik"))


def _intern(cur, adr: str) -> bool:
    """Gehört die Adresse zum eigenen Team (Admins, Vertrieb, Absender, Alarm-Adresse)? Dann wird nichts zurückgehalten."""
    a = (adr or "").strip().lower()
    cur.execute("""SELECT 1 FROM benutzer WHERE lower(email)=%s AND rolle IN ('admin','vertrieb')
                   UNION SELECT 1 FROM vertriebspartner WHERE lower(email)=%s""", (a, a))
    if cur.fetchone():
        return True
    eig = {str((einstellungen.lesen(cur, k) or {}).get(f) or "").strip().lower() for k, f in (("smtp", "absender"), ("benachrichtigung", "alarm_email"), ("firma", "email"))}
    return a in eig


def abfangen(an, betreff, text, anhang=None, reply_to=None, von_name=None, kunden_id=None, art="system", vorlage=None, html=None, lead_id=None) -> bool:
    """True = die Mail wurde nicht gesendet, sondern zur Freigabe vorgemerkt. False = normal senden. Wirft FreigabeFehler, wenn das Vormerken scheitert (dann wird NICHT gesendet)."""
    quelle = QUELLE.get()
    if not quelle or quelle in IMMER_AUTOMATISCH:
        return False
    try:
        with tx("system") as cur:
            if automatik_an(cur) or _intern(cur, an):
                return False
            cur.execute("SELECT 1 FROM mail_ausgang WHERE status='wartet' AND lower(an)=lower(%s) AND betreff=%s", (an, betreff))
            if cur.fetchone():
                return True                                   # genau diese Mail wartet schon
            import base64
            import json
            from .mailer import anhaenge
            liste = anhaenge(anhang)   # ein Tupel oder eine Liste von Tupeln (Rechnung mit PDF + AGB)
            erster = liste[0] if liste else None
            weitere = json.dumps([{"name": a[0], "typ": a[2], "daten": base64.b64encode(bytes(a[1])).decode()} for a in liste[1:]]) if len(liste) > 1 else None
            cur.execute("""INSERT INTO mail_ausgang (an, betreff, text, anhang_name, anhang_typ, anhang, html, logo, vorlage, reply_to, von_name, art, quelle, kunden_id, lead_id, weitere_anhaenge)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s,%s,%s::jsonb)""",
                        (an, betreff, text, erster[0] if erster else None, erster[2] if erster else None, erster[1] if erster else None,
                         html[0] if html else None, html[1] if html else None, json.dumps(vorlage) if vorlage else None, reply_to, von_name, art, quelle, kunden_id, lead_id, weitere))
            cur.execute("SELECT count(*) AS n FROM mail_ausgang WHERE status='wartet'")
            n = cur.fetchone()["n"]
            ids = push.admins(cur)
        push.senden(ids, "Mail wartet auf deine Freigabe", f"{n} Mail{'s' if n != 1 else ''} warten im Bereich „Mail-Freigabe“.", "/admin#mailfreigabe", "mailfreigabe")
        return True
    except Exception as e:  # noqa: BLE001 - ohne Freigabe geht nichts raus; der Job meldet den Fehler und versucht es später erneut
        log.exception("Mail konnte nicht zur Freigabe vorgemerkt werden")
        raise FreigabeFehler(str(e)[:200]) from e
