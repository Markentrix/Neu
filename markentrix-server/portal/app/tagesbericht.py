"""Täglicher Kurzbericht an den Admin: Was haben die Vertriebler heute geschafft? (Anrufe, erreicht, Termine, Angebote, überfällige Wiedervorlagen.)
Standard aus. Wirkt nur auf die interne Admin-Mail, nichts geht an Vertriebler oder Leads."""
import re
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from . import einstellungen, mailer
from .db import tx
from .leadkontakt import TZ
from .security import audit, require_admin

admin = APIRouter(prefix="/api/admin/einstellungen")
_ZEIT = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class TagesberichtIn(BaseModel):
    aktiv: bool = False
    uhrzeit: str = Field(default="18:00", max_length=5)


def admin_empfaenger(cur) -> str | None:
    an = (einstellungen.lesen(cur, "benachrichtigung") or {}).get("alarm_email")
    if not an:
        cur.execute("SELECT email FROM benutzer WHERE rolle='admin' AND aktiv ORDER BY erstellt_am LIMIT 1")
        r = cur.fetchone()
        an = r and r["email"]
    return an or None


def _cfg(cur) -> dict:
    d = einstellungen.lesen(cur, "tagesbericht") or {}
    return {"aktiv": bool(d.get("aktiv")), "uhrzeit": d.get("uhrzeit") or "18:00", "zuletzt": d.get("zuletzt") or ""}


def zahlen(cur) -> list[dict]:
    cur.execute("""SELECT v.id, v.name,
        (SELECT count(*) FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id WHERE l.vertriebspartner_id=v.id AND a.art='anruf' AND (a.zeit AT TIME ZONE 'Europe/Berlin')::date=(now() AT TIME ZONE 'Europe/Berlin')::date) AS anrufe,
        (SELECT count(*) FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id WHERE l.vertriebspartner_id=v.id AND a.art='anruf' AND a.ergebnis='anruf_erreicht' AND (a.zeit AT TIME ZONE 'Europe/Berlin')::date=(now() AT TIME ZONE 'Europe/Berlin')::date) AS erreicht,
        (SELECT count(*) FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id WHERE l.vertriebspartner_id=v.id AND a.art='termin' AND (a.zeit AT TIME ZONE 'Europe/Berlin')::date=(now() AT TIME ZONE 'Europe/Berlin')::date) AS termine,
        (SELECT count(*) FROM belege b JOIN leads l ON l.id=b.lead_id WHERE l.vertriebspartner_id=v.id AND b.art='angebot' AND (b.erstellt_am AT TIME ZONE 'Europe/Berlin')::date=(now() AT TIME ZONE 'Europe/Berlin')::date) AS angebote,
        (SELECT count(*) FROM leads l WHERE l.vertriebspartner_id=v.id AND l.wiedervorlage_am < (now() AT TIME ZONE 'Europe/Berlin')::date AND l.status NOT IN ('gewonnen','verloren','tot','gesperrt','consent_ausstehend')) AS ueberfaellig
        FROM vertriebspartner v WHERE v.status='aktiv' ORDER BY v.name""")
    return [dict(r) for r in cur.fetchall()]


def text(zeilen: list[dict], tag: str) -> str:
    if not zeilen:
        return f"Kurzbericht Vertrieb für {tag}\n\nEs gibt keine aktiven Vertriebler."
    out = [f"Kurzbericht Vertrieb für {tag}", ""]
    for z in zeilen:
        out.append(f"{z['name']}: {z['anrufe']} Anrufe ({z['erreicht']} erreicht), {z['termine']} Termine, {z['angebote']} Angebote, {z['ueberfaellig']} überfällige Wiedervorlagen")
    stille = [z["name"] for z in zeilen if not z["anrufe"]]
    out += ["", f"Insgesamt: {sum(z['anrufe'] for z in zeilen)} Anrufe, {sum(z['erreicht'] for z in zeilen)} erreicht, {sum(z['termine'] for z in zeilen)} Termine, {sum(z['angebote'] for z in zeilen)} Angebote."]
    out.append("Heute ohne festgehaltenen Anruf: " + (", ".join(stille) if stille else "niemand"))
    out += ["", "Hinweis: Gezählt wird, was im Portal festgehalten wurde.", "", "Ihr Markentrix-Portal", "Dieser Text wurde mit KI-Unterstützung vorbereitet."]
    return "\n".join(out)


def _senden(cur) -> tuple[bool, str]:
    an = admin_empfaenger(cur)
    if not an:
        return False, "Es ist keine Empfänger-Adresse hinterlegt (Einstellungen → Benachrichtigungen)."
    jetzt = datetime.now(TZ)
    return mailer.senden(an, f"Kurzbericht Vertrieb {jetzt.strftime('%d.%m.%Y')}", text(zahlen(cur), jetzt.strftime("%d.%m.%Y")))


def tagesbericht(cfg):
    """Werktags zur gewählten Uhrzeit (bis 3 Stunden danach), höchstens einmal am Tag."""
    jetzt = datetime.now(TZ)
    if jetzt.weekday() >= 5:
        return
    with tx("system") as cur:
        c = _cfg(cur)
        heute = jetzt.date().isoformat()
        if not c["aktiv"] or c["zuletzt"] == heute:
            return
        soll = datetime.combine(jetzt.date(), datetime.strptime(c["uhrzeit"], "%H:%M").time(), tzinfo=TZ)
        if not 0 <= (jetzt - soll).total_seconds() < 3 * 3600:
            return
        einstellungen.schreiben(cur, "tagesbericht", {"aktiv": True, "uhrzeit": c["uhrzeit"], "zuletzt": heute})   # zuerst markieren: kein Doppelversand
        _senden(cur)


@admin.get("/tagesbericht")
def lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        c = _cfg(cur)
        return {"aktiv": c["aktiv"], "uhrzeit": c["uhrzeit"], "zuletzt": c["zuletzt"]}


@admin.put("/tagesbericht")
def speichern(data: TagesberichtIn, user: dict = Depends(require_admin)):
    from fastapi import HTTPException
    if not _ZEIT.match(data.uhrzeit):
        raise HTTPException(400, "Uhrzeit bitte als HH:MM angeben, z. B. 18:00.")
    with tx("admin") as cur:
        alt = _cfg(cur)
        einstellungen.schreiben(cur, "tagesbericht", {"aktiv": data.aktiv, "uhrzeit": data.uhrzeit, "zuletzt": alt["zuletzt"]})
        audit(cur, user, "einstellungen_tagesbericht", None, {"aktiv": data.aktiv, "uhrzeit": data.uhrzeit})
    return {"ok": True}


@admin.post("/tagesbericht/test")
def testbericht(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        ok, fehler = _senden(cur)
        an = admin_empfaenger(cur)
    return {"ok": ok, "an": an, "fehler": fehler}
