"""Baustein „Aktuelles“: Kunden pflegen Meldungen mit Start- und Enddatum, die Website liest sie.

 - öffentlich (über die Domain der Website): GET /api/aktuelles (auch /api/aktuelles.json), immer ohne Zwischenspeicher
 - /api/kunde/aktuelles: Inhaber und Mitarbeiter pflegen die Meldungen (nur mit gebuchtem Modul „aktuelles“)
Ausgabe wie in der Anweisung: leere Felder fehlen, Datum JJJJ-MM-TT, datierte Meldungen vor dauerhaften, jeweils neueste zuerst.
Das Portal liefert nur Meldungen, die heute (Berlin) sichtbar sind; die Seite prüft zusätzlich selbst."""
import re
import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .db import tx
from .routes_siteapi import _lade
from .security import audit, client_ip, rate_limit, require_kunde, require_modul

public = APIRouter(prefix="/siteapi/api", include_in_schema=False)
kunde = APIRouter(prefix="/api/kunde/aktuelles")

MAX_MELDUNGEN = 100
# https-Adresse oder interne Seite („kontakt.html“, „/kontakt“, „#anmelden“); kein „javascript:“, keine fremden Protokolle
LINK = re.compile(r"^(https://[^\s<>\"']{4,290}|/?[A-Za-z0-9][A-Za-z0-9_\-./]{0,200}(\?[A-Za-z0-9_\-=&%.]{0,80})?(#[A-Za-z0-9_-]{1,60})?|#[A-Za-z0-9_-]{1,60})$")


def heute() -> date:
    return datetime.now(ZoneInfo("Europe/Berlin")).date()


def _gate(cur, user):
    require_modul(cur, user, "aktuelles")


def _sauber(t: str | None) -> str:
    """Nur Text: Steuerzeichen und Zeilenumbrüche werden zu Leerzeichen, HTML bleibt Text (die Seite gibt es per textContent aus)."""
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", t or "")).strip()


def _datum(v: str | None, feld: str) -> date | None:
    v = (v or "").strip()
    if not v:
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        raise HTTPException(422, f"{feld}: Bitte ein Datum im Format JJJJ-MM-TT angeben.")


def _status(r: dict, tag: date) -> str:
    if r["ab"] and r["ab"] > tag:
        return "geplant"
    if not r["dauerhaft"] and r["bis"] and r["bis"] < tag:
        return "abgelaufen"
    return "sichtbar"


# =============================================================== öffentlich
def _json(r: dict) -> dict:
    d = {"titel": r["titel"], "text": r["text"], "thema": r["thema"] or "Aktuell"}
    if r["datum"]:
        d["datum"] = r["datum"].isoformat()
    if r["ab"]:
        d["ab"] = r["ab"].isoformat()
    if r["bis"] and not r["dauerhaft"]:
        d["bis"] = r["bis"].isoformat()
    if r["link"]:
        d["link"] = r["link"]
        d["linktext"] = r["linktext"] or "Mehr erfahren"
    return d


def _feed(request: Request) -> JSONResponse:
    rate_limit("api-aktuelles:" + client_ip(request), 240, 60)
    z = _lade(request)
    tag = heute()
    with tx("system") as cur:
        cur.execute("SELECT 1 FROM kunden_module WHERE kunden_id=%s AND modul_code='aktuelles' AND aktiv", (z["kunden_id"],))
        if not cur.fetchone():
            return JSONResponse({"ok": False}, status_code=404, headers={"Cache-Control": "no-store"})
        cur.execute("""SELECT * FROM aktuelles WHERE kunden_id=%s AND (ab IS NULL OR ab <= %s) AND (dauerhaft OR bis IS NULL OR bis >= %s)""", (z["kunden_id"], tag, tag))
        zeilen = cur.fetchall()
    # datierte (mit Enddatum) zuerst, dauerhafte danach; jeweils die neueste zuerst
    def neu(r):
        return ((r["ab"] or r["erstellt_am"].astimezone(ZoneInfo("Europe/Berlin")).date()).toordinal(), r["erstellt_am"].timestamp())
    datiert = sorted([r for r in zeilen if r["bis"] and not r["dauerhaft"]], key=neu, reverse=True)
    dauer = sorted([r for r in zeilen if not (r["bis"] and not r["dauerhaft"])], key=neu, reverse=True)
    return JSONResponse({"meldungen": [_json(r) for r in datiert + dauer]}, headers={"Cache-Control": "no-cache"})


@public.get("/aktuelles")
def feed(request: Request):
    return _feed(request)


@public.get("/aktuelles.json", include_in_schema=False)
def feed_json(request: Request):
    return _feed(request)


# =============================================================== Kundenportal
class MeldungIn(BaseModel):
    titel: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=1000)
    thema: str = Field(default="", max_length=100)
    ab: str = Field(default="", max_length=10)
    bis: str = Field(default="", max_length=10)
    dauerhaft: bool = False
    datum: str = Field(default="", max_length=10)
    link: str = Field(default="", max_length=400)
    linktext: str = Field(default="", max_length=100)


