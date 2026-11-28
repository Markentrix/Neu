"""Abläufe starten und verfolgen: Neukunde, Kündigung, Monatsabschluss. Jeder Schritt wird eine Aufgabe mit Frist."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from psycopg import errors
from pydantic import BaseModel, Field

from .ablaeufe import ABLAEUFE, schluessel
from .db import tx
from .routes_zusammenarbeit import werktage_ab
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin")


def starten(cur, code: str, ref: str, kunden_id, zustaendig, start: date | None = None) -> int:
    """Legt die Schritte als Aufgaben an (einmal je Ablauf und Bezug). Gibt die Zahl neuer Aufgaben zurück."""
    a, start, neu = ABLAEUFE[code], start or date.today(), 0
    for key, titel, tage in a["schritte"]:
        cur.execute("""INSERT INTO aufgaben (kunden_id, titel, zustaendig, faellig_am, quelle, auto_schluessel) VALUES (%s,%s,%s,%s,'auto',%s) ON CONFLICT (auto_schluessel) DO NOTHING""",
                    (kunden_id, f"{a['name']}: {titel}", zustaendig, werktage_ab(start, tage), schluessel(code, ref, key)))
        neu += cur.rowcount
    return neu


@router.get("/ablaeufe")
def liste(user: dict = Depends(require_admin)):
    return [{"code": c, "name": a["name"], "kunde": a["kunde"], "beschreibung": a["beschreibung"], "schritte": [{"key": k, "titel": t, "tage": d} for k, t, d in a["schritte"]]} for c, a in ABLAEUFE.items()]


class StartIn(BaseModel):
    code: str = Field(max_length=30)


@router.post("/kunden/{kid}/ablauf")
def kunde_starten(kid: str, data: StartIn, user: dict = Depends(require_admin)):
    a = ABLAEUFE.get(data.code)
    if not a or not a["kunde"]:
        raise HTTPException(400, "Diesen Ablauf gibt es für Kunden nicht.")
    with tx("admin") as cur:
        try:
            cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Kunde nicht gefunden.")
        if not cur.fetchone():
            raise HTTPException(404, "Kunde nicht gefunden.")
        neu = starten(cur, data.code, kid, kid, user["email"])
        if not neu:
            raise HTTPException(409, "Dieser Ablauf läuft bei diesem Kunden schon.")
        audit(cur, user, "ablauf_gestartet", kid, {"code": data.code})
    return {"ok": True, "aufgaben": neu}


class MonatIn(BaseModel):
    monat: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


@router.post("/ablauf-monat")
def monat_starten(data: MonatIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        neu = starten(cur, "monatsabschluss", data.monat, None, user["email"])
        if not neu:
            raise HTTPException(409, "Der Monatsabschluss für diesen Monat läuft schon.")
        audit(cur, user, "ablauf_gestartet", None, {"code": "monatsabschluss", "monat": data.monat})
    return {"ok": True, "aufgaben": neu}


def _fortschritt(cur, wo: str, params: tuple) -> list[dict]:
    cur.execute(f"SELECT id, titel, faellig_am, status, auto_schluessel FROM aufgaben WHERE auto_schluessel LIKE 'ablauf:%%' AND {wo} ORDER BY faellig_am, erstellt_am", params)
    out: dict = {}
    for r in cur.fetchall():
        _, code, ref, key = r["auto_schluessel"].split(":", 3)
        if code not in ABLAEUFE:
            continue
        g = out.setdefault((code, ref), {"code": code, "ref": ref, "name": ABLAEUFE[code]["name"], "schritte": []})
        g["schritte"].append({"id": str(r["id"]), "titel": r["titel"].split(": ", 1)[-1], "faellig_am": r["faellig_am"], "erledigt": r["status"] == "erledigt"})
    for g in out.values():
        g["erledigt"] = sum(1 for s in g["schritte"] if s["erledigt"]); g["gesamt"] = len(g["schritte"])
    return list(out.values())


@router.get("/kunden/{kid}/ablaeufe")
def kunde_fortschritt(kid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        try:
            cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Kunde nicht gefunden.")
        if not cur.fetchone():
            raise HTTPException(404, "Kunde nicht gefunden.")
        laufend = _fortschritt(cur, "kunden_id = %s", (kid,))
    return {"laufend": laufend, "verfuegbar": [{"code": c, "name": a["name"], "beschreibung": a["beschreibung"]} for c, a in ABLAEUFE.items() if a["kunde"] and not any(x["code"] == c for x in laufend)]}


@router.get("/ablaeufe-offen")
def offen(user: dict = Depends(require_admin)):
    """Alle laufenden Abläufe (auch ohne Kunde, z. B. Monatsabschluss) mit Fortschritt, unfertige zuerst."""
    with tx("admin") as cur:
        alle = _fortschritt(cur, "true", ())
    alle = [x for x in alle if x["erledigt"] < x["gesamt"]]
    return {"laufend": alle}


def monatsabschluss_job() -> bool:
    """Am 1. des Monats den Abschluss des Vormonats als Aufgabenliste anlegen (nur interne Aufgaben, es wird nichts verschickt)."""
    heute = date.today()
    vor = date(heute.year - 1, 12, 1) if heute.month == 1 else date(heute.year, heute.month - 1, 1)
    with tx("system") as cur:
        return starten(cur, "monatsabschluss", vor.strftime("%Y-%m"), None, None, heute) > 0


