"""Terminbuchung: Interessenten wählen selbst einen freien Termin für ein Erstgespräch."""
import re
import secrets
from datetime import datetime, timedelta, timezone
from html import escape
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import closerzeiten, config, kapazitaet, einstellungen, leadeingang, mailer, push
from .db import tx
from .routes_zusammenarbeit import admin_empfaenger
from .security import audit, client_ip, rate_limit, require_admin

router = APIRouter(prefix="/api")
TZ = ZoneInfo("Europe/Berlin")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

STANDARD = {"aktiv": False, "dauer": 30, "tage": 14, "von": "09:00", "bis": "17:00", "wochentage": [1, 2, 3, 4, 5],
            "vorlauf_std": 12, "ort": "Telefon oder Videocall, wir melden uns zum Termin bei Ihnen.", "erlaubte_seiten": "markentrix.de, www.markentrix.de", "video_link": ""}


class BuchungEinst(BaseModel):
    aktiv: bool = False
    dauer: int = Field(default=30, ge=15, le=120)
    tage: int = Field(default=14, ge=1, le=60)
    von: str = Field(default="09:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    bis: str = Field(default="17:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    wochentage: list[int] = Field(default=[1, 2, 3, 4, 5], max_length=7)
    vorlauf_std: int = Field(default=12, ge=0, le=240)
    ort: str = Field(default=STANDARD["ort"], max_length=300)
    video_link: str = Field(default="", max_length=300)   # allgemeiner Videolink, wenn weder Termin noch Closer/Setter einen haben
    erlaubte_seiten: str = Field(default=STANDARD["erlaubte_seiten"], max_length=300)   # Domains, auf denen der Buchungs-Baustein eingebettet sein darf


def lesen(cur) -> dict:
    return {**STANDARD, **(einstellungen.lesen(cur, "buchung") or {})}


_herkunft_cache: tuple[float, set] = (0.0, set())


def herkunft_erlaubt(origin: str) -> bool:
    """Darf diese Website (https) den Buchungs-Baustein einbetten? Liste aus den Einstellungen, 60 Sekunden zwischengespeichert."""
    global _herkunft_cache
    import time
    from urllib.parse import urlparse
    if time.time() - _herkunft_cache[0] > 60:
        with tx("system") as cur:
            roh = lesen(cur)["erlaubte_seiten"]
        _herkunft_cache = (time.time(), {x.strip().lower() for x in re.split(r"[,\s]+", roh or "") if x.strip()})
    u = urlparse(origin)
    return u.scheme == "https" and (u.hostname or "").lower() in _herkunft_cache[1]


@router.get("/admin/einstellungen/buchung")
def einst_lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return lesen(cur)


@router.put("/admin/einstellungen/buchung")
def einst_speichern(data: BuchungEinst, user: dict = Depends(require_admin)):
    if data.von >= data.bis:
        raise HTTPException(400, "Das Ende muss nach dem Beginn liegen.")
    if any(w < 1 or w > 7 for w in data.wochentage):
        raise HTTPException(400, "Ungültiger Wochentag.")
    from . import videolink
    data.video_link = videolink.pruefen(data.video_link)
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "buchung", data.model_dump())
        global _herkunft_cache
        _herkunft_cache = (0.0, set())
        audit(cur, user, "einstellungen_buchung", None, {"aktiv": data.aktiv})
    return {"ok": True}


