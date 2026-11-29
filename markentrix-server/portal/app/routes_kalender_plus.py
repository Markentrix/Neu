"""Kalender plus: Termine mit Ort, Wiederholung, Kunden-/Lead-Bezug, Einladung per Mail (.ics) und Erinnerung; zusätzliche Quellen (Aufgaben, Rechnungen, Unterschriften); iCal-Abo für den Admin."""
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from . import config, einstellungen, kalender_regeln as regeln, mailer, push
from .db import tx
from .routes_kalender import _eintrag_werte, _tag, EintragIn
from .security import audit, client_ip, rate_limit, require_admin

router = APIRouter(prefix="/api/admin/kalender")
oeffentlich = APIRouter(prefix="/api/public")
TZ = regeln.TZ
WIEDERHOLUNGEN = "^(taeglich|woechentlich|monatlich|jaehrlich)$"


class TerminIn(BaseModel):
    titel: str = Field(min_length=1, max_length=200)
    start: str = Field(max_length=40)
    ende: str = Field(max_length=40)
    ganztag: bool = False
    ort: str | None = Field(default=None, max_length=200)
    notiz: str | None = Field(default=None, max_length=1000)
    wiederholung: str | None = Field(default=None, pattern=WIEDERHOLUNGEN)
    wiederholung_bis: str | None = Field(default=None, max_length=10)
    kunden_id: str | None = None
    lead_id: str | None = None
    teilnehmer_email: str | None = Field(default=None, max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    einladung: bool = False
    erinnerung_min: int | None = Field(default=None, ge=5, le=10080)


def _werte(d: TerminIn):
    s, e = _eintrag_werte(EintragIn(art="termin", titel=d.titel, start=d.start, ende=d.ende, ganztag=d.ganztag, notiz=d.notiz))
    bis = _tag(d.wiederholung_bis) if d.wiederholung_bis else None
    if bis and not d.wiederholung:
        bis = None
    if bis and bis < s.astimezone(TZ).date():
        raise HTTPException(400, "Das Ende der Wiederholung liegt vor dem ersten Termin.")
    if d.wiederholung and (e - s) > timedelta(days=1) and d.wiederholung == "taeglich":
        raise HTTPException(400, "Tägliche Wiederholung geht nur bei Terminen bis 24 Stunden.")
    if d.kunden_id and d.lead_id:
        raise HTTPException(400, "Entweder Kunde oder Lead verknüpfen.")
    return s, e, bis


def _ereignis(r: dict) -> dict:
    return {"uid": f"ke-{r['id']}", "titel": r["titel"], "start": r["start"], "ende": r["ende"], "ganztag": r["ganztag"], "ort": r.get("ort"),
            "notiz": r.get("notiz"), "sequenz": r.get("sequenz") or 0, "url": f"{config.BASE_URL.rstrip('/')}/admin#kalender"}


def _notiz_mit_serie(r: dict) -> str | None:
    serie = {"taeglich": "täglich", "woechentlich": "wöchentlich", "monatlich": "monatlich", "jaehrlich": "jährlich"}.get(r.get("wiederholung") or "")
    teile = [r.get("notiz") or "", f"Wiederholt sich {serie}" + (f" bis {r['wiederholung_bis']:%d.%m.%Y}" if r.get("wiederholung_bis") else "") + "." if serie else ""]
    return "\n".join(t for t in teile if t) or None


def _einladen(cur, r: dict, methode: str = "REQUEST") -> tuple[bool, str]:
    abgesagt = methode == "CANCEL"
    ev = _ereignis(r)
    ev["notiz"] = _notiz_mit_serie(r)
    ev["abgesagt"] = abgesagt
    absender = (einstellungen.lesen(cur, "smtp") or {}).get("absender") or "info@markentrix.de"
    datei = regeln.ics("Markentrix", [ev], methode, organizer=absender, teilnehmer=r["teilnehmer_email"])
    s = r["start"].astimezone(TZ)
    wann = f"{s:%d.%m.%Y}" if r["ganztag"] else f"{s:%d.%m.%Y, %H:%M} Uhr"
    if abgesagt:
        betreff, kopf = f"Absage: {r['titel']} am {s:%d.%m.%Y}", f"der Termin „{r['titel']}“ am {wann} entfällt."
    else:
        betreff = ("Terminänderung: " if (r.get("sequenz") or 0) > 0 else "Einladung: ") + f"{r['titel']} am {s:%d.%m.%Y}"
        kopf = f"wir laden Sie zu folgendem Termin ein:\n\n{r['titel']}\n{wann}" + (f"\nOrt: {r['ort']}" if r.get("ort") else "") + (f"\n\n{r['notiz']}" if r.get("notiz") else "")
    text = f"Guten Tag,\n\n{kopf}\n\nDie Kalenderdatei im Anhang können Sie in Ihren Kalender übernehmen.{mailer.SIGNATUR}"
    return mailer.senden(r["teilnehmer_email"], betreff, text, anhang=("termin.ics", datei, "text/calendar"), kunden_id=r.get("kunden_id"), lead_id=r.get("lead_id"), art="termin")


def _bezug_pruefen(cur, d: TerminIn):
    for tab, wert in (("kunden", d.kunden_id), ("leads", d.lead_id)):
        if wert:
            cur.execute(f"SELECT 1 FROM {tab} WHERE id=%s", (wert,))
            if not cur.fetchone():
                raise HTTPException(404, "Kunde oder Lead nicht gefunden.")


@router.post("/termine")
def termin_neu(d: TerminIn, user: dict = Depends(require_admin)):
    s, e, bis = _werte(d)
    with tx("admin") as cur:
        _bezug_pruefen(cur, d)
        cur.execute("""INSERT INTO kalender_eintraege (art, titel, start, ende, ganztag, notiz, erstellt_von, ort, wiederholung, wiederholung_bis, kunden_id, lead_id, teilnehmer_email, erinnerung_min)
                       VALUES ('termin',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
                    (d.titel.strip(), s, e, d.ganztag, (d.notiz or "").strip() or None, user["id"], (d.ort or "").strip() or None, d.wiederholung, bis, d.kunden_id, d.lead_id,
                     d.teilnehmer_email, d.erinnerung_min))
        r = cur.fetchone()
        audit(cur, user, "kalender_termin_neu", None, {"serie": bool(d.wiederholung), "einladung": d.einladung})
        gesendet = None
        if d.einladung and d.teilnehmer_email:
            ok, fehler = _einladen(cur, r)
            gesendet = {"ok": ok, "fehler": None if ok else fehler}
            if ok:
                cur.execute("UPDATE kalender_eintraege SET einladung_gesendet_am=now() WHERE id=%s", (r["id"],))
    return {"ok": True, "id": r["id"], "einladung": gesendet}


@router.put("/termine/{eid}")
def termin_aendern(eid: str, d: TerminIn, user: dict = Depends(require_admin)):
    s, e, bis = _werte(d)
    with tx("admin") as cur:
        _bezug_pruefen(cur, d)
        cur.execute("""UPDATE kalender_eintraege SET titel=%s, start=%s, ende=%s, ganztag=%s, notiz=%s, ort=%s, wiederholung=%s, wiederholung_bis=%s, kunden_id=%s, lead_id=%s,
                              teilnehmer_email=%s, erinnerung_min=%s, sequenz=sequenz+1 WHERE id=%s AND art='termin' RETURNING *""",
                    (d.titel.strip(), s, e, d.ganztag, (d.notiz or "").strip() or None, (d.ort or "").strip() or None, d.wiederholung, bis, d.kunden_id, d.lead_id,
                     d.teilnehmer_email, d.erinnerung_min, eid))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Termin nicht gefunden.")
        gesendet = None
        if d.einladung and d.teilnehmer_email:
            ok, fehler = _einladen(cur, r)
            gesendet = {"ok": ok, "fehler": None if ok else fehler}
            if ok:
                cur.execute("UPDATE kalender_eintraege SET einladung_gesendet_am=now() WHERE id=%s", (eid,))
    return {"ok": True, "einladung": gesendet}


@router.delete("/termine/{eid}")
def termin_loeschen(eid: str, absagen: bool = False, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("DELETE FROM kalender_eintraege WHERE id=%s AND art='termin' RETURNING *", (eid,))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Termin nicht gefunden.")
        audit(cur, user, "kalender_termin_geloescht", None, {"absage": absagen})
        gesendet = None
        if absagen and r["teilnehmer_email"] and r["einladung_gesendet_am"]:
            r["sequenz"] = (r["sequenz"] or 0) + 1
            ok, fehler = _einladen(cur, r, "CANCEL")
            gesendet = {"ok": ok, "fehler": None if ok else fehler}
    return {"ok": True, "absage": gesendet}


@router.get("/bezug")
def bezug(kunden_id: str | None = None, lead_id: str | None = None, user: dict = Depends(require_admin)):
    """Anstehende und letzte Termine eines Kunden oder Leads (für die Akte)."""
    if bool(kunden_id) == bool(lead_id):
        raise HTTPException(400, "Entweder Kunde oder Lead angeben.")
    with tx("admin") as cur:
        cur.execute("""SELECT id, titel, start, ende, ganztag, ort, wiederholung, teilnehmer_email, einladung_gesendet_am FROM kalender_eintraege
                       WHERE art='termin' AND (kunden_id=%s OR lead_id=%s) AND (start > now() - interval '60 days' OR wiederholung IS NOT NULL) ORDER BY start DESC LIMIT 30""", (kunden_id, lead_id))
        return cur.fetchall()


@router.get("/termine/{eid}")
def termin_lesen(eid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("""SELECT e.*, coalesce(k.firma, l.firma) AS bezug_name FROM kalender_eintraege e LEFT JOIN kunden k ON k.id=e.kunden_id LEFT JOIN leads l ON l.id=e.lead_id WHERE e.id=%s""", (eid,))
        r = cur.fetchone()
    if not r:
        raise HTTPException(404, "Termin nicht gefunden.")
    return r


def _zeitraum(von: str, bis: str):
    v, b = _tag(von), _tag(bis)
    if b < v or (b - v).days > 70:
        raise HTTPException(400, "Zeitraum ungültig (höchstens 70 Tage).")
    return v, b, datetime(v.year, v.month, v.day, tzinfo=TZ).astimezone(timezone.utc), datetime(b.year, b.month, b.day, tzinfo=TZ).astimezone(timezone.utc) + timedelta(days=1)


@router.get("/mehr")
def mehr(von: str, bis: str, user: dict = Depends(require_admin)):
    """Zusätzliche Quellen im Zeitraum: weitere Vorkommen von Serien, fällige Aufgaben und Rechnungen, ablaufende Unterschriften."""
    v, b, a, e = _zeitraum(von, bis)
    with tx("admin") as cur:
        cur.execute("""SELECT x.*, coalesce(k.firma, l.firma) AS bezug_name FROM kalender_eintraege x LEFT JOIN kunden k ON k.id=x.kunden_id LEFT JOIN leads l ON l.id=x.lead_id
                       WHERE x.wiederholung IS NOT NULL AND x.start < %s AND (x.wiederholung_bis IS NULL OR x.wiederholung_bis >= %s)""", (e, v))
        serien = []
        for r in cur.fetchall():
            for s, z in regeln.vorkommen(r, a, e, ohne_original=True):
                serien.append({"id": r["id"], "titel": r["titel"], "start": s, "ende": z, "ganztag": r["ganztag"], "ort": r["ort"], "serie": r["wiederholung"], "bezug_name": r["bezug_name"]})
        cur.execute("""SELECT a.id, a.titel, a.faellig_am, a.zustaendig, k.firma FROM aufgaben a LEFT JOIN kunden k ON k.id=a.kunden_id
                       WHERE a.status='offen' AND a.faellig_am BETWEEN %s AND %s ORDER BY a.faellig_am LIMIT 300""", (v, b))
        aufgaben = cur.fetchall()
        cur.execute("""SELECT b.id, b.nummer, b.faellig_am, b.kunden_id, k.firma FROM belege b LEFT JOIN kunden k ON k.id=b.kunden_id
                       WHERE b.art='rechnung' AND b.status IN ('gestellt','versendet') AND b.bezahlt_am IS NULL AND b.faellig_am BETWEEN %s AND %s ORDER BY b.faellig_am LIMIT 300""", (v, b))
        rechnungen = cur.fetchall()
        cur.execute("""SELECT id, empfaenger_name, art, laeuft_ab_am FROM signaturen WHERE status IN ('gesendet','geoeffnet') AND laeuft_ab_am >= %s AND laeuft_ab_am < %s ORDER BY laeuft_ab_am LIMIT 200""", (a, e))
        signaturen = cur.fetchall()
    return {"serien": serien, "aufgaben": aufgaben, "rechnungen": rechnungen, "signaturen": signaturen}


# ---- iCal-Abo (nur lesen, Link mit geheimem Schlüssel; nichts läuft über Google) ----

def _abo_link(token: str) -> dict:
    https = f"{config.BASE_URL.rstrip('/')}/api/public/kalender-admin/{token}.ics"
    return {"https": https, "webcal": "webcal://" + https.split("://", 1)[1]}


@router.get("/abo")
def abo_lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        t = (einstellungen.lesen(cur, "kalender_abo") or {}).get("token")
    return {"link": _abo_link(t) if t else None}


@router.post("/abo/neu")
def abo_neu(user: dict = Depends(require_admin)):
    rate_limit("kalender-abo-neu:" + str(user["id"]), 10, 3600)
    t = secrets.token_urlsafe(32)
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "kalender_abo", {"token": t})
        audit(cur, user, "kalender_abo_neu")
    return {"link": _abo_link(t)}


@router.delete("/abo")
def abo_aus(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "kalender_abo", {})
        audit(cur, user, "kalender_abo_aus")
    return {"ok": True}


def abo_text() -> bytes:
    jetzt = datetime.now(timezone.utc)
    a, e = jetzt - timedelta(days=14), jetzt + timedelta(days=400)
    ev = []
    with tx("system") as cur:
        cur.execute("""SELECT * FROM kalender_eintraege WHERE art='termin' AND (start < %s AND ende > %s OR wiederholung IS NOT NULL) ORDER BY start LIMIT 1500""", (e, a))
        for r in cur.fetchall():
            if r["wiederholung"]:
                for i, (s, z) in enumerate(regeln.vorkommen(r, a, e)):
                    x = _ereignis(r)
                    x.update(uid=f"ke-{r['id']}-{s:%Y%m%d}", start=s, ende=z, notiz=_notiz_mit_serie(r))
                    ev.append(x)
            else:
                x = _ereignis(r)
                x["notiz"] = _notiz_mit_serie(r)
                ev.append(x)
        cur.execute("""SELECT g.id, g.start, g.ende, g.name, coalesce(l.firma, k.firma) AS firma FROM gespraechstermine g LEFT JOIN leads l ON l.id=g.lead_id LEFT JOIN kunden k ON k.id=g.kunden_id
                       WHERE g.status='gebucht' AND g.start < %s AND g.ende > %s LIMIT 500""", (e, a))
        for g in cur.fetchall():
            ev.append({"uid": f"gt-{g['id']}", "titel": "Erstgespräch: " + (g["firma"] or g["name"]), "start": g["start"], "ende": g["ende"], "ganztag": False})
        cur.execute("""SELECT a.id, a.titel, a.faellig_am, k.firma FROM aufgaben a LEFT JOIN kunden k ON k.id=a.kunden_id WHERE a.status='offen' AND a.faellig_am BETWEEN %s AND %s LIMIT 500""", (a.date(), e.date()))
        for t in cur.fetchall():
            s = datetime.combine(t["faellig_am"], datetime.min.time(), TZ)
            ev.append({"uid": f"au-{t['id']}", "titel": "Aufgabe: " + t["titel"] + (f" ({t['firma']})" if t["firma"] else ""), "start": s, "ende": s + timedelta(days=1), "ganztag": True})
        cur.execute("""SELECT id, nummer, faellig_am FROM belege WHERE art='rechnung' AND status IN ('gestellt','versendet') AND bezahlt_am IS NULL AND faellig_am BETWEEN %s AND %s LIMIT 500""", (a.date(), e.date()))
        for t in cur.fetchall():
            s = datetime.combine(t["faellig_am"], datetime.min.time(), TZ)
            ev.append({"uid": f"re-{t['id']}", "titel": f"Rechnung fällig: {t['nummer']}", "start": s, "ende": s + timedelta(days=1), "ganztag": True})
    return regeln.ics("Markentrix", ev)


@oeffentlich.get("/kalender-admin/{token}.ics")
def abo_ics(token: str, request: Request):
    rate_limit("kalender-admin:" + client_ip(request), 120, 600)
    if not (20 <= len(token) <= 80):
        raise HTTPException(404, "Nicht gefunden.")
    with tx("system") as cur:
        gespeichert = (einstellungen.lesen(cur, "kalender_abo") or {}).get("token") or ""
    if not gespeichert or not hmac.compare_digest(gespeichert.encode(), token.encode()):
        raise HTTPException(404, "Nicht gefunden.")
    return Response(abo_text(), media_type="text/calendar; charset=utf-8", headers={"Content-Disposition": 'inline; filename="markentrix.ics"'})


# ---- Erinnerung vor dem Termin (Job, jede Minute) ----

def erinnern() -> int:
    """Push an alle Admins, sobald 'Minuten vorher' erreicht ist. Je Vorkommen genau einmal."""
    from .jobs import _marker
    jetzt = datetime.now(timezone.utc)
    n = 0
    with tx("system") as cur:
        cur.execute("""SELECT * FROM kalender_eintraege WHERE erinnerung_min IS NOT NULL AND art='termin' AND NOT ganztag
                       AND (start < %s OR wiederholung IS NOT NULL) AND (wiederholung IS NULL OR wiederholung_bis IS NULL OR wiederholung_bis >= current_date - 1)""", (jetzt + timedelta(days=8),))
        kandidaten = cur.fetchall()
        admins = push.admins(cur)
    for r in kandidaten:
        fenster_ende = jetzt + timedelta(minutes=r["erinnerung_min"])
        for s, _z in regeln.vorkommen(r, jetzt, fenster_ende + timedelta(minutes=1)):
            if s <= jetzt or s > fenster_ende:
                continue
            if _marker(f"kal-erinn:{r['id']}:{s:%Y%m%d%H%M}"):
                lokal = s.astimezone(TZ)
                push.senden(admins, f"Termin um {lokal:%H:%M} Uhr", r["titel"] + (f" · {r['ort']}" if r["ort"] else ""), "/admin#kalender", tag="kalender")
                n += 1
    return n
