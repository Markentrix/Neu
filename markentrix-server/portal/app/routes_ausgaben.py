"""Ausgaben und Eingangsbelege: Lieferantenrechnungen erfassen (auch per Foto/PDF mit KI-Auslesung), Beleg-Datei aufbewahren, Monatsergebnis."""
import base64
import re
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from psycopg import errors

from . import einstellungen, erechnung_lesen, ki
from .db import tx
from .security import audit, rate_limit, require_admin

router = APIRouter(prefix="/api/admin")
MAGIE = {"image/jpeg": b"\xff\xd8\xff", "image/png": b"\x89PNG", "image/webp": b"RIFF", "application/pdf": b"%PDF", "application/xml": b"<"}
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
KATEGORIEN = ki.KATEGORIEN


class DateiIn(BaseModel):
    typ: str = Field(pattern="^(image/(jpeg|png|webp)|application/(pdf|xml))$")
    daten: str = Field(min_length=100, max_length=7_500_000)   # Base64, ca. 5 MB


def _bytes(d: DateiIn) -> bytes:
    try:
        roh = base64.b64decode(d.daten, validate=True)
    except ValueError:
        raise HTTPException(400, "Die Datei konnte nicht gelesen werden.")
    if not roh.startswith(MAGIE[d.typ]):
        raise HTTPException(400, "Das ist keine gültige Datei (JPEG, PNG, WebP oder PDF).")
    return roh


def _cent(text) -> int | None:
    t = str(text or "").strip().replace(",", ".")
    try:
        return round(float(t) * 100) if t else None
    except ValueError:
        return None


@router.post("/ausgaben/lesen")
def lesen(d: DateiIn, user: dict = Depends(require_admin)):
    """Liest einen Beleg mit der KI und liefert Vorschläge. Es wird nichts gespeichert: erst nach Prüfung durch das Büro."""
    rate_limit("belegbild:" + str(user["id"]), 100, 86400)
    roh = _bytes(d)
    e = erechnung_lesen.lesen(roh) if d.typ in ("application/pdf", "application/xml") else None
    if e:   # E-Rechnung: exakt aus dem XML, ohne KI
        return {**e, "quelle": "e-rechnung", "info": "Aus der E-Rechnung (XML) gelesen, nicht geschätzt. Bitte trotzdem kurz prüfen. Die Datei wird erst mit „Speichern“ aufbewahrt."}
    if d.typ == "application/xml":
        raise HTTPException(422, "Das ist keine lesbare E-Rechnung (XRechnung oder ZUGFeRD). Bitte eine PDF oder ein Foto wählen oder von Hand eintragen.")
    with tx("admin") as cur:
        cfg = einstellungen.lesen(cur, "ki")
    if not cfg.get("api_key"):
        raise HTTPException(400, "Das Lesen von Belegen ist noch nicht eingerichtet (Einstellungen → KI). Bitte von Hand eintragen.")
    try:
        f, ein, aus = ki.beleg_aus_bild(cfg["api_key"], cfg.get("modell") or ki.STANDARD_MODELL, d.typ, d.daten)
    except Exception as e:
        raise ki.fehler(e, user, "Der Beleg konnte gerade nicht gelesen werden. Bitte noch einmal versuchen oder von Hand eintragen.")
    with tx("admin") as cur:
        kosten = (ein * float(cfg.get("preis_ein_eur", 3.0)) + aus * float(cfg.get("preis_aus_eur", 15.0))) / 1_000_000 * 100
        cur.execute("INSERT INTO kosten_log (kunden_id, dienst, einheit, menge, kosten_cent) VALUES (NULL,'anthropic','tokens',%s,%s)", (ein + aus, round(kosten, 4)))
    hinweis = f.pop("hinweis", "")
    if not any(f.get(k) for k in ("lieferant", "datum", "brutto", "netto")):
        raise HTTPException(422, "Auf dem Beleg war nichts Lesbares zu erkennen. Bitte von Hand eintragen.")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", f["datum"]):
        f["datum"] = ""
    return {"felder": f, "hinweis": hinweis, "info": "Bitte alle Angaben prüfen. Die Datei wird erst mit „Speichern“ aufbewahrt."}