@router.get("/admin/gespraeche")
def gespraeche(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("""SELECT g.id, g.start, g.ende, g.name, g.email, g.telefon, g.nachricht, g.status, g.lead_id, l.firma
                       FROM gespraechstermine g LEFT JOIN leads l ON l.id=g.lead_id
                       WHERE g.start > now() - interval '1 day' ORDER BY g.start LIMIT 100""")
        return cur.fetchall()


def _slots(cur, c: dict) -> list[datetime]:
    jetzt = datetime.now(timezone.utc)
    frueh = jetzt + timedelta(hours=c["vorlauf_std"])
    def _zeit(w: str, standard: str) -> tuple[int, int]:
        """Altwerte wie 99:99 dürfen die öffentliche Terminanzeige nicht beschädigen: dann gilt der Standard."""
        try:
            h, m = map(int, str(w).split(":"))
            if 0 <= h <= 23 and 0 <= m <= 59:
                return h, m
        except ValueError:
            pass
        return tuple(map(int, standard.split(":")))  # type: ignore[return-value]
    h1, m1 = _zeit(c["von"], STANDARD["von"])
    h2, m2 = _zeit(c["bis"], STANDARD["bis"])
    ende_ges = jetzt + timedelta(days=c["tage"] + 1)
    gespraeche, sperren = kapazitaet.belegung(cur, jetzt, ende_ges)     # gebuchte Gespräche (je Closer) und Blockaden aus dem Admin-Kalender
    closers = kapazitaet.closer_laden(cur)
    heute = datetime.now(TZ).date()
    liste = []
    for i in range(c["tage"] + 1):
        tag = heute + timedelta(days=i)
        if tag.isoweekday() not in c["wochentage"]:
            continue
        t = datetime(tag.year, tag.month, tag.day, h1, m1, tzinfo=TZ)
        schluss = datetime(tag.year, tag.month, tag.day, h2, m2, tzinfo=TZ)
        while t + timedelta(minutes=c["dauer"]) <= schluss:
            u = t.astimezone(timezone.utc)
            if u >= frueh and kapazitaet.frei(closers, gespraeche, sperren, u, u + timedelta(minutes=c["dauer"])):
                liste.append(u)
            t += timedelta(minutes=c["dauer"])
    return liste


@router.get("/public/buchung/slots")
def slots(request: Request):
    rate_limit("slots:" + client_ip(request), 60, 300)
    with tx("system") as cur:
        c = lesen(cur)
        if not c["aktiv"]:
            return {"aktiv": False, "tage": []}
        tage: dict = {}
        for s in _slots(cur, c):
            lokal = s.astimezone(TZ)
            tage.setdefault(lokal.strftime("%Y-%m-%d"), []).append({"start": s.isoformat(), "uhr": lokal.strftime("%H:%M")})
    return {"aktiv": True, "dauer": c["dauer"], "ort": c["ort"], "tage": [{"datum": d, "slots": s} for d, s in tage.items()]}


class BuchenIn(BaseModel):
    start: str = Field(max_length=40)
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=200)
    telefon: str | None = Field(default=None, max_length=60)
    nachricht: str | None = Field(default=None, max_length=1500)
    einwilligung: bool = False


def ics(g_id: str, start: datetime, ende: datetime, titel: str, ort: str, abgesagt: bool = False, sequenz: int = 0) -> bytes:
    f = lambda d: d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    z = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Markentrix//Portal//DE", "METHOD:" + ("CANCEL" if abgesagt else "PUBLISH"), "BEGIN:VEVENT",
         f"UID:{g_id}@markentrix.de", f"SEQUENCE:{sequenz}", f"DTSTAMP:{f(datetime.now(timezone.utc))}", f"DTSTART:{f(start)}", f"DTEND:{f(ende)}",
         f"SUMMARY:{titel}", f"LOCATION:{ort.replace(chr(10), ' ').replace(',', ' ')}", "STATUS:" + ("CANCELLED" if abgesagt else "CONFIRMED"), "END:VEVENT", "END:VCALENDAR"]
    return ("\r\n".join(z) + "\r\n").encode()


def _mails(g: dict, ort: str, an_team: list, closer: dict | None = None, firma: str = "", lid=None):
    """Bestätigung an den Interessenten (nennt den Closer, wenn schon bekannt), Hinweis ans Team, eigene Mail an den Closer mit Kalendereinladung."""
    lokal = g["start"].astimezone(TZ).strftime("%d.%m.%Y um %H:%M Uhr")
    absagen = f"{config.BASE_URL}/api/public/buchung/absagen?t={g['token']}"
    anhang = ("termin.ics", ics(str(g["id"]), g["start"], g["ende"], "Erstgespräch mit Markentrix", ort), "text/calendar")
    fuehrt = f"\nIhr Gespräch führt {closer['name']} von Markentrix." if closer else ""
    mailer.senden(g["email"], "Ihr Gespräch mit Markentrix am " + lokal,
                  f"Guten Tag {g['name']},\n\nIhr Termin ist gebucht: {lokal}.\n{ort}{fuehrt}\n\nDie Kalendereinladung hängt an. Falls Sie nicht können, sagen Sie bitte hier ab: {absagen}" + mailer.SIGNATUR, anhang)
    for a in an_team:
        mailer.senden(a, f"Neues Gespräch gebucht: {g['name']} am {lokal}",
                      f"{g['name']} ({g['email']}, {g.get('telefon') or 'keine Nummer'}) hat ein Erstgespräch gebucht: {lokal}.\n\n{g.get('nachricht') or ''}\n\nDer Lead wurde im Portal auf 'Termin' gesetzt: {config.BASE_URL}/admin", anhang)
    if closer and closer.get("email"):
        mail_closer(g, ort, closer, firma, lid)


