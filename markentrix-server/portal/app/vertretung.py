"""Notfall-Vertretung für den Betrieb des Portals: Ein von dir angelegter Admin-Zugang bleibt gesperrt, bis er freigeschaltet wird (von Hand oder, wenn eingeschaltet,
automatisch, sobald sich alle anderen Vollzugriff-Admins N Tage lang nicht gemeldet haben). Ab Werk aus. Es werden keine Passwörter weitergegeben und nichts ausgezahlt;
die Vertretung bekommt genau die Rechte, die du ihrem Zugang gegeben hast. Rechtlich (Vollmacht, Datenzugriff, AVV) gehört das zum Anwalt (docs/ANWALT-CHECKLISTE.md)."""
import logging
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import config, einstellungen, mailer
from .db import tx
from .security import audit, require_voll

log = logging.getLogger("mk.vertretung")
router = APIRouter(prefix="/api/admin/vertretung")
WARNUNG_TAGE = 3


def _cfg(cur) -> dict:
    return {"benutzer_id": None, "automatik": False, "tage": 14, "aktiviert_am": None, "art": None, **(einstellungen.lesen(cur, "vertretung") or {})}


def _zugang(cur, bid):
    if not bid:
        return None
    cur.execute("SELECT id, email, name, aktiv, passwort_hash IS NOT NULL AS hat_passwort FROM benutzer WHERE id=%s AND rolle='admin'", (bid,))
    return cur.fetchone()


def _alarm_adresse(cur) -> str | None:
    an = (einstellungen.lesen(cur, "benachrichtigung") or {}).get("alarm_email")
    if not an:
        cur.execute("SELECT email FROM benutzer WHERE rolle='admin' AND aktiv AND admin_rechte IS NULL AND id::text <> %s ORDER BY erstellt_am LIMIT 1", ((_cfg(cur)["benutzer_id"] or ""),))
        r = cur.fetchone()
        an = r and r["email"]
    return an or None


def letztes_lebenszeichen(cur, vertretung_id) -> datetime | None:
    """Letzte Anmeldung oder protokollierte Aktion eines Vollzugriff-Admins (außer der Vertretung selbst)."""
    cur.execute("""SELECT max(greatest(b.letzter_login, b.erstellt_am,
                         (SELECT max(zeit) FROM audit_log a WHERE a.benutzer_id = b.id),
                         (SELECT max(erstellt_am) FROM sitzungen s WHERE s.benutzer_id = b.id))) AS t
                   FROM benutzer b WHERE b.rolle='admin' AND b.aktiv AND b.admin_rechte IS NULL AND b.id::text <> %s""", (vertretung_id or "",))
    r = cur.fetchone()
    return r and r["t"]


def aktivieren(cur, art: str) -> bool:
    """Schaltet den Vertretungs-Zugang frei und informiert alle Beteiligten. False, wenn nichts eingerichtet ist oder er schon aktiv ist."""
    c = _cfg(cur)
    z = _zugang(cur, c["benutzer_id"])
    if not z or c["aktiviert_am"]:
        return False
    cur.execute("UPDATE benutzer SET aktiv=true, fehlversuche=0, gesperrt_bis=NULL WHERE id=%s", (z["id"],))
    einstellungen.schreiben(cur, "vertretung", {**c, "aktiviert_am": datetime.now(timezone.utc).isoformat(timespec="seconds"), "art": art})
    audit(cur, None, "vertretung_aktiviert", None, {"art": art})
    alarm = _alarm_adresse(cur)
    wie = "von Hand freigeschaltet" if art == "manuell" else f"automatisch freigeschaltet, weil sich {c['tage']} Tage lang kein Vollzugriff-Admin gemeldet hat"
    try:
        mailer.senden(z["email"], "Markentrix: Ihr Vertretungs-Zugang ist freigeschaltet",
                      f"Guten Tag{' ' + z['name'] if z['name'] else ''},\n\nIhr Zugang zum Markentrix-Portal wurde {wie}. Sie können sich jetzt mit Ihrem Passwort anmelden: {config.BASE_URL.rstrip('/')}/admin\n\n"
                      "Sie sind als Vertretung eingetragen. Bitte kümmern Sie sich um offene Kundenanfragen und halten Sie sich an die getroffenen Absprachen." + mailer.SIGNATUR)
        if alarm and alarm.lower() != z["email"].lower():
            mailer.senden(alarm, "Markentrix: Die Vertretung wurde freigeschaltet", f"Der Vertretungs-Zugang ({z['email']}) wurde {wie}. Zurücksetzen: Admin → Einstellungen → Vertretung → „Wieder sperren“." + mailer.SIGNATUR)
    except Exception:  # noqa: BLE001 - die Freischaltung gilt auch ohne Mail
        log.exception("Vertretung: Mail nicht verschickt")
    return True


def deaktivieren(cur) -> bool:
    c = _cfg(cur)
    z = _zugang(cur, c["benutzer_id"])
    if not z:
        return False
    cur.execute("UPDATE benutzer SET aktiv=false WHERE id=%s", (z["id"],))
    cur.execute("DELETE FROM sitzungen WHERE benutzer_id=%s", (z["id"],))
    einstellungen.schreiben(cur, "vertretung", {**c, "aktiviert_am": None, "art": None})
    audit(cur, None, "vertretung_gesperrt", None, {})
    return True


