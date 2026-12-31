"""Kontoauszug (CSV) mit offenen Rechnungen abgleichen. Es werden nur Eingänge betrachtet; gebucht wird nur bei Rechnungsnummer UND passendem Betrag."""
import csv
import io
import hashlib
import re
from datetime import datetime

KOPF_DATUM = ("buchungstag", "buchungsdatum", "valuta", "datum", "date", "wertstellung")
KOPF_TEXT = ("verwendungszweck", "buchungstext", "zweck", "beschreibung", "reference", "verwendung", "text")
KOPF_BETRAG = ("betrag", "umsatz", "amount", "soll/haben")
KOPF_ID = ("transaktions-id", "transaktions id", "transaktionsid", "transaction id", "transactionid", "buchungsreferenz", "archivreferenz", "bankreferenz", "umsatzreferenz", "bank-referenz", "ende-zu-ende", "end-to-end", "end to end", "entry reference")
KOPF_KONTO = ("iban", "gegenkonto", "kontonummer", "zahlungsbeteiligter", "auftraggeber", "zahlungspflichtiger", "payer")


def _trenner(text: str) -> str:
    kopf = "\n".join(text.splitlines()[:15])
    return max(";,\t", key=lambda c: kopf.count(c))


def betrag_cent(s: str):
    s = (s or "").strip().replace("€", "").replace("EUR", "").replace(" ", "").replace(" ", "")
    if not s:
        return None
    neg = s.startswith("-") or s.endswith("-") or s.lower().endswith("s")
    s = s.strip("-+").rstrip("SsHh")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        w = float(s)
        if w != w or abs(w) > 1_000_000_000:   # NaN, unendlich und unsinnig große Beträge sind keine Zahlung
            return None
        c = round(w * 100)
    except (ValueError, OverflowError):
        return None
    return -c if neg else c