def mail_closer(g: dict, ort: str, closer: dict, firma: str, lid, setter: str = "", verschoben: bool = False):
    """Eine Mail an den Closer: wann, mit wem, wo, Link zum Lead, Kalendereinladung. Ersetzt die allgemeine Team-Mail für ihn."""
    lokal = g["start"].astimezone(TZ).strftime("%d.%m.%Y um %H:%M Uhr")
    anhang = ("termin.ics", ics(str(g["id"]), g["start"], g["ende"], f"Gespräch mit {firma or g['name']} (Markentrix)", ort, sequenz=1 if verschoben else 0), "text/calendar")
    von = f" Der Lead kommt von {setter}." if setter else ""
    mailer.senden(closer["email"], ("Gespräch verschoben: " if verschoben else "Gespräch für dich: ") + f"{firma or g['name']} am {lokal}",
                  ("Der Kunde hat den Termin selbst verschoben. " if verschoben else "") + f"Hallo {closer['name']},\n\ndu führst das Gespräch mit {firma or g['name']} ({g['name']}, {g.get('telefon') or 'keine Nummer'}):\n{lokal}\n{ort}\n\n{von.strip()}\nÜbergabe, Fragen und Gesprächsablauf findest du im Lead:\n{config.BASE_URL}/vertrieb#lead/{lid}\n\nDie Kalendereinladung hängt an."
                  "\n\nViele Grüße\nDein Markentrix-Team", anhang)


def mail_nach_uebergabe(g: dict, ort: str, closer: dict, firma: str, lid, setter: str, kunde_informieren: bool):
    """Nach der Übergabe: Closer bekommt Mail mit Einladung; der Kunde nur, wenn der Setter das ausdrücklich angehakt hat."""
    mail_closer(g, ort, closer, firma, lid, setter)
    if kunde_informieren:
        lokal = g["start"].astimezone(TZ).strftime("%d.%m.%Y um %H:%M Uhr")
        absagen = f"{config.BASE_URL}/api/public/buchung/absagen?t={g['token']}"
        anhang = ("termin.ics", ics(str(g["id"]), g["start"], g["ende"], "Erstgespräch mit Markentrix", ort, sequenz=1), "text/calendar")
        mailer.senden(g["email"], "Ihr Gespräch mit Markentrix am " + lokal,
                      f"Guten Tag {g['name']},\n\nIhr Gespräch am {lokal} führt {closer['name']} von Markentrix.\n{ort}\n\nDie Kalendereinladung hängt an. Falls Sie nicht können, sagen Sie bitte hier ab: {absagen}" + mailer.SIGNATUR, anhang)


def _lead_partner(cur, lid):
    cur.execute("SELECT vertriebspartner_id, closer_id FROM leads WHERE id=%s AND vertriebspartner_id IS NOT NULL", (lid,))
    return cur.fetchone()


