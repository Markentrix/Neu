"""Vertriebler als Handelsvertreter: Steuer- und Gewerbedaten, Rechnung (PDF) zur freigegebenen Provisionsabrechnung hochladen, Prüfung durch den Admin.
Das Portal zahlt nichts aus. Die Hinweis-Einstellung „Rechnung erforderlich“ (Standard aus) zeigt nur an, wo noch eine Rechnung fehlt.
Ob die Angaben vollständig sind, Umsatzsteuer anfällt oder ein Gutschriftverfahren sinnvoll ist, klärt der Steuerberater (docs/ANWALT-CHECKLISTE.md)."""
import base64
import re
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from . import einstellungen
from .db import tx
from .security import audit, rate_limit, require_admin, require_vertrieb

vertrieb = APIRouter(prefix="/api/vertrieb")
admin = APIRouter(prefix="/api/admin/vertrieb")
MAX_BYTES = 5 * 1024 * 1024
UST_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{2,12}$")


def _monat(s: str) -> date:
    try:
        return date.fromisoformat(s[:7] + "-01")
    except ValueError:
        raise HTTPException(400, "Ungültiger Monat.") from None


def pflicht(cur) -> bool:
    return bool((einstellungen.lesen(cur, "vertrieb_rechnung") or {}).get("pflicht"))


class SteuerIn(BaseModel):
    anschrift: str = Field(min_length=5, max_length=300)
    gewerbe_angemeldet: bool
    kleinunternehmer: bool
    steuer_nr: str | None = Field(default=None, max_length=40)
    ust_id: str | None = Field(default=None, max_length=20)


def _steuer_lesen(cur, pid) -> dict:
    cur.execute("SELECT name, anschrift, gewerbe_angemeldet, kleinunternehmer, steuer_nr, ust_id, steuerdaten_am FROM vertriebspartner WHERE id=%s", (pid,))
    return cur.fetchone() or {}


def _speichern(cur, pid, d: SteuerIn):
    ust = (d.ust_id or "").replace(" ", "").upper() or None
    if ust and not UST_RE.match(ust):
        raise HTTPException(400, "Die USt-IdNr. sieht nicht richtig aus (z. B. DE123456789).")
    if not d.kleinunternehmer and not (d.steuer_nr or ust):
        raise HTTPException(400, "Ohne Kleinunternehmer-Regelung brauchen wir die Steuernummer oder die USt-IdNr.")
    cur.execute("""UPDATE vertriebspartner SET anschrift=%s, gewerbe_angemeldet=%s, kleinunternehmer=%s, steuer_nr=%s, ust_id=%s, steuerdaten_am=now() WHERE id=%s""",
                (d.anschrift.strip(), d.gewerbe_angemeldet, d.kleinunternehmer, (d.steuer_nr or "").strip() or None, ust, pid))


