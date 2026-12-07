"""Monatsabschluss für Provisionen: prüfen, Auffälliges erkennen, freigeben, Auszahlungsliste ausgeben.
Das Portal überweist nichts. Die Auszahlung bleibt bei dir; „Ausgezahlt“ setzt du erst, wenn du selbst überwiesen hast."""
import csv
import io
import re
from statistics import median

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from .db import tx
from .security import audit, require_admin

admin = APIRouter(prefix="/api/admin/vertrieb/abschluss")
MONAT = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
HOCH_FAKTOR = 2.5   # „ungewöhnlich hoch“: mehr als das 2,5-fache des Vormonats


def _monat(m: str) -> str:
    if not MONAT.match(m or ""):
        raise HTTPException(400, "Monat bitte als JJJJ-MM angeben.")
    return m + "-01"


def _vormonat(m: str) -> str:
    j, mo = int(m[:4]), int(m[5:7])
    return f"{j - 1}-12-01" if mo == 1 else f"{j}-{mo - 1:02d}-01"


def _daten(cur, monat: str) -> dict:
    cur.execute("""SELECT v.id, v.name, v.iban_hinterlegt, v.vertrag_erforderlich,
              coalesce(sum(p.betrag_cent),0)::bigint AS summe,
              count(*) AS anzahl,
              coalesce(sum(p.betrag_cent) FILTER (WHERE p.status='berechnet'),0)::bigint AS berechnet,
              coalesce(sum(p.betrag_cent) FILTER (WHERE p.status='freigegeben'),0)::bigint AS freigegeben,
              coalesce(sum(p.betrag_cent) FILTER (WHERE p.status='ausgezahlt'),0)::bigint AS ausgezahlt,
              count(*) FILTER (WHERE p.betrag_cent < 0) AS rueckbuchungen
            FROM provisionen p JOIN vertriebspartner v ON v.id=p.vertriebspartner_id
            WHERE p.monat=%s::date AND p.status <> 'storniert' GROUP BY v.id ORDER BY v.name""", (monat,))
    zeilen = cur.fetchall()
    cur.execute("SELECT vertriebspartner_id AS pid, coalesce(sum(betrag_cent),0)::bigint AS s FROM provisionen WHERE monat=%s::date AND status <> 'storniert' GROUP BY 1", (_vormonat(monat[:7]),))
    vor = {r["pid"]: int(r["s"]) for r in cur.fetchall()}
    mittel = median([z["summe"] for z in zeilen]) if len(zeilen) >= 3 else None
    out = []
    for z in zeilen:
        hinweise = []
        if not z["vertrag_erforderlich"]:
            hinweise.append("Praktikant/Test: Provision bewusst prüfen")
        if not z["iban_hinterlegt"]:
            hinweise.append("Keine Bankverbindung hinterlegt")
        v = vor.get(z["id"], 0)
        if v > 0 and z["summe"] > v * HOCH_FAKTOR:
            hinweise.append(f"Ungewöhnlich hoch (Vormonat {v / 100:.2f} €)".replace(".", ","))
        elif mittel and mittel > 0 and z["summe"] > mittel * 3:
            hinweise.append("Deutlich über dem Team-Durchschnitt")
        if z["summe"] < 0 or z["rueckbuchungen"]:
            hinweise.append("Enthält Rückbuchungen")
        out.append({"id": z["id"], "name": z["name"], "summe_cent": int(z["summe"]), "anzahl": z["anzahl"], "berechnet_cent": int(z["berechnet"]), "freigegeben_cent": int(z["freigegeben"]),
                    "ausgezahlt_cent": int(z["ausgezahlt"]), "iban_hinterlegt": z["iban_hinterlegt"], "praktikant": not z["vertrag_erforderlich"], "hinweise": hinweise})
    return {"monat": monat[:7], "partner": out, "summe_cent": sum(x["summe_cent"] for x in out), "berechnet_cent": sum(x["berechnet_cent"] for x in out),
            "freigegeben_cent": sum(x["freigegeben_cent"] for x in out), "ausgezahlt_cent": sum(x["ausgezahlt_cent"] for x in out), "auffaellig": sum(1 for x in out if x["hinweise"])}


@admin.get("")
def uebersicht(monat: str, user: dict = Depends(require_admin)):
    m = _monat(monat)
    with tx("admin") as cur:
        return _daten(cur, m)


class FreigabeIn(BaseModel):
    monat: str
    ausnahmen: list[str] = Field(default_factory=list, max_length=200)   # Vertriebler, die noch nicht freigegeben werden
    bestaetigt: bool = False


@admin.post("/freigeben")
def freigeben(d: FreigabeIn, user: dict = Depends(require_admin)):
    if not d.bestaetigt:
        raise HTTPException(400, "Bitte bestätige die Freigabe.")
    m = _monat(d.monat)
    with tx("admin") as cur:
        cur.execute("""UPDATE provisionen SET status='freigegeben' WHERE monat=%s::date AND status='berechnet' AND NOT (vertriebspartner_id::text = ANY(%s))""", (m, d.ausnahmen))
        n = cur.rowcount
        audit(cur, user, "provisionen_monat_freigegeben", None, {"monat": d.monat, "anzahl": n, "ausnahmen": len(d.ausnahmen)})
    return {"freigegeben": n}


class AuszahlungIn(BaseModel):
    monat: str
    bestaetigt: bool = False


@admin.post("/ausgezahlt")
def ausgezahlt(d: AuszahlungIn, user: dict = Depends(require_admin)):
    """Nur Buchführung: du bestätigst, dass du die freigegebenen Beträge selbst überwiesen hast."""
    if not d.bestaetigt:
        raise HTTPException(400, "Bitte bestätige, dass du selbst überwiesen hast.")
    m = _monat(d.monat)
    with tx("admin") as cur:
        cur.execute("UPDATE provisionen SET status='ausgezahlt' WHERE monat=%s::date AND status='freigegeben'", (m,))
        n = cur.rowcount
        audit(cur, user, "provisionen_monat_ausgezahlt", None, {"monat": d.monat, "anzahl": n})
    return {"ausgezahlt": n}


@admin.get("/auszahlungsliste.csv")
def liste_csv(monat: str, user: dict = Depends(require_admin)):
    m = _monat(monat)
    with tx("admin") as cur:
        dat = _daten(cur, m)
        audit(cur, user, "provisionen_auszahlungsliste", None, {"monat": monat})
    eur = lambda c: f"{c / 100:.2f}".replace(".", ",")
    puffer = io.StringIO()
    w = csv.writer(puffer, delimiter=";")
    w.writerow(["Vertriebler", "Betrag in EUR (freigegeben)", "Anzahl Positionen", "Bankverbindung hinterlegt", "Verwendungszweck", "Hinweise"])
    for p in dat["partner"]:
        if p["freigegeben_cent"] > 0:
            w.writerow([p["name"], eur(p["freigegeben_cent"]), p["anzahl"], "ja" if p["iban_hinterlegt"] else "NEIN", "Provision " + monat, "; ".join(p["hinweise"])])
    w.writerow(["Summe", eur(dat["freigegeben_cent"]), "", "", "", ""])
    return Response("﻿" + puffer.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="auszahlungsliste-{monat}.csv"'})
