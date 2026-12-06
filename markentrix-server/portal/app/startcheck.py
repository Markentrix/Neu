"""Startcheck vor dem Vertriebsstart: Prüft lesend, ob alles eingerichtet ist, was 7 neue Vertriebler brauchen. Ändert nichts, sendet nichts.
Jeder Punkt: ok (grün), warn (gelb, bewusst entscheiden) oder fehlt (rot, vorher erledigen) – mit Hinweis, wo man es behebt."""
from fastapi import APIRouter, Depends

from . import einstellungen, mailer, mailfreigabe
from .db import tx
from .security import require_admin
from .tagesbericht import admin_empfaenger

router = APIRouter(prefix="/api/admin/startcheck")


def pruefen(cur) -> list[dict]:
    out = []

    def p(titel, status, hinweis):
        out.append({"titel": titel, "status": status, "hinweis": hinweis})

    p("Mail-Versand eingerichtet", "ok" if mailer.konfiguriert() else "fehlt", "SMTP ist hinterlegt." if mailer.konfiguriert() else "Admin → Einstellungen → E-Mail: SMTP eintragen, dann „Mail-Check vor dem Start“ ausführen.")
    an = admin_empfaenger(cur)
    p("Empfänger für Systemmails", "ok" if an else "fehlt", f"Mails an das Team gehen an {an}." if an else "Admin → Einstellungen → Benachrichtigungen: Alarm-Adresse eintragen.")
    cur.execute("SELECT count(*) AS n FROM vertriebspartner WHERE status='aktiv'")
    n = cur.fetchone()["n"]
    p("Aktive Vertriebler", "ok" if n else "warn", f"{n} aktive Vertriebler angelegt." if n else "Noch keine aktiven Vertriebler: Admin → Vertrieb → Vertriebler einladen.")
    cur.execute("SELECT count(*) AS n FROM benutzer WHERE rolle='vertrieb' AND aktiv AND passwort_hash IS NULL")
    offen = cur.fetchone()["n"]
    p("Einladungen angenommen", "ok" if not offen else "warn", "Alle eingeladenen Vertriebler haben ein Passwort gesetzt." if not offen else f"{offen} Einladungen sind noch nicht angenommen (Link neu senden, falls nötig).")
    s = einstellungen.lesen(cur, "spielregeln") or {}
    p("Spielregeln und Erreichbarkeit", "ok" if s.get("erreichbar") else "warn", "Erreichbarkeit des Teams ist hinterlegt." if s.get("erreichbar") else "Admin → Einstellungen → Spielregeln: Erreichbarkeit eintragen und Texte prüfen (Datenschutz am besten vom Anwalt).")
    b = einstellungen.lesen(cur, "buchung") or {}
    p("Terminbuchung für Erstgespräche", "ok" if b.get("aktiv") else "warn", "Erstgespräch-Buchung ist aktiv." if b.get("aktiv") else "Admin → Einstellungen → Terminbuchung aktivieren, sonst können Vertriebler keine Gespräche legen.")
    p("Videolink für Gespräche", "ok" if b.get("video_link") else "warn", "Ein allgemeiner Videolink ist hinterlegt." if b.get("video_link") else "Kein allgemeiner Videolink: Jeder Vertriebler muss seinen eigenen hinterlegen (Menü Termine).")
    v = einstellungen.lesen(cur, "vertrieb") or {}
    p("Lead-Verteilung", "ok", "Automatische Verteilung ist aus: du teilst Leads selbst zu (empfohlen für den Start)." if not v.get("auto_zuweisung") else "Automatische Verteilung ist AN: Leads gehen ohne dein Zutun an Vertriebler.")
    p("Mail-Freigabe", "ok", "Automatische Mails an Leads und Kunden werden von dir freigegeben." if not mailfreigabe.automatik_an(cur) else "Automatik ist AN: Mails an Leads gehen ohne Freigabe raus.")
    t = einstellungen.lesen(cur, "tagesbericht") or {}
    p("Täglicher Kurzbericht", "ok" if t.get("aktiv") else "warn", "Der Kurzbericht kommt werktags per Mail." if t.get("aktiv") else "Admin → Einstellungen → Täglicher Kurzbericht einschalten (optional, empfohlen in den ersten Wochen).")
    return out


@router.get("")
def lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        punkte = pruefen(cur)
    rot = sum(1 for x in punkte if x["status"] == "fehlt")
    gelb = sum(1 for x in punkte if x["status"] == "warn")
    return {"punkte": punkte, "fehlt": rot, "warn": gelb, "bereit": rot == 0,
            "hinweis": "Nicht prüfbar vom Portal: Anwaltsprüfung, externes Backup, externer Uptime-Monitor und ein echter Probe-Termin mit echter Mail."}
