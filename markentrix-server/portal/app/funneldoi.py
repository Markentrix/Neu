"""Double-Opt-In für Funnel-Leads (Website-Check): Wer sich anmeldet, bekommt zuerst nur eine Bestätigungsmail. Ergebnis-Mail mit PDF und Nachfass-Mails
gehen erst nach dem Klick auf den Link raus. Nachweis: Zeitpunkt, IP und Browser der bestätigenden Person. Schalter: Admin → Lead-Funnel → Website-Check (Standard an).
Rechtliche Bewertung (UWG § 7, DSGVO) bleibt beim Anwalt; die Technik stellt nur sicher, dass ohne Bestätigung nichts versendet wird."""
import logging
import secrets
from html import escape

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse

from . import config, einstellungen, mailer, sperre
from .db import tx
from .security import client_ip, rate_limit

log = logging.getLogger("mk.funneldoi")
router = APIRouter(prefix="/api")


def pflicht(cur) -> bool:
    """Ist Double-Opt-In eingeschaltet? Ab Werk ja."""
    return bool((einstellungen.lesen(cur, "funnel_check") or {}).get("doi", True))


def freigegeben(cur, lead_id) -> bool:
    """Darf an diesen Lead eine Funnel-Mail gehen (Double-Opt-In nicht verlangt oder bestätigt)?"""
    if not pflicht(cur):
        return True
    cur.execute("SELECT doi_bestaetigt_am FROM leads WHERE id=%s", (lead_id,))
    r = cur.fetchone()
    return bool(r and r["doi_bestaetigt_am"])


def offen(cur, lead_id) -> bool:
    """Wartet dieser Lead noch auf seine Bestätigung?"""
    return not freigegeben(cur, lead_id)


def anfordern(lead_id) -> bool:
    """Schickt die Bestätigungsmail, wenn nötig (nur wenn Funnel-Mails für diese Kampagne überhaupt vorgesehen sind, höchstens eine in 24 Stunden). True = Mail gesendet."""
    with tx("system") as cur:
        if not pflicht(cur):
            return False
        cur.execute("""SELECT l.id, l.email, l.ansprechpartner, l.firma, l.abgemeldet, l.doi_bestaetigt_am, l.doi_token, l.doi_gesendet_am,
                              coalesce(k.check_mail, false) OR coalesce(k.folge_aktiv, false) AS mails
                       FROM leads l LEFT JOIN lead_kampagnen k ON k.id = l.kampagne_id WHERE l.id=%s""", (lead_id,))
        l = cur.fetchone()
        if not l or not l["email"] or l["abgemeldet"] or l["doi_bestaetigt_am"] or not l["mails"]:
            return False
        if l["doi_gesendet_am"]:
            cur.execute("SELECT now() - %s < interval '24 hours' AS frisch", (l["doi_gesendet_am"],))
            if cur.fetchone()["frisch"]:
                return False
        if sperre.treffer(cur, email=l["email"]):
            return False
        token = l["doi_token"] or secrets.token_urlsafe(24)
        cur.execute("UPDATE leads SET doi_token=%s, doi_gesendet_am=now() WHERE id=%s", (token, lead_id))
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz','Bestätigungsmail (Double-Opt-In) verschickt','automatisch')", (lead_id,))
        firma = einstellungen.lesen(cur, "firma") or {}
        from .routes_folgemails import token_fuer
        abmelden = token_fuer(cur, lead_id)
    name = (l["ansprechpartner"] or "").strip()
    link = f"{config.BASE_URL.rstrip('/')}/api/public/bestaetigen?t={token}"
    text = (f"Guten Tag{' ' + name if name else ''},\n\nvielen Dank für Ihre Anfrage bei {firma.get('name') or 'Markentrix'}. Bitte bestätigen Sie mit einem Klick, dass wir Ihnen "
            f"den Bericht zu Ihrer Website per E-Mail senden und uns dazu bei Ihnen melden dürfen:\n\n{link}\n\n"
            "Wenn Sie das nicht angefordert haben, ignorieren Sie diese Mail einfach. Dann senden wir Ihnen nichts weiter.\n\n"
            f"Nicht mehr erreichbar sein möchten? Hier abmelden: {config.BASE_URL.rstrip('/')}/api/public/abmelden?t={abmelden}")
    ok, grund = mailer.senden(l["email"], "Bitte bestätigen: Ihr Website-Check", text + mailer.SIGNATUR, art="lead", lead_id=lead_id)
    if not ok:
        log.warning("Bestätigungsmail an Lead %s nicht zugestellt: %s", lead_id, grund[:200])
        with tx("system") as cur:
            cur.execute("UPDATE leads SET doi_gesendet_am=NULL WHERE id=%s", (lead_id,))
            cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,'automatisch')", (lead_id, f"Bestätigungsmail nicht zugestellt: {grund[:200]}"))
    return ok


