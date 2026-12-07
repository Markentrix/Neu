"""Wochenübersicht für Vertriebler: Montag früh eine kurze Meldung (Glocke und Push, optional Mail) mit den Zahlen der letzten Woche und dem aktuellen Fokus.
Standard aus (Einstellungen → Wochenübersicht). Es werden nur Zahlen des Vertrieblers selbst gezeigt, nie die anderer."""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from . import einstellungen, mailer, push
from .db import tx
from .leadkontakt import TZ
from .security import audit, require_admin

admin = APIRouter(prefix="/api/admin/einstellungen")


class WocheIn(BaseModel):
    aktiv: bool = False
    per_mail: bool = False


def _cfg(cur) -> dict:
    d = einstellungen.lesen(cur, "wochenuebersicht") or {}
    return {"aktiv": bool(d.get("aktiv")), "per_mail": bool(d.get("per_mail")), "zuletzt": d.get("zuletzt") or ""}


def letzte_woche() -> tuple[datetime, datetime]:
    """Montag 0 Uhr bis Montag 0 Uhr der vorigen Kalenderwoche (Berliner Zeit)."""
    jetzt = datetime.now(TZ)
    bis = (jetzt - timedelta(days=jetzt.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return bis - timedelta(days=7), bis


def zahlen(cur, pid) -> dict:
    von, bis = letzte_woche()
    cur.execute("""SELECT
      (SELECT count(*) FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id WHERE l.vertriebspartner_id=%(p)s AND a.art='anruf' AND a.zeit >= %(von)s AND a.zeit < %(bis)s) AS anrufe,
      (SELECT count(*) FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id WHERE l.vertriebspartner_id=%(p)s AND a.art='anruf' AND a.ergebnis='anruf_erreicht' AND a.zeit >= %(von)s AND a.zeit < %(bis)s) AS erreicht,
      (SELECT count(*) FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id WHERE l.vertriebspartner_id=%(p)s AND a.art='termin' AND a.zeit >= %(von)s AND a.zeit < %(bis)s) AS termine,
      (SELECT text FROM vertrieb_feedback WHERE partner_id=%(p)s AND erstellt_am > now() - interval '14 days' ORDER BY erstellt_am DESC LIMIT 1) AS fokus""", {"p": pid, "von": von, "bis": bis})
    return cur.fetchone()


def text(name: str, z: dict) -> tuple[str, str]:
    """(kurz für Push, lang für Mail)"""
    if z["termine"]:
        lob = f"{z['termine']} Termin{'e' if z['termine'] != 1 else ''} vereinbart: stark!"
    elif z["anrufe"]:
        lob = f"{z['anrufe']} Anrufe, davon {z['erreicht']} erreicht. Dranbleiben lohnt sich."
    else:
        lob = "Letzte Woche wurde nichts festgehalten. Kein Problem: Heute ist ein guter Tag für den Start."
    kurz = lob + (" Fokus: " + z["fokus"][:80] if z["fokus"] else "")
    vorname = (name or "").split(" ")[0] or "Hallo"
    lang = [f"Hallo {vorname},", "", "deine Woche bei Markentrix:", f"- Anrufe: {z['anrufe']} (erreicht: {z['erreicht']})", f"- Termine vereinbart: {z['termine']}", "", lob]
    if z["fokus"]:
        lang += ["", "Dein Fokus: " + z["fokus"]]
    lang += ["", "Dein Markentrix-Team", "Dieser Text wurde mit KI-Unterstützung vorbereitet."]
    return kurz, "\n".join(lang)


def wochenuebersicht(cfg):
    """Montags zwischen 8 und 11 Uhr, höchstens einmal pro Kalenderwoche."""
    jetzt = datetime.now(TZ)
    if jetzt.weekday() != 0 or not 8 <= jetzt.hour < 11:
        return
    woche = jetzt.strftime("%G-W%V")
    with tx("system") as cur:
        c = _cfg(cur)
        if not c["aktiv"] or c["zuletzt"] == woche:
            return
        einstellungen.schreiben(cur, "wochenuebersicht", {"aktiv": True, "per_mail": c["per_mail"], "zuletzt": woche})   # zuerst markieren: kein Doppelversand
        cur.execute("SELECT id, name, email FROM vertriebspartner WHERE status='aktiv' ORDER BY name")
        liste = cur.fetchall()
        aufgaben = [(p, push.partner(cur, p["id"]), zahlen(cur, p["id"])) for p in liste]
    for p, ids, z in aufgaben:
        if not ids:
            continue
        kurz, lang = text(p["name"], z)
        push.senden(ids, "Deine Woche bei Markentrix", kurz, "/vertrieb#uebersicht", "woche")
        if c["per_mail"] and p["email"] and mailer.konfiguriert():
            mailer.senden(p["email"], "Deine Woche bei Markentrix", lang)


@admin.get("/wochenuebersicht")
def lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        c = _cfg(cur)
        cur.execute("SELECT id, name FROM vertriebspartner WHERE status='aktiv' ORDER BY name LIMIT 1")
        p = cur.fetchone()
        vorschau = text(p["name"], zahlen(cur, p["id"]))[1] if p else ""
    return {"aktiv": c["aktiv"], "per_mail": c["per_mail"], "zuletzt": c["zuletzt"], "vorschau": vorschau}


@admin.put("/wochenuebersicht")
def speichern(data: WocheIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        alt = _cfg(cur)
        einstellungen.schreiben(cur, "wochenuebersicht", {"aktiv": data.aktiv, "per_mail": data.per_mail, "zuletzt": alt["zuletzt"]})
        audit(cur, user, "einstellungen_wochenuebersicht", None, {"aktiv": data.aktiv, "per_mail": data.per_mail})
    return {"ok": True}