def lauf(cfg=None):
    """Täglich: bei eingeschalteter Automatik rechtzeitig warnen und nach N Tagen ohne Lebenszeichen freischalten."""
    heute = date.today().isoformat()
    with tx("system") as cur:
        c = _cfg(cur)
        if not c["automatik"] or not c["benutzer_id"] or c["aktiviert_am"] or not _zugang(cur, c["benutzer_id"]):
            return
        t = letztes_lebenszeichen(cur, c["benutzer_id"])
        if not t:
            return
        tage = (datetime.now(timezone.utc) - t).days
        if tage >= c["tage"]:
            aktivieren(cur, "automatik")
            return
        if tage >= c["tage"] - WARNUNG_TAGE:
            cur.execute("INSERT INTO job_marker (schluessel) VALUES (%s) ON CONFLICT DO NOTHING", (f"vertretung-warnung-{t.date().isoformat()}",))
            if cur.rowcount == 1:
                an = _alarm_adresse(cur)
                if an:
                    mailer.senden(an, "Markentrix: Vertretung wird bald freigeschaltet",
                                  f"Du hast dich seit {tage} Tagen nicht im Portal gemeldet. In {c['tage'] - tage} Tagen wird dein Vertretungs-Zugang automatisch freigeschaltet. "
                                  f"Wenn das nicht gewollt ist: einmal anmelden ({config.BASE_URL.rstrip('/')}/admin) oder die Automatik unter Einstellungen → Vertretung ausschalten." + mailer.SIGNATUR)
    log.info("Vertretung geprüft am %s", heute)


@router.get("")
def lesen(user: dict = Depends(require_voll)):
    with tx("admin") as cur:
        c = _cfg(cur)
        z = _zugang(cur, c["benutzer_id"])
        t = letztes_lebenszeichen(cur, c["benutzer_id"])
        cur.execute("SELECT id, email, name FROM benutzer WHERE rolle='admin' AND id <> %s AND passwort_hash IS NOT NULL ORDER BY email", (user["id"],))
        return {"automatik": c["automatik"], "tage": c["tage"], "aktiviert_am": c["aktiviert_am"], "art": c["art"], "zugang": z and {"id": z["id"], "email": z["email"], "name": z["name"], "aktiv": z["aktiv"]},
                "lebenszeichen": t, "kandidaten": cur.fetchall(), "warnung_tage": WARNUNG_TAGE}


class VertretungIn(BaseModel):
    benutzer_id: str | None = None
    automatik: bool = False
    tage: int = Field(default=14, ge=7, le=90)


@router.put("")
def speichern(d: VertretungIn, user: dict = Depends(require_voll)):
    with tx("admin") as cur:
        alt = _cfg(cur)
        if d.benutzer_id:
            z = _zugang(cur, d.benutzer_id)
            if not z:
                raise HTTPException(400, "Bitte einen bestehenden Admin-Zugang wählen.")
            if str(z["id"]) == str(user["id"]):
                raise HTTPException(400, "Die Vertretung muss eine andere Person sein als du.")
            if not z["hat_passwort"]:
                raise HTTPException(400, "Diese Person hat ihr Passwort noch nicht gesetzt. Bitte zuerst die Einladung annehmen lassen, sonst kommt sie im Ernstfall nicht hinein.")
        elif d.automatik:
            raise HTTPException(400, "Für die Automatik brauchst du zuerst eine Person als Vertretung.")
        wechsel = str(alt["benutzer_id"] or "") != str(d.benutzer_id or "")
        neu = {**alt, "benutzer_id": d.benutzer_id, "automatik": d.automatik, "tage": d.tage}
        if wechsel:
            neu["aktiviert_am"], neu["art"] = None, None
            if d.benutzer_id:
                cur.execute("UPDATE benutzer SET aktiv=false WHERE id=%s", (d.benutzer_id,))      # bleibt gesperrt, bis sie gebraucht wird
                cur.execute("DELETE FROM sitzungen WHERE benutzer_id=%s", (d.benutzer_id,))
        einstellungen.schreiben(cur, "vertretung", neu)
        audit(cur, user, "vertretung_einstellung", None, {"automatik": d.automatik, "tage": d.tage, "gesetzt": bool(d.benutzer_id)})
    return {"ok": True}


@router.post("/aktivieren")
def jetzt(user: dict = Depends(require_voll)):
    with tx("admin") as cur:
        if not aktivieren(cur, "manuell"):
            raise HTTPException(400, "Es ist keine Vertretung eingerichtet oder sie ist schon freigeschaltet.")
    return {"ok": True}


@router.post("/sperren")
def sperren(user: dict = Depends(require_voll)):
    with tx("admin") as cur:
        if not deaktivieren(cur):
            raise HTTPException(400, "Es ist keine Vertretung eingerichtet.")
    return {"ok": True}