@vertrieb.get("/steuerdaten")
def steuer_lesen(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        return {**_steuer_lesen(cur, user["vertriebspartner_id"]), "pflicht": pflicht(cur)}


@vertrieb.put("/steuerdaten")
def steuer_speichern(d: SteuerIn, user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        _speichern(cur, user["vertriebspartner_id"], d)
        audit(cur, user, "partner_steuerdaten", None, {"vertriebspartner": str(user["vertriebspartner_id"])})
    return {"ok": True}


@vertrieb.get("/rechnungen")
def meine_rechnungen(user: dict = Depends(require_vertrieb)):
    """Freigegebene Abrechnungsmonate mit den dazu eingereichten Rechnungen."""
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        cur.execute("SELECT monat, summe_cent FROM abrechnung_freigaben WHERE vertriebspartner_id=%s ORDER BY monat DESC", (pid,))
        monate = cur.fetchall()
        cur.execute("SELECT id, monat, nummer, betrag_cent, datei_name, status, grund, eingereicht_am FROM partner_rechnungen WHERE vertriebspartner_id=%s ORDER BY eingereicht_am DESC", (pid,))
        rechnungen = cur.fetchall()
        return {"monate": monate, "rechnungen": rechnungen, "pflicht": pflicht(cur), "steuerdaten_da": bool(_steuer_lesen(cur, pid).get("steuerdaten_am"))}


class RechnungIn(BaseModel):
    monat: str
    nummer: str = Field(min_length=1, max_length=60)
    betrag_cent: int = Field(ge=0, le=100_000_000)
    datei_name: str = Field(min_length=1, max_length=150)
    datei_b64: str = Field(min_length=20, max_length=8_000_000)


@vertrieb.post("/rechnungen")
def rechnung_einreichen(d: RechnungIn, user: dict = Depends(require_vertrieb)):
    rate_limit("partnerrechnung:" + str(user["vertriebspartner_id"]), 20, 3600)
    pid, m = user["vertriebspartner_id"], _monat(d.monat)
    try:
        roh = base64.b64decode(d.datei_b64, validate=True)
    except Exception:  # noqa: BLE001
        raise HTTPException(400, "Die Datei konnte nicht gelesen werden.") from None
    if len(roh) > MAX_BYTES:
        raise HTTPException(400, "Die Datei ist zu groß (höchstens 5 MB).")
    if not roh.startswith(b"%PDF"):
        raise HTTPException(400, "Bitte die Rechnung als PDF hochladen.")
    name = re.sub(r"[^\w.\- ]", "_", d.datei_name)[:150]
    with tx("system") as cur:
        cur.execute("SELECT summe_cent FROM abrechnung_freigaben WHERE vertriebspartner_id=%s AND monat=%s", (pid, m))
        if not cur.fetchone():
            raise HTTPException(400, "Zu diesem Monat gibt es noch keine freigegebene Abrechnung.")
        if not _steuer_lesen(cur, pid).get("steuerdaten_am"):
            raise HTTPException(400, "Bitte zuerst deine Steuer- und Gewerbedaten ausfüllen.")
        cur.execute("""INSERT INTO partner_rechnungen (vertriebspartner_id, monat, nummer, betrag_cent, datei, datei_name) VALUES (%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (vertriebspartner_id, monat, nummer) DO NOTHING RETURNING id""", (pid, m, d.nummer.strip(), d.betrag_cent, roh, name))
        r = cur.fetchone()
        if not r:
            raise HTTPException(400, "Diese Rechnungsnummer hast du für den Monat schon eingereicht.")
        audit(cur, user, "partner_rechnung_eingereicht", None, {"monat": str(m), "betrag_cent": d.betrag_cent})
    return {"ok": True, "id": r["id"]}


@vertrieb.get("/rechnungen/{rid}/datei")
def meine_datei(rid: str, user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        cur.execute("SELECT datei, datei_name FROM partner_rechnungen WHERE id=%s AND vertriebspartner_id=%s", (rid, user["vertriebspartner_id"]))
        r = cur.fetchone()
    if not r:
        raise HTTPException(404, "Nicht gefunden.")
    return Response(bytes(r["datei"]), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{r["datei_name"]}"'})


# ------------------------------------------------------------------ Admin

@admin.get("/partner/{pid}/steuer-rechnungen")
def admin_lesen(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("SELECT monat, summe_cent FROM abrechnung_freigaben WHERE vertriebspartner_id=%s ORDER BY monat DESC", (pid,))
        monate = cur.fetchall()
        cur.execute("SELECT id, monat, nummer, betrag_cent, datei_name, status, grund, eingereicht_am, geprueft_am, bezahlt_am FROM partner_rechnungen WHERE vertriebspartner_id=%s ORDER BY eingereicht_am DESC", (pid,))
        rechnungen = cur.fetchall()
        return {"steuer": _steuer_lesen(cur, pid), "monate": monate, "rechnungen": rechnungen, "pflicht": pflicht(cur)}


class AdminSteuerIn(SteuerIn):
    pass


@admin.put("/partner/{pid}/steuerdaten")
def admin_steuer(pid: str, d: AdminSteuerIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        _speichern(cur, pid, d)
        audit(cur, user, "partner_steuerdaten", None, {"vertriebspartner": pid})
    return {"ok": True}


class PruefIn(BaseModel):
    status: str
    grund: str | None = Field(default=None, max_length=500)


@admin.patch("/partner-rechnungen/{rid}")
def admin_pruefen(rid: str, d: PruefIn, user: dict = Depends(require_admin)):
    if d.status not in ("eingereicht", "geprueft", "abgelehnt", "bezahlt"):
        raise HTTPException(400, "Unbekannter Status.")
    if d.status == "abgelehnt" and not (d.grund or "").strip():
        raise HTTPException(400, "Bitte einen Grund angeben, damit der Vertriebler weiß, was zu ändern ist.")
    with tx("admin") as cur:
        cur.execute("""UPDATE partner_rechnungen SET status=%s, grund=%s, geprueft_am=CASE WHEN %s='eingereicht' THEN NULL ELSE coalesce(geprueft_am, now()) END,
                       bezahlt_am=CASE WHEN %s='bezahlt' THEN now() ELSE NULL END WHERE id=%s RETURNING vertriebspartner_id""", (d.status, (d.grund or "").strip() or None, d.status, d.status, rid))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Nicht gefunden.")
        audit(cur, user, "partner_rechnung_" + d.status, None, {"vertriebspartner": str(r["vertriebspartner_id"])})
    return {"ok": True}


@admin.get("/partner-rechnungen/{rid}/datei")
def admin_datei(rid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("SELECT datei, datei_name FROM partner_rechnungen WHERE id=%s", (rid,))
        r = cur.fetchone()
    if not r:
        raise HTTPException(404, "Nicht gefunden.")
    return Response(bytes(r["datei"]), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{r["datei_name"]}"'})


class EinstIn(BaseModel):
    pflicht: bool = False


@admin.get("/rechnung-einstellung")
def einst_lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return {"pflicht": pflicht(cur)}


@admin.put("/rechnung-einstellung")
def einst_speichern(d: EinstIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "vertrieb_rechnung", {"pflicht": d.pflicht})
        audit(cur, user, "vertrieb_rechnung_einstellung", None, {"pflicht": d.pflicht})
    return {"ok": True}
