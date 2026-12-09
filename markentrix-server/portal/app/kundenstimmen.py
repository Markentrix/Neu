"""Kundenstimmen: Wer in der Umfrage 9 oder 10 Punkte gibt, kann seinen Kommentar ausdrücklich zur Veröffentlichung freigeben.
Ablauf: Kunde stimmt zu (mit Nachweis) → Team prüft und gibt frei → erst dann liefert die öffentliche Schnittstelle den Text. Widerruf jederzeit.
Standard aus (Einstellung „kundenstimmen“, aktiv). Wortlaut der Einwilligung und Veröffentlichung gehören vor dem Einschalten zum Anwalt."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from . import einstellungen
from .db import tx
from .security import audit, client_ip, rate_limit, require_admin, require_inhaber

kunde = APIRouter(prefix="/api/kunde")
admin = APIRouter(prefix="/api/admin/kundenstimmen")
public = APIRouter(prefix="/api/public")

MIN_PUNKTE = 9
EINWILLIGUNG = ("Ich bin einverstanden, dass Markentrix meine Rückmeldung (den Text unten) mit der gewählten Angabe zu meiner Person auf der Website und in "
                "Werbematerial zeigt. Ich kann das jederzeit ohne Angabe von Gründen widerrufen; dann wird der Text entfernt.")


def aktiv(cur) -> bool:
    return bool((einstellungen.lesen(cur, "kundenstimmen") or {}).get("aktiv"))


class StimmeIn(BaseModel):
    text: str = Field(min_length=10, max_length=600)
    anzeige: str = Field(pattern="^(name_firma|firma|anonym)$")
    einwilligung: bool


@kunde.get("/kundenstimmen")
def eigene(user: dict = Depends(require_inhaber)):
    """Angebot zur Freigabe (nur wenn eingeschaltet und eine gute, noch nicht freigegebene Umfrage mit Kommentar vorliegt) und die bisherigen Freigaben."""
    kid = user["kunden_id"]
    with tx("system") as cur:
        an = aktiv(cur)
        cur.execute("SELECT id, status, text, anzeige, einwilligung_am FROM kundenstimmen WHERE kunden_id=%s ORDER BY einwilligung_am DESC", (kid,))
        stimmen = cur.fetchall()
        angebot = None
        if an:
            cur.execute("""SELECT u.id, u.punkte, u.kommentar FROM kunden_umfragen u WHERE u.kunden_id=%s AND u.beantwortet_am IS NOT NULL AND u.punkte >= %s
                           AND length(coalesce(u.kommentar,'')) >= 10 AND NOT EXISTS (SELECT 1 FROM kundenstimmen s WHERE s.umfrage_id=u.id)
                           ORDER BY u.beantwortet_am DESC LIMIT 1""", (kid, MIN_PUNKTE))
            angebot = cur.fetchone()
    return {"aktiv": an, "angebot": angebot, "einwilligung_text": EINWILLIGUNG, "stimmen": stimmen}


@kunde.post("/umfrage/{uid}/kundenstimme")
def zustimmen(uid: str, data: StimmeIn, request: Request, user: dict = Depends(require_inhaber)):
    rate_limit("stimme:" + str(user["kunden_id"]), 10, 600)
    if not data.einwilligung:
        raise HTTPException(422, "Ohne Ihre Zustimmung veröffentlichen wir nichts.")
    with tx("system") as cur:
        if not aktiv(cur):
            raise HTTPException(404, "Nicht verfügbar.")
        cur.execute("SELECT id FROM kunden_umfragen WHERE id::text=%s AND kunden_id=%s AND punkte >= %s AND beantwortet_am IS NOT NULL", (uid, user["kunden_id"], MIN_PUNKTE))
        if not cur.fetchone():
            raise HTTPException(404, "Nicht gefunden.")
        cur.execute("""INSERT INTO kundenstimmen (kunden_id, umfrage_id, text, anzeige, einwilligung_text, einwilligung_ip, einwilligung_von)
                       VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (umfrage_id) WHERE umfrage_id IS NOT NULL DO NOTHING RETURNING id""",
                    (user["kunden_id"], uid, " ".join(data.text.split()), data.anzeige, EINWILLIGUNG, client_ip(request), user.get("email")))
        if not cur.fetchone():
            raise HTTPException(409, "Dazu liegt schon eine Freigabe vor.")
        audit(cur, user, "kundenstimme_zugestimmt", user["kunden_id"], {"anzeige": data.anzeige})
    return {"ok": True}


@kunde.delete("/kundenstimmen/{sid}")
def widerrufen(sid: str, user: dict = Depends(require_inhaber)):
    """Widerruf: Text wird sofort gelöscht, der Nachweis der Einwilligung bleibt."""
    with tx("system") as cur:
        cur.execute("""UPDATE kundenstimmen SET status='widerrufen', text=NULL, widerrufen_am=now() WHERE id::text=%s AND kunden_id=%s AND status <> 'widerrufen' RETURNING id""", (sid, user["kunden_id"]))
        if not cur.fetchone():
            raise HTTPException(404, "Nicht gefunden.")
        audit(cur, user, "kundenstimme_widerrufen", user["kunden_id"], {})
    return {"ok": True}


class EntscheidIn(BaseModel):
    status: str = Field(pattern="^(veroeffentlicht|abgelehnt|zugestimmt)$")


@admin.get("")
def liste(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("""SELECT s.id, s.kunden_id, k.firma, k.ansprechpartner, s.text, s.anzeige, s.status, s.einwilligung_am, s.widerrufen_am, u.punkte
                       FROM kundenstimmen s JOIN kunden k ON k.id=s.kunden_id LEFT JOIN kunden_umfragen u ON u.id=s.umfrage_id ORDER BY s.einwilligung_am DESC LIMIT 200""")
        stimmen = cur.fetchall()
        return {"aktiv": aktiv(cur), "stimmen": stimmen}


class SchalterIn(BaseModel):
    aktiv: bool


@admin.put("/einstellung")
def schalter(data: SchalterIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "kundenstimmen", {"aktiv": data.aktiv})
        audit(cur, user, "einstellung_kundenstimmen", None, {"aktiv": data.aktiv})
    return {"ok": True}


@admin.put("/{sid}")
def entscheiden(sid: str, data: EntscheidIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("""UPDATE kundenstimmen SET status=%s, entschieden_am=now(), entschieden_von=%s WHERE id::text=%s AND status <> 'widerrufen' RETURNING id""", (data.status, user.get("email"), sid))
        if not cur.fetchone():
            raise HTTPException(404, "Nicht gefunden (oder schon widerrufen).")
        audit(cur, user, "kundenstimme_" + data.status, None, {})
    return {"ok": True}


@public.get("/kundenstimmen")
def oeffentlich():
    """Nur freigegebene Texte, nur wenn eingeschaltet. Name nur so, wie der Kunde es gewählt hat."""
    with tx("system") as cur:
        if not aktiv(cur):
            return {"stimmen": []}
        cur.execute("""SELECT s.text, s.anzeige, k.firma, k.ansprechpartner FROM kundenstimmen s JOIN kunden k ON k.id=s.kunden_id
                       WHERE s.status='veroeffentlicht' AND s.text IS NOT NULL ORDER BY s.einwilligung_am DESC LIMIT 50""")
        rows = cur.fetchall()
    def wer(r):
        if r["anzeige"] == "anonym":
            return "Kunde von Markentrix"
        if r["anzeige"] == "name_firma" and (r["ansprechpartner"] or "").strip():
            return f'{r["ansprechpartner"].strip()}, {r["firma"]}'
        return r["firma"]
    return {"stimmen": [{"text": r["text"], "wer": wer(r)} for r in rows]}
