"""Team-Übersicht „Wer steht wo?“ für den Admin: Einarbeitung, Aktivität, Rolle und Ampel je Vertriebler, dazu die Erinnerung per Knopfdruck."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import mailer, push
from .db import tx
from .eignung_fragen import VORSCHLAG_TEXT
from .routes_vertragportal import einarbeitung
from .security import audit, require_admin

admin = APIRouter(prefix="/api/admin/vertrieb")
SPERRE_STUNDEN = 20   # höchstens eine Erinnerung pro Vertriebler und Tag


def _tage(zeit) -> int | None:
    return None if not zeit else (datetime.now(timezone.utc) - zeit).days


def bewerten(z: dict) -> tuple[str, str]:
    """(Ampel, Hinweis). rot = jetzt kümmern, gelb = im Blick behalten, gruen = läuft."""
    seit_aktiv = _tage(z["letzte_aktivitaet"] or z["letzter_login"])
    offen = z["gesamt"] - z["erledigt"]
    if not z["hat_zugang"]:
        t = _tage(z["erstellt_am"]) or 0
        return ("rot" if t >= 3 else "gelb"), f"Einladung noch nicht angenommen (seit {t} Tagen)" if t else "Gerade angelegt, Einladung noch offen"
    if z["eignung_offen"]:
        return "gelb", "Fragebogen abgegeben: Rolle bestätigen"
    if offen and (seit_aktiv is None or seit_aktiv >= 5):
        return "rot", f"{offen} Startschritte offen, " + (f"seit {seit_aktiv} Tagen nichts passiert" if seit_aktiv is not None else "noch keine Aktivität")
    if offen:
        return "gelb", f"{offen} Startschritte offen"
    if z["anrufe_7t"] == 0 and (_tage(z["erstellt_am"]) or 0) >= 7:
        return "rot" if (seit_aktiv or 0) >= 7 else "gelb", "Seit 7 Tagen kein Anruf festgehalten"
    return "gruen", "Läuft"


@admin.get("/team")
def team(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("""SELECT v.id, v.name, v.status, v.unterrolle, v.vertrag_erforderlich, v.erstellt_am, v.erinnert_am,
              (SELECT max(b.letzter_login) FROM benutzer b WHERE b.vertriebspartner_id=v.id) AS letzter_login,
              EXISTS (SELECT 1 FROM benutzer b WHERE b.vertriebspartner_id=v.id AND b.aktiv AND b.passwort_hash IS NOT NULL) AS hat_zugang,
              (SELECT max(a.zeit) FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id WHERE l.vertriebspartner_id=v.id) AS letzte_aktivitaet,
              (SELECT count(*) FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id WHERE l.vertriebspartner_id=v.id AND a.art='anruf' AND a.zeit > now() - interval '7 days') AS anrufe_7t,
              e.vorschlag, e.sicherheit, e.bestaetigt_rolle
            FROM vertriebspartner v LEFT JOIN vertrieb_eignung e ON e.partner_id=v.id WHERE v.status IN ('anfrage','aktiv','pausiert') ORDER BY v.name LIMIT 100""")
        zeilen = cur.fetchall()
        out = []
        for z in zeilen:
            pk = einarbeitung(cur, z["id"])
            z["erledigt"], z["gesamt"] = sum(1 for x in pk if x["erledigt"]), len(pk)
            z["eignung_offen"] = bool(z["vorschlag"]) and not z["bestaetigt_rolle"]
            ampel, hinweis = bewerten(z)
            out.append({"id": z["id"], "name": z["name"], "status": z["status"], "rolle": z["unterrolle"], "ampel": ampel, "hinweis": hinweis, "erledigt": z["erledigt"], "gesamt": z["gesamt"],
                        "offen": [x["text"] for x in pk if not x["erledigt"]][:3], "letzte_aktivitaet": z["letzte_aktivitaet"], "letzter_login": z["letzter_login"], "hat_zugang": z["hat_zugang"],
                        "anrufe_7t": z["anrufe_7t"], "vorschlag": z["vorschlag"], "vorschlag_text": VORSCHLAG_TEXT.get(z["vorschlag"] or ""), "sicherheit": z["sicherheit"],
                        "rolle_offen": z["eignung_offen"], "erinnert_am": z["erinnert_am"]})
    rang = {"rot": 0, "gelb": 1, "gruen": 2}
    out.sort(key=lambda x: (rang[x["ampel"]], x["name"]))
    return {"team": out, "zahl": {k: sum(1 for x in out if x["ampel"] == k) for k in rang}}


class ErinnernIn(BaseModel):
    per_mail: bool = False


@admin.post("/partner/{pid}/erinnern")
def erinnern(pid: str, d: ErinnernIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("SELECT name, email, status, erinnert_am, (erinnert_am > now() - make_interval(hours => %s)) AS zu_frisch FROM vertriebspartner WHERE id=%s", (SPERRE_STUNDEN, pid))
        p = cur.fetchone()
        if not p:
            raise HTTPException(404, "Vertriebler nicht gefunden.")
        if p["zu_frisch"]:
            raise HTTPException(409, "Dieser Vertriebler wurde heute schon erinnert. Bitte morgen noch einmal versuchen.")
        offen = [x["text"] for x in einarbeitung(cur, pid) if not x["erledigt"]][:3]
        cur.execute("SELECT EXISTS (SELECT 1 FROM benutzer WHERE vertriebspartner_id=%s AND aktiv AND passwort_hash IS NOT NULL) AS z", (pid,))
        ids = push.partner(cur, pid) if cur.fetchone()["z"] else []   # ohne angenommene Einladung hört niemand die Glocke: dann nur Mail
        cur.execute("UPDATE vertriebspartner SET erinnert_am=now() WHERE id=%s", (pid,))
        audit(cur, user, "vertrieb_erinnert", None, {"partner": pid})
    vorname = (p["name"] or "").split(" ")[0] or "Hallo"
    zeile = ("Dir fehlt noch: " + "; ".join(offen) + ". Alles dazu findest du unter „So geht’s“.") if offen else "Schau gern wieder ins Portal: Unter „Heute“ wartet dein nächster Anruf."
    if ids:
        push.senden(ids, "Kleine Erinnerung von Markentrix", zeile, "/vertrieb#willkommen" if offen else "/vertrieb#heute", "erinnerung")
    mail = False
    if (d.per_mail or not ids) and p["email"] and mailer.konfiguriert():
        mail = bool(mailer.senden(p["email"], "Kleine Erinnerung von Markentrix", f"Hallo {vorname},\n\n{zeile}\n\nBei Fragen melde dich einfach bei uns.\n\nDein Markentrix-Team\nDieser Text wurde mit KI-Unterstützung vorbereitet.")[0])
    if not ids and not mail:
        raise HTTPException(409, "Es gibt noch keinen Portal-Zugang und keine Mail konnte gesendet werden. Bitte die Einladung prüfen.")
    return {"ok": True, "push": bool(ids), "mail": mail}