class AusgabeIn(BaseModel):
    datum: date
    lieferant: str = Field(min_length=1, max_length=200)
    bezeichnung: str = Field(default="", max_length=200)
    kategorie: str = Field(default="sonstiges")
    belegnummer: str = Field(default="", max_length=60)
    brutto_cent: int = Field(ge=0, le=100_000_000)
    ust_satz: float = Field(default=19)
    bezahlt_am: date | None = None
    kunden_id: str | None = None
    datei: DateiIn | None = None


def _rechnen(brutto: int, satz: float) -> tuple[int, int]:
    if satz not in (0, 7, 19):
        raise HTTPException(422, "Der Steuersatz muss 0, 7 oder 19 sein.")
    netto = round(brutto / (1 + satz / 100))
    return netto, brutto - netto


def _pruefen(d: AusgabeIn):
    if d.kategorie not in KATEGORIEN:
        raise HTTPException(422, "Unbekannte Kategorie.")
    if d.datum.year < 2000 or d.datum > date.today().replace(year=date.today().year + 1):
        raise HTTPException(422, "Das Datum ist nicht plausibel.")


@router.post("/ausgaben")
def anlegen(d: AusgabeIn, user: dict = Depends(require_admin)):
    _pruefen(d)
    netto, ust = _rechnen(d.brutto_cent, d.ust_satz)
    roh = _bytes(d.datei) if d.datei else None
    try:
        with tx("admin") as cur:
            if d.belegnummer.strip():
                cur.execute("SELECT 1 FROM ausgaben WHERE lower(lieferant)=lower(%s) AND belegnummer=%s", (d.lieferant.strip(), d.belegnummer.strip()))
                if cur.fetchone():
                    raise HTTPException(409, "Diese Rechnung (gleicher Lieferant, gleiche Belegnummer) ist schon erfasst.")
            cur.execute("""INSERT INTO ausgaben (datum, lieferant, bezeichnung, kategorie, belegnummer, netto_cent, ust_satz, ust_cent, brutto_cent, bezahlt_am, kunden_id, erfasst_von)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                        (d.datum, d.lieferant.strip(), d.bezeichnung.strip() or None, d.kategorie, d.belegnummer.strip() or None, netto, d.ust_satz, ust, d.brutto_cent, d.bezahlt_am, d.kunden_id or None, user["email"]))
            aid = cur.fetchone()["id"]
            if roh is not None and d.datei:
                cur.execute("INSERT INTO ausgaben_dateien (ausgabe_id, typ, daten) VALUES (%s,%s,%s)", (aid, d.datei.typ, roh))
            audit(cur, user, "ausgabe_erfasst", d.kunden_id or None, {"lieferant": d.lieferant, "brutto_cent": d.brutto_cent})
    except errors.ForeignKeyViolation:
        raise HTTPException(404, "Kunde nicht gefunden.")
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Kunde nicht gefunden.")
    return {"id": str(aid)}


def _jahr(jahr):
    j = jahr or date.today().year
    if not 2000 <= j <= 2100:
        raise HTTPException(400, "Bitte ein Jahr zwischen 2000 und 2100 angeben.")
    return j


@router.get("/ausgaben")
def liste(jahr: int | None = None, monat: int | None = None, user: dict = Depends(require_admin)):
    j = _jahr(jahr)
    if monat and not 1 <= monat <= 12:
        raise HTTPException(400, "Der Monat muss zwischen 1 und 12 liegen.")
    with tx("admin") as cur:
        cur.execute("""SELECT a.id, a.datum, a.lieferant, a.bezeichnung, a.kategorie, a.belegnummer, a.netto_cent, a.ust_satz, a.ust_cent, a.brutto_cent, a.bezahlt_am, a.kunden_id, k.firma AS kunde,
                              EXISTS (SELECT 1 FROM ausgaben_dateien f WHERE f.ausgabe_id=a.id) AS hat_datei
                       FROM ausgaben a LEFT JOIN kunden k ON k.id=a.kunden_id WHERE extract(year FROM a.datum)=%s""" + (" AND extract(month FROM a.datum)=%s" if monat else "") + " ORDER BY a.datum DESC, a.erfasst_am DESC LIMIT 1000",
                    (j, monat) if monat else (j,))
        zeilen = cur.fetchall()
    return {"jahr": j, "ausgaben": zeilen, "summe": {"netto_cent": sum(z["netto_cent"] for z in zeilen), "ust_cent": sum(z["ust_cent"] for z in zeilen), "brutto_cent": sum(z["brutto_cent"] for z in zeilen), "anzahl": len(zeilen)}}


@router.delete("/ausgaben/{aid}")
def loeschen(aid: str, user: dict = Depends(require_admin)):
    try:
        with tx("admin") as cur:
            cur.execute("DELETE FROM ausgaben WHERE id=%s RETURNING lieferant, brutto_cent, kunden_id", (aid,))
            r = cur.fetchone()
            if not r:
                raise HTTPException(404, "Ausgabe nicht gefunden.")
            audit(cur, user, "ausgabe_geloescht", r["kunden_id"], {"lieferant": r["lieferant"], "brutto_cent": r["brutto_cent"]})
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Ausgabe nicht gefunden.")
    return {"ok": True}


@router.get("/ausgaben/{aid}/datei")
def datei(aid: str, user: dict = Depends(require_admin)):
    try:
        with tx("admin") as cur:
            cur.execute("SELECT typ, daten FROM ausgaben_dateien WHERE ausgabe_id=%s", (aid,))
            r = cur.fetchone()
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Beleg nicht gefunden.")
    if not r:
        raise HTTPException(404, "Zu dieser Ausgabe wurde keine Datei hinterlegt.")
    return Response(bytes(r["daten"]), media_type=r["typ"], headers={"Content-Disposition": "attachment" if r["typ"] == "application/xml" else "inline", "X-Content-Type-Options": "nosniff"})


@router.get("/ausgaben-ergebnis")
def ergebnis(jahr: int | None = None, user: dict = Depends(require_admin)):
    """Einnahmen (ausgestellte Rechnungen, netto, Stornos mindern) gegen Ausgaben (netto) je Monat. Kein Steuerbescheid: eine Übersicht für dich und den Steuerberater."""
    j = _jahr(jahr)
    with tx("admin") as cur:
        cur.execute("SELECT extract(month FROM datum)::int AS m, sum(netto_cent)::bigint AS n FROM belege WHERE art='rechnung' AND nummer IS NOT NULL AND status<>'entwurf' AND extract(year FROM datum)=%s GROUP BY 1", (j,))
        ein = {r["m"]: r["n"] for r in cur.fetchall()}
        cur.execute("SELECT extract(month FROM datum)::int AS m, sum(netto_cent)::bigint AS n FROM ausgaben WHERE extract(year FROM datum)=%s GROUP BY 1", (j,))
        aus = {r["m"]: r["n"] for r in cur.fetchall()}
        cur.execute("SELECT kategorie, sum(netto_cent)::bigint AS n FROM ausgaben WHERE extract(year FROM datum)=%s GROUP BY 1 ORDER BY 2 DESC", (j,))
        kat = cur.fetchall()
    monate = [{"monat": m, "name": MONATE[m - 1], "einnahmen_cent": int(ein.get(m, 0)), "ausgaben_cent": int(aus.get(m, 0)), "ergebnis_cent": int(ein.get(m, 0)) - int(aus.get(m, 0))} for m in range(1, 13)]
    summe = {k: sum(x[k] for x in monate) for k in ("einnahmen_cent", "ausgaben_cent", "ergebnis_cent")}
    return {"jahr": j, "monate": monate, "summe": summe, "kategorien": [{"kategorie": r["kategorie"], "netto_cent": int(r["n"])} for r in kat]}