@router.post("/public/buchung")
def buchen(data: BuchenIn, bg: BackgroundTasks, request: Request):
    rate_limit("buchen:" + client_ip(request), 10, 3600)
    email = data.email.strip().lower()
    if not EMAIL.match(email):
        raise HTTPException(400, "Die E-Mail-Adresse ist ungültig.")
    if not data.einwilligung:
        raise HTTPException(400, "Bitte stimmen Sie der Verarbeitung Ihrer Angaben zu.")
    try:
        start = datetime.fromisoformat(data.start).astimezone(timezone.utc)
    except ValueError:
        raise HTTPException(400, "Ungültiger Termin.")
    with tx("system") as cur:
        termin_sperre(cur)
        c = lesen(cur)
        if not c["aktiv"] or start not in _slots(cur, c):
            raise HTTPException(409, "Dieser Termin ist leider nicht mehr frei. Bitte wählen Sie einen anderen.")
        ende = start + timedelta(minutes=c["dauer"])
        token = secrets.token_urlsafe(24)
        cur.execute("SELECT id, status FROM leads WHERE lower(email)=%s ORDER BY erstellt_am LIMIT 1", (email,))
        l = cur.fetchone()
        if l:
            lid = l["id"]
            cur.execute("""UPDATE leads SET status = CASE WHEN status IN ('neu','kontaktiert','antwort') THEN 'termin' ELSE status END,
                           temperatur='heiss', wiedervorlage_am=%s, telefon=coalesce(telefon,%s),
                           loeschen_nach=greatest(loeschen_nach, current_date + interval '12 months') WHERE id=%s""",
                        (start.astimezone(TZ).date(), (data.telefon or "").strip() or None, lid))
        else:
            cur.execute("""INSERT INTO leads (firma, ansprechpartner, email, telefon, quelle, status, temperatur, wiedervorlage_am, loeschen_nach, notiz)
                           VALUES (%s,%s,%s,%s,'website','termin','heiss',%s, current_date + interval '12 months', 'Über die Terminbuchung auf markentrix.de') RETURNING id""",
                        (data.name.strip(), data.name.strip(), email, (data.telefon or "").strip() or None, start.astimezone(TZ).date()))
            lid = cur.fetchone()["id"]
            cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'consent','Einwilligung bei der Terminbuchung erteilt','website')", (lid,))
        cur.execute("SELECT closer_id FROM leads WHERE id=%s", (lid,))
        lc = cur.fetchone()
        if lc and lc["closer_id"] and not kapazitaet.frei_db(cur, start, ende, closer_id=lc["closer_id"]):
            raise HTTPException(409, "Dieser Termin ist leider nicht mehr frei. Bitte wählen Sie einen anderen.")     # B02: der zugeteilte Closer hat dann schon ein Gespräch
        try:
            cur.execute("""INSERT INTO gespraechstermine (start, ende, name, email, telefon, nachricht, lead_id, token)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id, start, ende, name, email, telefon, nachricht, token""",
                        (start, ende, data.name.strip(), email, (data.telefon or "").strip() or None, (data.nachricht or "").strip() or None, lid, token))
        except Exception:
            raise HTTPException(409, "Dieser Termin ist leider nicht mehr frei. Bitte wählen Sie einen anderen.")
        g = cur.fetchone()
        from . import closerablauf
        closerablauf.termin_zuordnen(cur, lid)
        closer = closerablauf.closer_von_lead(cur, lid)
        closer_ids = push.partner(cur, closer["id"]) if closer else []
        if closer:
            cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'mail_gesendet',%s,'automatisch')", (lid, f"Mail an den Kunden: {closer['name']} führt das Gespräch (steht in der Bestätigung)"))
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'termin',%s,'website')",
                    (lid, "Gespräch gebucht für " + start.astimezone(TZ).strftime("%d.%m.%Y %H:%M") + " Uhr"))
        an = [x for x in [admin_empfaenger(cur)] if x]
        from . import videolink
        ort = videolink.ort(cur, c["ort"], lid)
        ids = push.admins(cur) + leadeingang.bearbeiten(cur, lid, not l, "Terminbuchung")
    push.senden(ids, "Neues Gespräch gebucht", "Ein Interessent hat ein Erstgespräch gebucht.", "/admin#leads", "buchung")
    if closer:
        push.senden(closer_ids, "Neues Gespräch für dich", f"{data.name.strip()}: {start.astimezone(TZ).strftime('%d.%m.%Y um %H:%M Uhr')}. Übergabe und Fragen stehen im Lead.", f"/vertrieb#lead/{lid}", f"termin-{lid}")
    bg.add_task(_mails, g, ort, an, closer, data.name.strip(), lid)
    return {"ok": True, "wann": start.astimezone(TZ).strftime("%d.%m.%Y um %H:%M Uhr")}


def _seite(text: str) -> HTMLResponse:
    return HTMLResponse('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Markentrix</title><link rel="stylesheet" href="/static/css/ci-schrift.css">'
                        f'<body style="font:17px/1.55 MXText,system-ui,sans-serif;max-width:520px;margin:12vh auto;padding:0 20px;color:#0C2128"><h2>Markentrix</h2><p>{escape(text)}</p></body>')