def _seite(text: str, knopf: str = "", t: str = "") -> HTMLResponse:
    form = (f'<form method="post"><input type="hidden" name="t" value="{escape(t)}"><button style="font:inherit;padding:10px 18px;border-radius:4px;border:0;background:#045268;color:#fff;cursor:pointer">{escape(knopf)}</button></form>'
            if knopf else "")
    return HTMLResponse('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Markentrix</title><link rel="stylesheet" href="/static/css/ci-schrift.css">'
                        f'<body style="font:17px/1.55 MXText,system-ui,sans-serif;max-width:520px;margin:12vh auto;padding:0 20px;color:#0C2128"><h2>Markentrix</h2><p>{escape(text)}</p>{form}</body>')


@router.get("/public/bestaetigen")
def frage(t: str = ""):
    """Erst der Klick auf den Knopf bestätigt (Mail-Scanner rufen Links vorab ab und dürfen nichts auslösen)."""
    if not 10 <= len(t) <= 100:
        return _seite("Dieser Link ist ungültig.")
    return _seite("Bitte bestätigen Sie, dass wir Ihnen den Bericht zu Ihrer Website per E-Mail senden und uns dazu bei Ihnen melden dürfen.", "Ja, bestätigen", t)


@router.post("/public/bestaetigen")
def bestaetigen(request: Request, t: str = Form("")):
    rate_limit("doi:" + client_ip(request), 20, 600)
    if not 10 <= len(t) <= 100:
        return _seite("Dieser Link ist ungültig.")
    ua = (request.headers.get("user-agent") or "")[:160]
    with tx("system") as cur:
        cur.execute("""UPDATE leads SET doi_bestaetigt_am=coalesce(doi_bestaetigt_am, now()),
                              doi_nachweis=coalesce(doi_nachweis, %s) WHERE doi_token=%s RETURNING id, abgemeldet""", (f"IP {client_ip(request)} · {ua}", t))
        r = cur.fetchone()
        if r:
            cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz','Adresse per Double-Opt-In bestätigt','website')", (r["id"],))
            cur.execute("SELECT id FROM lead_checks WHERE lead_id=%s AND status='fertig' AND mail_gesendet_am IS NULL ORDER BY erstellt_am DESC LIMIT 1", (r["id"],))
            c = cur.fetchone()
    if not r:
        return _seite("Dieser Link ist ungültig.")
    if c and not r["abgemeldet"]:
        from . import funnelcheck
        try:
            funnelcheck.mail_senden(c["id"])
        except Exception:  # noqa: BLE001 - die Bestätigung gilt trotzdem; der Nachhol-Job versucht es erneut
            log.exception("Ergebnis-Mail nach Bestätigung für Lead %s fehlgeschlagen", r["id"])
    return _seite("Vielen Dank, Ihre Adresse ist bestätigt." + (" Der Bericht kommt gleich per E-Mail." if c else ""))
