"""Anzahlungs-, Teil- und Schlussrechnung zu einem angenommenen Angebot. Es entstehen nur Entwürfe; ausgestellt und versendet wird wie bei jeder Rechnung.
Die Schlussrechnung führt das ganze Angebot auf und zieht die bereits berechneten Beträge netto ab, damit die Umsatzsteuer am Ende stimmt."""
import json
from decimal import Decimal

from fastapi import HTTPException

from . import belege, rechtstexte

ARTEN = {"anzahlung": "Anzahlungsrechnung", "teil": "Teilrechnung", "schluss": "Schlussrechnung"}


def _einmalig(angebot) -> list:
    return [p for p in angebot["positionen"] if not p.get("monatlich")]


def bisherige(cur, aid) -> list:
    cur.execute("""SELECT id, nummer, status, rechnungsart, netto_cent, brutto_cent, datum, betreff, bezahlt_cent FROM belege
                   WHERE angebot_id=%s AND art='rechnung' AND storno_von IS NULL AND status<>'storniert' AND rechnungsart IN ('anzahlung','teil','schluss')
                   ORDER BY erstellt_am""", (aid,))
    return cur.fetchall()


def uebersicht(cur, angebot) -> dict:
    f = rechtstexte.firma(cur)
    gesamt = belege.summen(_einmalig(angebot), f["mwst_satz"], f["kleinunternehmer"])["netto_cent"]
    liste = bisherige(cur, angebot["id"])
    teile = sum(x["netto_cent"] for x in liste if x["rechnungsart"] != "schluss")
    return {"angebot_netto_cent": gesamt, "abgerechnet_netto_cent": teile, "rest_netto_cent": max(0, gesamt - teile),
            "schluss_vorhanden": any(x["rechnungsart"] == "schluss" for x in liste),
            "rechnungen": [{**x, "art_name": ARTEN[x["rechnungsart"]]} for x in liste]}


def _pruefen(angebot):
    if angebot["art"] != "angebot" or angebot["status"] != "angenommen":
        raise HTTPException(400, "Teilrechnungen gibt es nur zu einem angenommenen Angebot. Bitte das Angebot zuerst als angenommen eintragen.")
    if not angebot["kunden_id"]:
        raise HTTPException(400, "Das Angebot gehört noch zu einem Lead. Bitte erst den Lead in einen Kunden umwandeln.")
    if not _einmalig(angebot):
        raise HTTPException(400, "Das Angebot enthält nur monatliche Positionen. Die laufende Betreuung läuft über den Wartungsvertrag.")


def entwurf(cur, angebot, art: str, prozent=None, betrag_cent=None, text: str = "") -> str:
    """Legt den Entwurf an und gibt seine ID zurück."""
    if art not in ARTEN:
        raise HTTPException(400, "Unbekannte Rechnungsart.")
    _pruefen(angebot)
    f = rechtstexte.firma(cur)
    u = uebersicht(cur, angebot)
    if u["schluss_vorhanden"]:
        raise HTTPException(400, "Zu diesem Angebot gibt es schon eine Schlussrechnung. Bitte erst stornieren, falls sie falsch ist.")
    einmalig = _einmalig(angebot)
    nr = angebot["nummer"] or "Angebot"
    if art == "schluss":
        vorher = [x for x in u["rechnungen"]]
        if not vorher:
            raise HTTPException(400, "Es gibt noch keine Anzahlungs- oder Teilrechnung. Bitte „Rechnung daraus erstellen“ nutzen.")
        if any(not x["nummer"] or x["status"] == "entwurf" for x in vorher):
            raise HTTPException(400, "Eine Anzahlungs- oder Teilrechnung ist noch ein Entwurf. Bitte erst ausstellen oder löschen.")
        pos = belege.positionen_pruefen(einmalig + [{"text": f"abzüglich {x['art_name']} {x['nummer']} vom {x['datum']:%d.%m.%Y} (netto)", "menge": 1, "einheit": "", "preis_cent": -int(x["netto_cent"])} for x in vorher])
        einl = "Guten Tag,\n\nvielen Dank für Ihren Auftrag. Wir stellen Ihnen die Leistungen abschließend in Rechnung. Bereits berechnete Anzahlungen und Teilrechnungen sind abgezogen."
        schl = "Bitte überweisen Sie den Restbetrag innerhalb der angegebenen Frist unter Angabe der Rechnungsnummer. Vielen Dank für Ihr Vertrauen."
    else:
        if (prozent is None) == (betrag_cent is None):
            raise HTTPException(400, "Bitte entweder einen Prozentsatz oder einen Nettobetrag angeben.")
        if prozent is not None:
            if not 0 < Decimal(str(prozent)) <= 100:
                raise HTTPException(400, "Der Prozentsatz muss zwischen 0 und 100 liegen.")
            netto = belege.runden(Decimal(u["angebot_netto_cent"]) * Decimal(str(prozent)) / 100)
            bez = f"{Decimal(str(prozent)).normalize():f} %"
        else:
            netto, bez = int(betrag_cent), "Teilbetrag"
        if netto <= 0:
            raise HTTPException(400, "Der Betrag muss größer als 0 sein.")
        if netto > u["rest_netto_cent"]:
            raise HTTPException(400, "Der Betrag ist höher als der noch nicht berechnete Rest des Angebots.")
        beschr = (text or "").strip()[:300]
        titel = f"Anzahlung ({bez}) auf Angebot {nr}" if art == "anzahlung" else f"Teilrechnung ({bez}) zu Angebot {nr}"
        pos = belege.positionen_pruefen([{"text": titel + (f": {beschr}" if beschr else ""), "menge": 1, "einheit": "", "preis_cent": netto}])
        einl = "Guten Tag,\n\nvielen Dank für Ihren Auftrag. Wir stellen Ihnen " + ("die vereinbarte Anzahlung" if art == "anzahlung" else "den bisher erbrachten Leistungsanteil") + " in Rechnung."
        schl = ("Die Anzahlung wird in der Schlussrechnung verrechnet. " if art == "anzahlung" else "Die Teilrechnung wird in der Schlussrechnung verrechnet. ") + "Bitte überweisen Sie den Betrag innerhalb der angegebenen Frist unter Angabe der Rechnungsnummer."
    s = belege.summen(pos, f["mwst_satz"], f["kleinunternehmer"])
    cur.execute("""INSERT INTO belege (art, kunden_id, betreff, einleitung, schluss, positionen, netto_cent, ust_satz, ust_cent, brutto_cent, kleinunternehmer, angebot_id, rechnungsart)
                   VALUES ('rechnung',%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                (angebot["kunden_id"], f"{ARTEN[art]} – {angebot['betreff']}"[:200], einl, schl, json.dumps(pos), s["netto_cent"], s["ust_satz"], s["ust_cent"], s["brutto_cent"],
                 f["kleinunternehmer"], angebot["id"], art))
    return cur.fetchone()["id"]