@router.get("/public/buchung/absagen")
def absagen_frage(t: str):
    """Erst nach Klick auf den Knopf wird abgesagt (Mail-Scanner rufen Links vorab ab)."""
    if len(t) < 10 or len(t) > 100:
        return _seite("Dieser Link ist ungültig.")
    return HTMLResponse('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Markentrix</title><link rel="stylesheet" href="/static/css/ci-schrift.css">'
                        '<body style="font:17px/1.55 MXText,system-ui,sans-serif;max-width:520px;margin:12vh auto;padding:0 20px;color:#0C2128"><h2>Markentrix</h2><p>Möchten Sie Ihr Gespräch verschieben oder absagen?</p>'
                        f'<p><a href="/api/public/buchung/verschieben?t={escape(t)}" style="display:inline-block;padding:10px 18px;border-radius:4px;background:#045268;color:#fff;text-decoration:none">Anderen Termin wählen</a></p>'
                        f'<form method="post"><input type="hidden" name="t" value="{escape(t)}"><button style="font:inherit;padding:10px 18px;border-radius:4px;border:1px solid #045268;background:#fff;color:#045268;cursor:pointer">Ja, Termin absagen</button></form></body>')


@router.post("/public/buchung/absagen")
def absagen(request: Request, bg: BackgroundTasks, t: str = Form("")):
    rate_limit("absagen:" + client_ip(request), 20, 600)
    if len(t) < 10 or len(t) > 100:
        return _seite("Dieser Link ist ungültig.")
    with tx("system") as cur:
        cur.execute("UPDATE gespraechstermine SET status='abgesagt' WHERE token=%s AND status='gebucht' AND start > now() RETURNING id, start, ende, name, email, lead_id, closer_id, video_link", (t,))
        g = cur.fetchone()
        if not g:
            return _seite("Dieser Termin ist nicht mehr aktiv.")
        from . import videolink
        ort = videolink.ort(cur, lesen(cur)["ort"], g["lead_id"], g["video_link"])
        closer_mail = None
        if g["closer_id"]:
            cur.execute("SELECT name, email FROM vertriebspartner WHERE id=%s", (g["closer_id"],))
            closer_mail = cur.fetchone()
        ids = []
        if g["lead_id"]:
            cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'termin','Gespräch vom Interessenten abgesagt','website')", (g["lead_id"],))
            # Lead zurück in die Bearbeitung: nicht mehr „Termin“, Wiedervorlage heute, Zuständiger erfährt es
            cur.execute("UPDATE leads SET status=CASE WHEN status='termin' THEN 'antwort' ELSE status END, wiedervorlage_am=current_date WHERE id=%s AND kunden_id IS NULL AND status NOT IN ('verloren','tot','gesperrt')", (g["lead_id"],))
            lp = _lead_partner(cur, g["lead_id"])
            ids = (push.partner(cur, lp["vertriebspartner_id"]) if lp else []) + (push.partner(cur, lp["closer_id"]) if lp and lp["closer_id"] else []) or push.admins(cur)
        an = [x for x in [admin_empfaenger(cur)] if x]
    if ids:
        push.senden(ids, "Gespräch abgesagt", f"{g['name']} hat abgesagt. Bitte neu vereinbaren.", "/vertrieb#heute", "buchung")
    wann = g["start"].astimezone(TZ).strftime("%d.%m.%Y %H:%M")
    # F24: Kalendereinträge von Interessent und Closer mit derselben UID als abgesagt aktualisieren
    storno = ("termin.ics", ics(str(g["id"]), g["start"], g["ende"], "Erstgespräch mit Markentrix", ort, abgesagt=True, sequenz=2), "text/calendar")
    if g["email"]:
        bg.add_task(mailer.senden, g["email"], "Ihr Gespräch mit Markentrix wurde abgesagt",
                    f"Guten Tag {g['name']},\n\nSie haben Ihr Gespräch am {wann} Uhr abgesagt. Der Kalendereintrag wird mit dieser Mail aktualisiert. "
                    f"Sie können jederzeit einen neuen Termin buchen: {config.BASE_URL}/buchen" + mailer.SIGNATUR, storno)
    if closer_mail and closer_mail.get("email"):
        bg.add_task(mailer.senden, closer_mail["email"], f"Gespräch abgesagt: {g['name']} am {wann}",
                    f"Hallo {closer_mail['name']},\n\n{g['name']} hat das Gespräch am {wann} Uhr abgesagt. Der Kalendereintrag wird mit dieser Mail aktualisiert.\n\nViele Grüße\nDein Markentrix-Team", storno)
    for a in an:
        bg.add_task(mailer.senden, a, f"Gespräch abgesagt: {g['name']}", f"{g['name']} hat das Gespräch am {wann} Uhr abgesagt.")
    return _seite("Ihr Termin wurde abgesagt. Sie können jederzeit einen neuen buchen.")