def _pruefen(d: MeldungIn) -> dict:
    titel, text, thema = _sauber(d.titel), _sauber(d.text), _sauber(d.thema) or "Aktuell"
    if not titel or len(titel) > 60:
        raise HTTPException(422, "Der Titel ist Pflicht und darf höchstens 60 Zeichen haben.")
    if not text or len(text) > 220:
        raise HTTPException(422, "Der Text ist Pflicht und darf höchstens 220 Zeichen haben.")
    if len(thema) > 40:
        raise HTTPException(422, "Das Thema darf höchstens 40 Zeichen haben.")
    ab, bis, datum = _datum(d.ab, "Sichtbar ab"), _datum(d.bis, "Sichtbar bis"), _datum(d.datum, "Datum der Veranstaltung")
    if d.dauerhaft:
        bis = None
    if ab and bis and ab > bis:
        raise HTTPException(422, "„Sichtbar bis“ darf nicht vor „Sichtbar ab“ liegen.")
    link, linktext = d.link.strip(), _sauber(d.linktext)
    if link and not LINK.match(link):
        raise HTTPException(422, "Der Link muss eine https-Adresse oder eine Seite dieser Website sein, zum Beispiel kontakt.html.")
    if len(linktext) > 40:
        raise HTTPException(422, "Der Linktext darf höchstens 40 Zeichen haben.")
    if not link:
        linktext = ""
    return {"titel": titel, "text": text, "thema": thema, "ab": ab, "bis": bis, "dauerhaft": bool(d.dauerhaft), "datum": datum, "link": link or None, "linktext": linktext or None}


def _zeile(r: dict, tag: date) -> dict:
    return {"id": str(r["id"]), "titel": r["titel"], "text": r["text"], "thema": r["thema"], "ab": r["ab"].isoformat() if r["ab"] else "", "bis": r["bis"].isoformat() if r["bis"] else "",
            "dauerhaft": r["dauerhaft"], "datum": r["datum"].isoformat() if r["datum"] else "", "link": r["link"] or "", "linktext": r["linktext"] or "", "status": _status(r, tag)}


def _uuid(v: str) -> str:
    try:
        return str(uuid.UUID(str(v)))
    except ValueError:
        raise HTTPException(404, "Nicht gefunden.")


@kunde.get("")
def liste(user: dict = Depends(require_kunde)):
    tag = heute()
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("SELECT * FROM aktuelles ORDER BY (dauerhaft OR bis IS NULL), coalesce(ab, erstellt_am::date) DESC, erstellt_am DESC LIMIT %s", (MAX_MELDUNGEN + 50,))
        zeilen = [_zeile(r, tag) for r in cur.fetchall()]
    return {"meldungen": zeilen, "max": MAX_MELDUNGEN, "heute": tag.isoformat()}


@kunde.post("")
def neu(data: MeldungIn, user: dict = Depends(require_kunde)):
    w = _pruefen(data)
    kid = user["kunden_id"]
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("SELECT count(*) AS n FROM aktuelles")
        if cur.fetchone()["n"] >= MAX_MELDUNGEN:
            raise HTTPException(409, f"Es sind höchstens {MAX_MELDUNGEN} Meldungen möglich. Bitte alte Meldungen löschen.")
        cur.execute("""INSERT INTO aktuelles (kunden_id, titel, text, thema, ab, bis, dauerhaft, datum, link, linktext)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                    (kid, w["titel"], w["text"], w["thema"], w["ab"], w["bis"], w["dauerhaft"], w["datum"], w["link"], w["linktext"]))
        mid = str(cur.fetchone()["id"])
        audit(cur, user, "aktuelles_neu", kid, {"titel": w["titel"]})
    return {"ok": True, "id": mid}


@kunde.put("/{mid}")
def aendern(mid: str, data: MeldungIn, user: dict = Depends(require_kunde)):
    w = _pruefen(data)
    kid = user["kunden_id"]
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("""UPDATE aktuelles SET titel=%s, text=%s, thema=%s, ab=%s, bis=%s, dauerhaft=%s, datum=%s, link=%s, linktext=%s WHERE id=%s RETURNING id""",
                    (w["titel"], w["text"], w["thema"], w["ab"], w["bis"], w["dauerhaft"], w["datum"], w["link"], w["linktext"], _uuid(mid)))
        if not cur.fetchone():
            raise HTTPException(404, "Nicht gefunden.")
        audit(cur, user, "aktuelles_geaendert", kid, {"titel": w["titel"]})
    return {"ok": True}


@kunde.delete("/{mid}")
def weg(mid: str, user: dict = Depends(require_kunde)):
    kid = user["kunden_id"]
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("DELETE FROM aktuelles WHERE id=%s RETURNING titel", (_uuid(mid),))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Nicht gefunden.")
        audit(cur, user, "aktuelles_geloescht", kid, {"titel": r["titel"]})
    return {"ok": True}
