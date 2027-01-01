"""Mail-Freigabe: Mails, die ein Hintergrundjob von allein an Kunden oder Leads schicken würde, warten auf deine Freigabe.
Ab Werk ist die volle Automatik aus. Mails an das eigene Team und Mails, die jemand selbst auslöst (Login-Link, Bestätigungen, Klick auf „Senden“), sind nicht betroffen."""
import contextlib
import contextvars
import logging
from datetime import datetime, timezone

from . import einstellungen, push
from .db import tx

log = logging.getLogger("mk.mailfreigabe")

class FreigabeFehler(Exception):
    """Die Mail konnte nicht zur Freigabe vorgemerkt werden. Sie darf dann auch nicht von allein rausgehen."""


QUELLE = contextvars.ContextVar("mk_mail_quelle", default=None)   # Name des laufenden Hintergrundjobs, sonst None
FOLGE = contextvars.ContextVar("mk_mail_folge", default=None)    # fachliche Folge, die erst nach tatsächlichem Versand eintritt (siehe folge_anwenden)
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


@contextlib.contextmanager
def mit_folge(folge: dict):
    """Während der Block läuft, merkt sich eine zur Freigabe vorgemerkte Mail diese fachliche Folge (erst nach Versand wirksam)."""
    t = FOLGE.set(folge)
    try:
        yield
    finally:
        FOLGE.reset(t)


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
            folge = FOLGE.get()
            cur.execute("""INSERT INTO mail_ausgang (an, betreff, text, anhang_name, anhang_typ, anhang, html, logo, vorlage, reply_to, von_name, art, quelle, kunden_id, lead_id, weitere_anhaenge, folge, beleg_id, mahnstufe)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s)""",
                        (an, betreff, text, erster[0] if erster else None, erster[2] if erster else None, erster[1] if erster else None,
                         html[0] if html else None, html[1] if html else None, json.dumps(vorlage) if vorlage else None, reply_to, von_name, art, quelle, kunden_id, lead_id, weitere,
                         json.dumps(folge) if folge else None, folge.get("beleg_id") if folge else None, folge.get("stufe") if folge and folge.get("typ") == "mahnung" else None))
            cur.execute("SELECT count(*) AS n FROM mail_ausgang WHERE status='wartet'")
            n = cur.fetchone()["n"]
            ids = push.admins(cur)
        push.senden(ids, "Mail wartet auf deine Freigabe", f"{n} Mail{'s' if n != 1 else ''} warten im Bereich „Mail-Freigabe“.", "/admin#mailfreigabe", "mailfreigabe")
        return True
    except Exception as e:  # noqa: BLE001 - ohne Freigabe geht nichts raus; der Job meldet den Fehler und versucht es später erneut
        log.exception("Mail konnte nicht zur Freigabe vorgemerkt werden")
        raise FreigabeFehler(str(e)[:200]) from e


# ---------------------------------------------------------------- Folgen nach tatsächlichem Versand (N03/N04)
def historie(cur, mid: int, von: str | None, aktion: str, notiz: str = "") -> None:
    """Hängt einen Eintrag an die Historie der wartenden Mail an (nachvollziehbar, nie überschrieben)."""
    import json
    cur.execute("UPDATE mail_ausgang SET historie = historie || %s::jsonb WHERE id=%s",
                (json.dumps([{"zeit": datetime.now(timezone.utc).isoformat(timespec="seconds"), "von": von or "System", "aktion": aktion, "notiz": notiz[:300]}]), mid))


def pruefen(cur, m: dict) -> str | None:
    """Prüft unmittelbar vor dem Versand (mit gesperrter Rechnungszeile), ob die Mail fachlich noch gültig ist.
    Gibt None zurück, wenn sie gesendet werden darf, sonst den Grund, warum sie überholt ist."""
    f = m.get("folge") or {}
    typ = f.get("typ")
    if typ not in ("beleg_versendet", "mahnung", "angebot_erinnerung") or not f.get("beleg_id"):
        return None
    cur.execute("SELECT art, status, storno_von, brutto_cent, mahnstufe FROM belege WHERE id=%s FOR UPDATE", (f["beleg_id"],))
    b = cur.fetchone()
    if not b:
        return "Der Beleg existiert nicht mehr."
    if typ == "angebot_erinnerung":
        return None if b["status"] in ("gestellt", "versendet") else "Das Angebot ist inzwischen beantwortet, zurückgezogen oder abgelaufen."
    if b["storno_von"] or b["status"] == "storniert":
        return "Die Rechnung wurde storniert."
    if typ == "beleg_versendet":
        return None
    if b["status"] not in ("gestellt", "versendet"):
        return "Die Rechnung ist inzwischen bezahlt oder nicht mehr offen."
    from . import zahlungen
    offen = int(b["brutto_cent"]) - zahlungen.summe(cur, f["beleg_id"])
    if offen <= 0:
        return "Die Rechnung ist inzwischen vollständig bezahlt."
    if f.get("offen_cent") is not None and int(f["offen_cent"]) != offen:
        return f"Der offene Betrag hat sich seit dem Vormerken geändert (Teilzahlung): jetzt {offen / 100:.2f} €. Die Mahnung wird mit dem neuen Betrag neu vorbereitet.".replace(".", ",", 1)
    if int(b["mahnstufe"] or 0) >= int(f.get("stufe") or 0):
        return "Diese oder eine höhere Mahnstufe wurde inzwischen schon versendet."
    return None