# ---- Kunde verschiebt den Termin selbst (Link aus Bestätigung und Erinnerung)
def termin_sperre(cur):
    """Serialisiert alle Termin-Schreibvorgänge bis zum Transaktionsende: Der Unique-Index schützt nur gleiche Startzeiten, nicht verschieden beginnende, überlappende Termine (Audit F15)."""
    cur.execute("SELECT pg_advisory_xact_lock(7270001)")


def _closer_ok(cur, closer_id, start: datetime, ende: datetime) -> bool:
    if not closer_id:
        return True
    cur.execute("SELECT abwesend_von, abwesend_bis, sperrzeiten FROM vertriebspartner WHERE id=%s", (closer_id,))
    c = cur.fetchone()
    if not c:
        return True
    tag = start.astimezone(TZ).date()
    if c["abwesend_von"] and c["abwesend_bis"] and c["abwesend_von"] <= tag <= c["abwesend_bis"]:
        return False
    return not closerzeiten.gesperrt(c["sperrzeiten"], start, ende)


_WOCHENTAG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


@router.get("/public/buchung/verschieben")
def verschieben_frage(request: Request, t: str):
    rate_limit("verschieben:" + client_ip(request), 30, 600)
    if len(t) < 10 or len(t) > 100:
        return _seite("Dieser Link ist ungültig.")
    with tx("system") as cur:
        cur.execute("SELECT id, start, closer_id FROM gespraechstermine WHERE token=%s AND status='gebucht' AND start > now()", (t,))
        g = cur.fetchone()
        c = lesen(cur)
        if not g:
            return _seite("Dieser Termin ist nicht mehr aktiv. Sie können jederzeit einen neuen buchen.")
        if g["start"] - datetime.now(timezone.utc) < timedelta(hours=2):
            return _seite("Der Termin beginnt in Kürze. Bitte rufen Sie uns kurz an, wenn Sie nicht können.")
        dauer = timedelta(minutes=c["dauer"])
        tage: dict = {}
        for s in _slots(cur, c) if c["aktiv"] else []:
            if _closer_ok(cur, g["closer_id"], s, s + dauer):
                lokal = s.astimezone(TZ)
                tage.setdefault(f"{_WOCHENTAG[lokal.weekday()]}, {lokal.strftime('%d.%m.%Y')}", []).append(s)
    if not tage:
        return _seite("Im Moment sind keine anderen Termine frei. Bitte versuchen Sie es später noch einmal oder rufen Sie uns an.")
    teile = []
    for tag, liste in list(tage.items())[:10]:
        knoepfe = "".join(f'<button name="start" value="{escape(s.isoformat())}" style="font:inherit;margin:3px;padding:8px 14px;border-radius:4px;border:1px solid #045268;background:#fff;color:#045268;cursor:pointer">{s.astimezone(TZ).strftime("%H:%M")}</button>' for s in liste[:12])
        teile.append(f'<h3 style="margin:16px 0 4px">{escape(tag)}</h3><div>{knoepfe}</div>')
    return HTMLResponse('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Markentrix</title><link rel="stylesheet" href="/static/css/ci-schrift.css">'
                        '<body style="font:17px/1.55 MXText,system-ui,sans-serif;max-width:560px;margin:8vh auto;padding:0 20px;color:#0C2128"><h2>Markentrix</h2><p>Wann passt es Ihnen besser? Mit Klick auf eine Uhrzeit verschieben Sie Ihr Gespräch.</p>'
                        f'<form method="post"><input type="hidden" name="t" value="{escape(t)}">{"".join(teile)}</form></body>')


