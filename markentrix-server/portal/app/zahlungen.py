"""Zahlungseingänge zu einer Rechnung, auch in Teilbeträgen. Die Rechnung gilt erst als bezahlt, wenn die Summe den Rechnungsbetrag erreicht."""
from datetime import date

from fastapi import HTTPException


def summe(cur, bid) -> int:
    cur.execute("SELECT coalesce(sum(betrag_cent), 0) AS s FROM beleg_zahlungen WHERE beleg_id=%s", (bid,))
    return int(cur.fetchone()["s"])


def neu_berechnen(cur, bid) -> dict:
    """Setzt Status, Datum und bezahlten Betrag der Rechnung aus der Zahlungsliste."""
    cur.execute("SELECT brutto_cent, versendet_am, status FROM belege WHERE id=%s FOR UPDATE", (bid,))
    b = cur.fetchone()
    s = summe(cur, bid)
    if s >= b["brutto_cent"] and s > 0:
        cur.execute("SELECT max(datum) AS d FROM beleg_zahlungen WHERE beleg_id=%s", (bid,))
        cur.execute("UPDATE belege SET status='bezahlt', bezahlt_am=%s, bezahlt_cent=%s, geaendert_am=now() WHERE id=%s", (cur.fetchone()["d"], s, bid))
        status = "bezahlt"
    else:
        status = "versendet" if b["versendet_am"] else "gestellt"
        cur.execute("UPDATE belege SET status=%s, bezahlt_am=NULL, bezahlt_cent=%s, geaendert_am=now() WHERE id=%s", (status, s or None, bid))
    return {"status": status, "bezahlt_cent": s, "offen_cent": max(0, b["brutto_cent"] - s)}


def buche(cur, b: dict, betrag_cent: int, datum: date | None = None, quelle: str = "manuell", notiz: str = "", ueber: bool = False) -> dict:
    """Bucht einen Zahlungseingang. Ohne ueber=True darf er den offenen Betrag nicht übersteigen."""
    if b["art"] != "rechnung" or b.get("storno_von") or b["status"] not in ("gestellt", "versendet"):
        raise HTTPException(400, "Zahlungen lassen sich nur bei offenen Rechnungen eintragen.")
    if betrag_cent <= 0:
        raise HTTPException(400, "Der Betrag muss größer als 0 sein.")
    # Zeile sperren, bevor der Restbetrag gelesen wird: parallele Buchungen warten hier und sehen die Zahlung der anderen (F09)
    cur.execute("SELECT status, brutto_cent FROM belege WHERE id=%s FOR UPDATE", (b["id"],))
    akt = cur.fetchone()
    if not akt or akt["status"] not in ("gestellt", "versendet"):
        raise HTTPException(400, "Zahlungen lassen sich nur bei offenen Rechnungen eintragen.")
    offen = akt["brutto_cent"] - summe(cur, b["id"])
    if betrag_cent > offen and not ueber:
        raise HTTPException(400, "Der Betrag ist höher als der offene Betrag der Rechnung.")
    cur.execute("INSERT INTO beleg_zahlungen (beleg_id, kunden_id, betrag_cent, datum, quelle, notiz) VALUES (%s,%s,%s,%s,%s,%s)",
                (b["id"], b["kunden_id"], betrag_cent, datum or date.today(), quelle, (notiz or "").strip()[:300]))
    return neu_berechnen(cur, b["id"])