def datum_lesen(s: str):
    s = (s or "").strip()
    for f in ("%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def zeilen_lesen(text: str) -> list:
    text = text.lstrip("﻿")
    rows = list(csv.reader(io.StringIO(text), delimiter=_trenner(text)))
    kopf_i = None
    for i, r in enumerate(rows[:40]):
        low = [c.strip().lower() for c in r]
        if any(any(k in c for k in KOPF_BETRAG) for c in low) and any(any(k in c for k in KOPF_TEXT) for c in low):
            kopf_i = i
            break
    if kopf_i is None:
        raise ValueError("Die Spaltenüberschriften (Betrag, Verwendungszweck) wurden nicht gefunden. Bitte die CSV-Datei direkt aus dem Online-Banking exportieren.")
    low = [c.strip().lower() for c in rows[kopf_i]]
    def finde(namen, ausser=()):
        for i, c in enumerate(low):
            if i not in ausser and any(n in c for n in namen):
                return i
    i_betrag = finde(KOPF_BETRAG)
    i_datum = finde(KOPF_DATUM)
    i_id = finde(KOPF_ID)
    i_konto = finde(KOPF_KONTO, ausser=(i_id,) if i_id is not None else ())
    i_text = [i for i, c in enumerate(low) if any(k in c for k in KOPF_TEXT) and i != i_betrag and i != i_id and i != i_konto]
    datei_hash = hashlib.sha256(text.encode()).hexdigest()[:32]
    out = []
    gesehen: dict = {}
    for r in rows[kopf_i + 1:]:
        if len(r) <= max(i_betrag, *(i_text or [0])):
            continue
        b = betrag_cent(r[i_betrag])
        if b is None:
            continue
        zeile = {"datum": datum_lesen(r[i_datum]) if i_datum is not None and i_datum < len(r) else None, "betrag_cent": b,
                 "text": " ".join(r[i] for i in i_text if i < len(r)).strip()}
        bank_id = r[i_id].strip() if i_id is not None and i_id < len(r) else ""
        konto = re.sub(r"\s+", "", r[i_konto]).upper() if i_konto is not None and i_konto < len(r) else ""
        zeile.update({"bank_id": bank_id or None, "gegenkonto": konto or None, "datei_hash": datei_hash})
        if bank_id:      # belastbar: die Transaktions-ID der Bank (zusammen mit dem Betrag, damit eine wiederverwendete ID nicht verschiedene Beträge verwechselt)
            zeile["schluessel"] = "id:" + hashlib.sha256(f"{bank_id}|{b}".encode()).hexdigest()[:40]
        else:            # Ersatz: Datum, Betrag, Text und Gegenkonto plus laufende Nummer innerhalb der Datei; nur innerhalb DERSELBEN Datei eindeutig
            roh = f"{zeile['datum']}|{b}|{re.sub(chr(32) + '+', chr(32), zeile['text'])}|{konto}"
            gesehen[roh] = gesehen.get(roh, 0) + 1
            zeile["schluessel"] = hashlib.sha256(roh.encode()).hexdigest()[:40] + "#" + str(gesehen[roh])
        out.append(zeile)
    return out


def abgleichen(cur, zeilen: list) -> dict:
    cur.execute("""SELECT b.id, b.nummer, b.brutto_cent - coalesce(b.bezahlt_cent,0) AS brutto_cent, k.firma FROM belege b JOIN kunden k ON k.id=b.kunden_id
                   WHERE b.art='rechnung' AND b.status IN ('gestellt','versendet') AND b.nummer IS NOT NULL""")
    offen = cur.fetchall()
    sicher, abweichend, unbekannt = [], [], []
    benutzt = set()
    schluessel = [z["schluessel"] for z in zeilen if z.get("schluessel")]
    cur.execute("""SELECT s.schluessel, s.datei_hash, s.gebucht_am, b.nummer FROM bank_zeilen s LEFT JOIN belege b ON b.id = s.beleg_id WHERE s.schluessel = ANY(%s)""", (schluessel,))
    schon = {r["schluessel"]: r for r in cur.fetchall()}   # früher schon gebuchte Zeilen
    bereits, zu_klaeren = 0, []
    for z in zeilen:
        if z["betrag_cent"] <= 0:
            continue
        alt = schon.get(z.get("schluessel"))
        if alt:
            # Mit Transaktions-ID der Bank oder aus derselben Datei: sicher dieselbe Zahlung. Ohne ID aus einer ANDEREN Datei: gleiche Daten könnten eine zweite echte Zahlung sein.
            if (z.get("bank_id") and str(z["schluessel"]).startswith("id:")) or (alt["datei_hash"] and alt["datei_hash"] == z.get("datei_hash")):
                bereits += 1
            else:
                zu_klaeren.append({"eingang_cent": z["betrag_cent"], "datum": z["datum"], "text": z["text"][:160], "schluessel": z.get("schluessel"),
                                   "frueher_gebucht_am": alt["gebucht_am"], "frueher_rechnung": alt["nummer"],
                                   "hinweis": "Gleiche Zeile (Datum, Betrag, Text) wurde schon aus einer anderen Datei gebucht. Ohne Transaktions-ID der Bank ist nicht erkennbar, ob es dieselbe oder eine zweite Zahlung ist. Bitte im Kontoauszug prüfen und gegebenenfalls unter „Zahlung eintragen“ buchen."})
            continue
        norm = re.sub(r"\s+", "", z["text"]).lower()
        treffer = [o for o in offen if o["nummer"].lower() in norm and o["id"] not in benutzt]
        if len(treffer) == 1:
            o = treffer[0]
            eintrag = {"beleg_id": o["id"], "nummer": o["nummer"], "firma": o["firma"], "rechnung_cent": o["brutto_cent"], "eingang_cent": z["betrag_cent"], "datum": z["datum"], "schluessel": z.get("schluessel"), "bank_id": z.get("bank_id"), "gegenkonto": z.get("gegenkonto"), "datei_hash": z.get("datei_hash"), "text": z["text"][:160]}
            if o["brutto_cent"] == z["betrag_cent"]:
                sicher.append(eintrag); benutzt.add(o["id"])
            else:
                abweichend.append({**eintrag, "teil": z["betrag_cent"] < o["brutto_cent"]})
                benutzt.add(o["id"])
        elif len(treffer) > 1:
            abweichend.append({"beleg_id": None, "nummer": ", ".join(t["nummer"] for t in treffer), "firma": "mehrere Rechnungen", "rechnung_cent": None,
                               "eingang_cent": z["betrag_cent"], "datum": z["datum"], "schluessel": z.get("schluessel"), "text": z["text"][:160]})
        else:
            unbekannt.append({"eingang_cent": z["betrag_cent"], "datum": z["datum"], "schluessel": z.get("schluessel"), "text": z["text"][:160]})
    return {"sicher": sicher, "abweichend": abweichend, "unbekannt": unbekannt[:100], "bereits_gebucht": bereits, "zu_klaeren": zu_klaeren}