@router.post("/public/buchung/verschieben")
def verschieben(request: Request, bg: BackgroundTasks, t: str = Form(""), start: str = Form("")):
    rate_limit("verschieben:" + client_ip(request), 10, 3600)
    if len(t) < 10 or len(t) > 100:
        return _seite("Dieser Link ist ungültig.")
    try:
        neu = datetime.fromisoformat(start).astimezone(timezone.utc)
    except ValueError:
        return _seite("Ungültiger Termin.")
    with tx("system") as cur:
        cur.execute("SELECT * FROM gespraechstermine WHERE token=%s AND status='gebucht' AND start > now()", (t,))
        g = cur.fetchone()
        if not g:
            return _seite("Dieser Termin ist nicht mehr aktiv. Sie können jederzeit einen neuen buchen.")
        if g["start"] - datetime.now(timezone.utc) < timedelta(hours=2):
            return _seite("Der Termin beginnt in Kürze. Bitte rufen Sie uns kurz an, wenn Sie nicht können.")
        termin_sperre(cur)
        c = lesen(cur)
        ende = neu + timedelta(minutes=c["dauer"])
        if not c["aktiv"] or neu not in _slots(cur, c) or not _closer_ok(cur, g["closer_id"], neu, ende) \
                or (g["closer_id"] and not kapazitaet.frei_db(cur, neu, ende, closer_id=g["closer_id"], ausser_id=g["id"])):
            return _seite("Dieser Termin ist leider nicht mehr frei. Bitte wählen Sie einen anderen.")
        alt = g["start"]
        try:
            cur.execute("UPDATE gespraechstermine SET start=%s, ende=%s, verschoben_am=now(), erinnert_24=false, erinnert_2=false, erinnert_10=false WHERE id=%s RETURNING id, start, ende, name, email, telefon, nachricht, token, closer_id",
                        (neu, ende, g["id"]))
        except Exception:
            return _seite("Dieser Termin ist leider nicht mehr frei. Bitte wählen Sie einen anderen.")
        g2 = cur.fetchone()
        lokal_neu = neu.astimezone(TZ).strftime("%d.%m.%Y um %H:%M Uhr")
        closer, ids, firma, an = None, [], g["name"], [x for x in [admin_empfaenger(cur)] if x]
        ort = c["ort"]
        if g["lead_id"]:
            from . import closerablauf, videolink
            cur.execute("SELECT firma FROM leads WHERE id=%s", (g["lead_id"],))
            firma = (cur.fetchone() or {}).get("firma") or g["name"]
            cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'termin',%s,'website')",
                        (g["lead_id"], f"Gespräch vom Interessenten verschoben: {alt.astimezone(TZ).strftime('%d.%m.%Y %H:%M')} auf {neu.astimezone(TZ).strftime('%d.%m.%Y %H:%M')} Uhr"))
            cur.execute("UPDATE leads SET wiedervorlage_am=%s WHERE id=%s AND status IN ('termin','antwort','kontaktiert')", (neu.astimezone(TZ).date(), g["lead_id"]))
            lp = _lead_partner(cur, g["lead_id"])
            closer = closerablauf.closer_von_lead(cur, g["lead_id"])
            ids = (push.partner(cur, lp["vertriebspartner_id"]) if lp else []) + (push.partner(cur, lp["closer_id"]) if lp and lp["closer_id"] else []) or push.admins(cur)
            ort = videolink.ort(cur, c["ort"], g["lead_id"])
    if ids:
        push.senden(ids, "Gespräch verschoben", f"{g['name']} hat auf {lokal_neu} verschoben.", f"/vertrieb#lead/{g['lead_id']}" if g["lead_id"] else "/vertrieb#heute", f"verschoben-{g['id']}")
    anhang = ("termin.ics", ics(str(g2["id"]), g2["start"], g2["ende"], "Erstgespräch mit Markentrix", ort, sequenz=1), "text/calendar")
    bg.add_task(mailer.senden, g["email"], "Ihr Gespräch mit Markentrix wurde verschoben auf " + lokal_neu,
                f"Guten Tag {g['name']},\n\nIhr Gespräch findet jetzt statt am: {lokal_neu}.\n{ort}\n\nDie aktualisierte Kalendereinladung hängt an. Falls es doch nicht passt, können Sie hier erneut ändern oder absagen: {config.BASE_URL}/api/public/buchung/absagen?t={g['token']}" + mailer.SIGNATUR, anhang)
    if closer and closer.get("email"):
        bg.add_task(mail_closer, g2, ort, closer, firma, g["lead_id"], "", True)
    for a in an:
        bg.add_task(mailer.senden, a, f"Gespräch verschoben: {g['name']}", f"{g['name']} hat das Gespräch vom {alt.astimezone(TZ).strftime('%d.%m.%Y %H:%M')} Uhr auf {lokal_neu} verschoben.")
    return _seite(f"Ihr Gespräch wurde auf {lokal_neu} verschoben. Eine neue Bestätigung kommt per Mail.")
