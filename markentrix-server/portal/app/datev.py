"""DATEV-Export: Buchungsstapel (Format EXTF 700, Kategorie 21) aus den ausgestellten Rechnungen und, wenn gewünscht, den Zahlungseingängen.
Nach der veröffentlichten DATEV-Schnittstellenbeschreibung gebaut, aber NICHT mit einer echten DATEV-Installation geprüft: erst mit dem Steuerberater ein Probestück importieren."""
import re
from datetime import datetime

STANDARD = {
    "03": {"erloes": "8400", "erloes_7": "8300", "erloes_steuerfrei": "8195", "bank": "1200", "aufwand": "4980", "kreditor": "1600"},
    "04": {"erloes": "4400", "erloes_7": "4300", "erloes_steuerfrei": "", "bank": "1800", "aufwand": "6850", "kreditor": "3300"},
}
SACHKONTENLAENGE = 4
SPALTEN = ["Umsatz (ohne Soll/Haben-Kz)", "Soll/Haben-Kennzeichen", "WKZ Umsatz", "Kurs", "Basis-Umsatz", "WKZ Basis-Umsatz", "Konto", "Gegenkonto (ohne BU-Schlüssel)",
           "BU-Schlüssel", "Belegdatum", "Belegfeld 1", "Belegfeld 2", "Skonto", "Buchungstext"]


class DatevFehler(ValueError):
    pass


def konten(c: dict) -> dict:
    """Einstellungen mit Standardkonten des Kontenrahmens auffüllen und prüfen."""
    skr = c.get("skr") or "03"
    if skr not in STANDARD:
        raise DatevFehler("Kontenrahmen muss 03 oder 04 sein.")
    k = {**STANDARD[skr], **{f: str(c[f]).strip() for f in STANDARD[skr] if str(c.get(f) or "").strip()}}
    for f, wert in k.items():
        if wert and not re.fullmatch(r"\d{4,8}", wert):
            raise DatevFehler(f"Konto „{f}“ muss eine Zahl mit 4 bis 8 Stellen sein.")
    berater, mandant = str(c.get("berater") or "").strip(), str(c.get("mandant") or "").strip()
    if not re.fullmatch(r"\d{1,7}", berater) or not re.fullmatch(r"\d{1,5}", mandant):
        raise DatevFehler("Bitte zuerst Beraternummer und Mandantennummer eintragen (bekommst du vom Steuerberater).")
    return {"skr": skr, "berater": berater, "mandant": mandant, **k}


def debitor(kundennummer: str | None, sammel: str = "10000") -> str:
    """Personenkonto je Kunde: 10000 + Zahl der Kundennummer (MK-1001 -> 11001). Passt die Zahl nicht in den Bereich 10000 bis 69999, gilt das Sammelkonto."""
    z = re.sub(r"\D", "", kundennummer or "")
    n = 10000 + int(z) if z else 0
    return str(n) if 10000 <= n <= 69999 else sammel


def _zahl(cent) -> str:
    return f"{abs(int(cent or 0)) / 100:.2f}".replace(".", ",")


def _text(t, n: int) -> str:
    return re.sub(r'[;"\r\n\t]+', " ", str(t or "")).strip()[:n]


def _feld(v) -> str:
    return '"' + str(v).replace('"', '""') + '"' if v != "" else ""


def zeilen_bauen(rechnungen: list[dict], zahlungen: list[dict], k: dict, ausgaben: list[dict] | None = None) -> list[list[str]]:
    out = []
    for r in rechnungen:
        satz = float(r["ust_satz"] or 0)
        if satz == 19:
            erl = k["erloes"]
        elif satz == 7:
            erl = k["erloes_7"]
        elif satz == 0:
            erl = k["erloes_steuerfrei"]
        else:
            raise DatevFehler(f"Rechnung {r['nummer']} hat {satz:g} % USt. Dafür ist kein Erlöskonto hinterlegt.")
        if not erl:
            raise DatevFehler(f"Rechnung {r['nummer']} ist ohne Umsatzsteuer. Bitte in den DATEV-Einstellungen das Erlöskonto für steuerfreie Umsätze (z. B. Kleinunternehmer) eintragen.")
        minus = (r["brutto_cent"] or 0) < 0 or r.get("storno_von") is not None
        out.append([_zahl(r["brutto_cent"]), "H" if minus else "S", "EUR", "", "", "", debitor(r["kundennummer"]), erl, "", r["datum"].strftime("%d%m"), _text(r["nummer"], 36), "", "",
                    _text(("Storno " if minus else "") + f"{r['nummer']} {r['firma']}", 60)])
    for z in zahlungen:
        out.append([_zahl(z["bezahlt_cent"] or z["brutto_cent"]), "S", "EUR", "", "", "", k["bank"], debitor(z["kundennummer"]), "", z["bezahlt_am"].strftime("%d%m"), _text(z["nummer"], 36), "", "",
                    _text(f"Zahlung {z['nummer']} {z['firma']}", 60)])
    for x in ausgaben or []:
        bu = {19: "9", 7: "8"}.get(int(float(x["ust_satz"] or 0)), "")   # Vorsteuer 19 % / 7 %: Umsatz ist brutto, DATEV rechnet die Steuer heraus
        out.append([_zahl(x["brutto_cent"]), "S", "EUR", "", "", "", k["aufwand"], k["bank"] if x["bezahlt_am"] else k["kreditor"], bu, x["datum"].strftime("%d%m"),
                    _text(x["belegnummer"] or "A-" + str(x["id"])[:8], 36), "", "", _text(f"{x['lieferant']} {x['bezeichnung'] or ''}", 60)])
    return out


def stapel(zeilen: list[list[str]], k: dict, von, bis, bezeichnung: str, jahr: int, jetzt: datetime | None = None) -> bytes:
    """Fertige Datei: Kopfzeile, Spaltenüberschriften, Buchungen. Windows-1252, Semikolon, CRLF, wie DATEV sie erwartet."""
    ts = (jetzt or datetime.now()).strftime("%Y%m%d%H%M%S") + "000"
    kopf = ["EXTF", "700", "21", '"Buchungsstapel"', "13", ts, "", '"RE"', '""', '""', k["berater"], k["mandant"], f"{jahr}0101", str(SACHKONTENLAENGE), von.strftime("%Y%m%d"), bis.strftime("%Y%m%d"),
            _feld(_text(bezeichnung, 30)), '""', "1", "0", "0", '"EUR"', "", '""', "", "", f'"{k["skr"]}"', "", "", '""', '""']
    texte = {1, 2, 10, 11, 13}   # Spalten, die als Text in Anführungszeichen stehen
    zeilen_txt = [";".join(kopf), ";".join(SPALTEN)]
    for z in zeilen:
        zeilen_txt.append(";".join(_feld(v) if (i in texte and i not in (0, 6, 7) and v != "") else v for i, v in enumerate(z)))
    return ("\r\n".join(zeilen_txt) + "\r\n").encode("cp1252", errors="replace")