def hinfaellig(cur, m: dict, grund: str, user: dict | None) -> None:
    """Markiert die wartende Mail als überholt. Bei Mahnungen wird der Mahnlauf wieder freigegeben, damit er bei Bedarf neu vormerkt."""
    cur.execute("UPDATE mail_ausgang SET status='hinfaellig', fehler=%s, entschieden_am=now(), entschieden_von=%s WHERE id=%s",
                (grund[:300], (user or {}).get("email") or "System", m["id"]))
    historie(cur, m["id"], (user or {}).get("email"), "hinfällig", grund)
    f = m.get("folge") or {}
    if f.get("typ") == "mahnung" and f.get("beleg_id"):
        cur.execute("UPDATE belege SET mahn_am=NULL WHERE id=%s AND coalesce(mahnstufe,0) < %s", (f["beleg_id"], int(f.get("stufe") or 1)))


def verwerfen_folge(cur, m: dict) -> None:
    """Verworfen heißt: nicht versendet, nicht als Kundenkontakt gezählt. Mahnlauf darf neu vormerken."""
    f = m.get("folge") or {}
    if f.get("typ") == "mahnung" and f.get("beleg_id"):
        cur.execute("UPDATE belege SET mahn_am=NULL WHERE id=%s AND coalesce(mahnstufe,0) < %s", (f["beleg_id"], int(f.get("stufe") or 1)))


def folge_anwenden(cur, m: dict, user: dict | None) -> None:
    """Setzt die fachlichen Folgen genau einmal – erst nach tatsächlichem Versand."""
    f = m.get("folge") or {}
    typ, bid = f.get("typ"), f.get("beleg_id")
    if typ == "bericht" and f.get("id"):
        cur.execute("UPDATE berichte SET versendet_am=now() WHERE id=%s", (f["id"],))
        return
    if typ == "avv_erinnerung" and f.get("id"):
        cur.execute("UPDATE avv SET erinnert_am=now(), erinnerungen=erinnerungen+1 WHERE id=%s", (f["id"],))
        return
    if typ == "vertrag_erinnerung" and f.get("id"):
        cur.execute("UPDATE vertragsdokumente SET erinnert_am=now(), erinnerungen=erinnerungen+1 WHERE id=%s", (f["id"],))
        return
    if typ == "lead_aktivitaet" and f.get("lead_id"):
        cur.execute("UPDATE leads SET letzter_kontakt_am=now() WHERE id=%s", (f["lead_id"],))
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'mail_gesendet',%s,%s)", (f["lead_id"], (f.get("text") or "Mail") + " (nach Freigabe gesendet)", (user or {}).get("email") or "System"))
        return
    if not bid:
        return
    if typ == "beleg_versendet":
        cur.execute("UPDATE belege SET versendet_am=now(), status='versendet', geaendert_am=now() WHERE id=%s AND status='gestellt'", (bid,))
    elif typ == "mahnung":
        cur.execute("UPDATE belege SET mahnstufe=greatest(mahnstufe, %s), mahn_am=current_date, auto_gemahnt_am=current_date, geaendert_am=now() WHERE id=%s", (int(f["stufe"]), bid))
    elif typ == "angebot_erinnerung":
        cur.execute("UPDATE belege SET erinnerungen = erinnerungen + 1, erinnert_am = now(), geaendert_am = now() WHERE id=%s", (bid,))
        if f.get("lead_id"):
            cur.execute("UPDATE leads SET wiedervorlage_am = current_date + 3, letzter_kontakt_am = now() WHERE id=%s", (f["lead_id"],))
            cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'mail_gesendet',%s,%s)",
                        (f["lead_id"], f"Angebot {f.get('nummer', '')}: Erinnerung {f.get('stufe', '')} nach Freigabe per E-Mail gesendet", (user or {}).get("email") or "System"))
