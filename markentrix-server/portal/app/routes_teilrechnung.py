"""Anzahlungs-, Teil- und Schlussrechnung zu Angeboten sowie Teilzahlungen zu Rechnungen (Admin)."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import angebotsstart, geldblick, teilrechnung, zahlungen
from .db import tx
from .routes_belege import _laden
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin")


@router.get("/belege/{bid}/abrechnung")
def abrechnung(bid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        b = _laden(cur, bid)
        if b["art"] != "angebot":
            raise HTTPException(400, "Das ist kein Angebot.")
        return {"angenommen": b["status"] == "angenommen", **teilrechnung.uebersicht(cur, b)}


class TeilIn(BaseModel):
    art: str = Field(pattern="^(anzahlung|teil|schluss)$")
    prozent: float | None = Field(default=None, gt=0, le=100)
    betrag_cent: int | None = Field(default=None, gt=0, le=100_000_000)
    text: str = Field(default="", max_length=300)


@router.post("/belege/{bid}/teilrechnung")
def teilrechnung_anlegen(bid: str, data: TeilIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        b = _laden(cur, bid)
        rid = teilrechnung.entwurf(cur, b, data.art, data.prozent, data.betrag_cent, data.text)
        audit(cur, user, "teilrechnung_entwurf", b["kunden_id"], {"angebot": b["nummer"], "art": data.art})
    return {"id": rid}


class ZahlungIn(BaseModel):
    betrag_cent: int = Field(gt=0, le=100_000_000)
    datum: date | None = None
    notiz: str = Field(default="", max_length=300)


@router.get("/belege/{bid}/zahlungen")
def zahlungen_liste(bid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        b = _laden(cur, bid)
        cur.execute("SELECT id, betrag_cent, datum, quelle, notiz FROM beleg_zahlungen WHERE beleg_id=%s ORDER BY datum, erstellt_am", (bid,))
        liste = cur.fetchall()
    s = sum(z["betrag_cent"] for z in liste)
    return {"zahlungen": liste, "bezahlt_cent": s, "offen_cent": max(0, b["brutto_cent"] - s), "brutto_cent": b["brutto_cent"]}


@router.post("/belege/{bid}/zahlungen")
def zahlung_eintragen(bid: str, data: ZahlungIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        b = _laden(cur, bid)
        r = zahlungen.buche(cur, b, data.betrag_cent, data.datum, "manuell", data.notiz)
        audit(cur, user, "rechnung_zahlung", b["kunden_id"], {"nummer": b["nummer"], "betrag_cent": data.betrag_cent})
    return r


@router.delete("/belege/{bid}/zahlungen/{zid}")
def zahlung_loeschen(bid: str, zid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        b = _laden(cur, bid)
        if b["art"] != "rechnung" or b["status"] == "storniert":
            raise HTTPException(400, "Bei dieser Rechnung lässt sich keine Zahlung zurücknehmen.")
        try:
            cur.execute("DELETE FROM beleg_zahlungen WHERE id=%s AND beleg_id=%s RETURNING betrag_cent", (zid, bid))
        except Exception:
            raise HTTPException(404, "Zahlung nicht gefunden.")
        z = cur.fetchone()
        if not z:
            raise HTTPException(404, "Zahlung nicht gefunden.")
        r = zahlungen.neu_berechnen(cur, bid)
        audit(cur, user, "rechnung_zahlung_entfernt", b["kunden_id"], {"nummer": b["nummer"], "betrag_cent": z["betrag_cent"]})
    return r


class StartPlanIn(BaseModel):
    titel: str = Field(default="Wartung und Betreuung", max_length=200)
    intervall_monate: int = Field(default=1)
    beginn: date
    laufzeit_monate: int | None = Field(default=None, ge=1, le=60)
    verlaengerung: bool = False


class StartAufgabeIn(BaseModel):
    titel: str = Field(min_length=1, max_length=200)
    faellig_am: date | None = None


class StartIn(BaseModel):
    anzahlung_prozent: float | None = Field(default=None, gt=0, le=100)
    plan: StartPlanIn | None = None
    aufgaben: list[StartAufgabeIn] = Field(default_factory=list, max_length=5)


@router.get("/belege/{bid}/start")
def start_vorschau(bid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        b = _laden(cur, bid)
        if b["art"] != "angebot":
            raise HTTPException(400, "Das ist kein Angebot.")
        return angebotsstart.vorschau(cur, b)


@router.post("/belege/{bid}/start")
def start(bid: str, data: StartIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        b = _laden(cur, bid)
        r = angebotsstart.starten(cur, b, user["email"], data.anzahlung_prozent, data.plan.model_dump() if data.plan else None, [a.model_dump() for a in data.aufgaben])
        audit(cur, user, "angebot_start", b["kunden_id"], {"angebot": b["nummer"], "anzahlung": bool(r["anzahlung_id"]), "plan": bool(r["plan_id"]), "aufgaben": r["aufgaben"]})
    return r


@router.get("/geld-im-blick")
def geld_im_blick(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return geldblick.uebersicht(cur)
