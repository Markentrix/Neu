"""Zusammenfassung Erstgespräch: Entwurf aus dem Gesprächsbogen, Prüfung, PDF.
Der Entwurf übernimmt nur, was im Gespräch gesagt wurde. Alles, was Markentrix vorschlägt (Lösungsansatz, Rahmen), steht als Platzhalter ⟦…⟧ da und muss
vor dem Senden bewusst gefüllt werden."""
import re
from datetime import date

from fastapi import HTTPException
from reportlab.lib import colors
from reportlab.platypus import KeepTogether, Spacer, Table, TableStyle

from . import pdf
from .pdf import AKZENT, F_FETT, HELL, KLEIN, LEINEN, ParagraphStyle, mm

PLATZHALTER = re.compile(r"⟦[^⟧]*⟧")
MAX = {"thema": 300, "naechster_schritt": 300, "gespraechspartner": 200, "zusammenfassung": 4000, "auf_dem_spiel": 2000}
MAX_LISTE = {"probleme": 6, "loesung": 6, "rahmen": 8, "schritte": 8}


def _text(v, grenze: int, feld: str) -> str:
    if v is None:
        return ""
    if not isinstance(v, str):
        raise HTTPException(422, f"{feld}: Bitte Text eingeben.")
    v = v.replace("\x00", "").strip()
    if len(v) > grenze:
        raise HTTPException(422, f"{feld} ist zu lang (höchstens {grenze} Zeichen).")
    return v


def pruefen(roh: dict) -> dict:
    """Nur bekannte Felder, begrenzte Längen; leere Listeneinträge entfallen."""
    if not isinstance(roh, dict):
        raise HTTPException(422, "Ungültige Angaben.")
    out = {k: _text(roh.get(k), g, k.replace("_", " ").capitalize()) for k, g in MAX.items()}
    for liste, felder in (("probleme", ("titel", "text")), ("loesung", ("titel", "text")), ("rahmen", ("label", "wert"))):
        zeilen = roh.get(liste) or []
        if not isinstance(zeilen, list) or len(zeilen) > MAX_LISTE[liste]:
            raise HTTPException(422, f"Zu viele Einträge bei „{liste}“ (höchstens {MAX_LISTE[liste]}).")
        gut = []
        for z in zeilen:
            if not isinstance(z, dict):
                raise HTTPException(422, "Ungültiger Eintrag.")
            a, b = _text(z.get(felder[0]), 120, felder[0]), _text(z.get(felder[1]), 1500, felder[1])
            if a or b:
                gut.append({felder[0]: a, felder[1]: b})
        out[liste] = gut
    schritte = roh.get("schritte") or []
    if not isinstance(schritte, list) or len(schritte) > MAX_LISTE["schritte"]:
        raise HTTPException(422, f"Zu viele nächste Schritte (höchstens {MAX_LISTE['schritte']}).")
    out["schritte"] = [s for s in (_text(x, 500, "Schritt") for x in schritte) if s]
    return out


def platzhalter(inhalt: dict) -> list[str]:
    """Alle noch nicht ersetzten ⟦…⟧ im Inhalt."""
    funde: list[str] = []

    def lauf(x):
        if isinstance(x, str):
            funde.extend(PLATZHALTER.findall(x))
        elif isinstance(x, dict):
            for v in x.values():
                lauf(v)
        elif isinstance(x, list):
            for v in x:
                lauf(v)
    lauf(inhalt)
    return funde


def _zahl(a: dict, k: str) -> str:
    v = a.get(k)
    if v in (None, ""):
        return ""
    return f"{v:,}".replace(",", ".") if isinstance(v, int) else str(v).replace(".", ",")


def entwurf(l: dict, a: dict, termin: str = "") -> dict:
    """Entwurf aus Lead und Gesprächsbogen. Antworten stehen in den Worten des Kunden; Vorschläge von Markentrix bleiben Platzhalter."""
    name = (l.get("ansprechpartner") or "").strip()
    partner = (name + " (" + l["firma"] + ")") if name else l["firma"]
    probleme = []
    if a.get("verlust") or a.get("A") not in (None, "") or a.get("kanal"):
        t = a.get("verlust", "")
        zahlen = []
        if a.get("A") not in (None, ""):
            zahlen.append(f"Nach Ihrer Einschätzung bleiben pro Woche etwa {_zahl(a, 'A')} Anfragen zunächst unbeantwortet.")
        if a.get("kanal"):
            zahlen.append(f"Betroffener Kanal: {a['kanal']}.")
        probleme.append({"titel": "Anfragen bleiben liegen", "text": " ".join(x for x in [t] + zahlen if x)})
    if a.get("auffindbarkeit"):
        probleme.append({"titel": "Auffindbarkeit", "text": a["auffindbarkeit"]})
    if a.get("ablauf"):
        probleme.append({"titel": "Ablauf und Erreichbarkeit", "text": a["ablauf"]})
    spiel = ""
    if a.get("W") not in (None, "") or a.get("q") not in (None, ""):
        teile = []
        if a.get("A") not in (None, ""):
            teile.append(f"Nach Ihren Angaben bleiben pro Woche etwa {_zahl(a, 'A')} Anfragen zunächst unbeantwortet.")
        if a.get("W") not in (None, ""):
            teile.append(f"Ein typischer Auftrag oder Kunde ist {_zahl(a, 'W')} € wert" + (f", davon bleiben etwa {_zahl(a, 'r')} % als Gewinn." if a.get("r") not in (None, "") else "."))
        if a.get("q") not in (None, ""):
            teile.append(f"Pro Woche kommen etwa {_zahl(a, 'q')} echte Anfragen.")
        teile.append("Wie viel davon tatsächlich verloren geht, besprechen wir im Folgegespräch anhand Ihrer Zahlen.")
        spiel = " ".join(teile)
    absaetze = []
    if a.get("ziel"):
        absaetze.append("Ihr Ziel in sechs Monaten: " + a["ziel"] + (" Woran Sie das merken würden: " + a["ziel_nach"] if a.get("ziel_nach") else ""))
    if a.get("entscheidung"):
        absaetze.append("Zur Entscheidung: " + a["entscheidung"] + (" Bisher abgehalten hat Sie: " + a["entscheidung_nach"] if a.get("entscheidung_nach") else ""))
    if a.get("wert_nach"):
        absaetze.append("Zum Gewinn pro Auftrag: " + a["wert_nach"])
    return {
        "gespraechspartner": partner,
        "thema": a.get("ziel", "")[:300] or "⟦Thema des Gesprächs⟧",
        "naechster_schritt": termin or "⟦Folgegespräch: Datum und Uhrzeit⟧",
        "zusammenfassung": "\n\n".join(["⟦Kurze Zusammenfassung des Gesprächs⟧"] + absaetze),
        "probleme": probleme or [{"titel": "⟦Titel⟧", "text": "⟦Das genannte Problem in zwei bis drei Sätzen⟧"}],
        "auf_dem_spiel": spiel,
        "loesung": [{"titel": "⟦Unser Vorschlag⟧", "text": "⟦Was wir vorschlagen und welches Problem es löst⟧"}],
        "rahmen": [],
        "schritte": ["Sie erhalten diese Zusammenfassung per E-Mail.", ("Folgegespräch: " + termin) if termin else "⟦Folgegespräch: Datum und Uhrzeit⟧",
                     "Bei Fragen vorab antworten Sie einfach auf die E-Mail."],
    }


# ---------------------------------------------------------------- PDF
_LAB = ParagraphStyle("zlab", parent=KLEIN, fontName=F_FETT, fontSize=7.5, leading=10, textColor=AKZENT, spaceBefore=0)
_TXT = ParagraphStyle("ztxt", parent=pdf.TXT, spaceBefore=0)
_FETT = ParagraphStyle("zfett", parent=pdf.TXT, fontName=F_FETT, spaceBefore=0)
_H2 = ParagraphStyle("zh2", parent=pdf.H2, spaceBefore=12, spaceAfter=4)
_H3 = ParagraphStyle("zh3", parent=pdf.TXT, fontName=F_FETT, textColor=AKZENT, spaceBefore=6, spaceAfter=1, keepWithNext=1)


def _absaetze(t: str) -> list:
    return [pdf.Paragraph(pdf.esc(x.strip()).replace("\n", "<br/>"), _TXT) for x in re.split(r"\n\s*\n", t or "") if x.strip()]


def pdf_bauen(i: dict, l: dict, firma: dict, tag: date | None = None) -> bytes:
    tag = tag or date.today()
    inh: list = [pdf.p("Zusammenfassung Erstgespräch", pdf.H1)]
    inh.append(pdf.p("Für " + (i.get("gespraechspartner") or l["firma"]), ParagraphStyle("zsub", parent=pdf.TXT, textColor=AKZENT, fontName=F_FETT, spaceAfter=6)))
    zeilen = [(k, v) for k, v in (("Gesprächspartner", i.get("gespraechspartner")), ("Thema", i.get("thema")), ("Nächster Schritt", i.get("naechster_schritt")), ("Stand", f"{tag:%d.%m.%Y}")) if v]
    t = Table([[pdf.Paragraph(pdf.esc(k).upper(), _LAB), pdf.Paragraph(pdf.esc(v), _TXT)] for k, v in zeilen], colWidths=[38 * mm, 129 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, -1), HELL), ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.white),
                           ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
    inh += [t, Spacer(1, 8), pdf.p("Dieses Dokument fasst unser Gespräch zusammen und geht besonders auf die Punkte ein, die für Sie wichtig sind.", _TXT)]
    n = 0

    def abschnitt(titel):
        nonlocal n
        n += 1
        return pdf.Paragraph(f"{n}. {pdf.esc(titel)}", _H2)
    if i.get("zusammenfassung"):
        inh += [abschnitt("Gesprächszusammenfassung")] + _absaetze(i["zusammenfassung"])
    if i.get("probleme") or i.get("auf_dem_spiel"):
        inh.append(abschnitt("Die zentralen Problempunkte"))
        for k, p_ in enumerate(i.get("probleme") or [], 1):
            inh.append(KeepTogether([pdf.Paragraph(f"{n}.{k} {pdf.esc(p_['titel'])}", _H3)] + _absaetze(p_.get("text", ""))))
        if i.get("auf_dem_spiel"):
            inh.append(KeepTogether([pdf.Paragraph("Was auf dem Spiel steht", _H3)] + _absaetze(i["auf_dem_spiel"])))
    if i.get("loesung"):
        inh.append(abschnitt("Unser Lösungsansatz"))
        for k, p_ in enumerate(i["loesung"], 1):
            inh.append(KeepTogether([pdf.Paragraph(f"{n}.{k} {pdf.esc(p_['titel'])}", _H3)] + _absaetze(p_.get("text", ""))))
    if i.get("rahmen"):
        inh.append(abschnitt("Rahmen"))
        r = Table([[pdf.Paragraph(pdf.esc(z["label"]), _FETT), pdf.Paragraph(pdf.esc(z["wert"]), _TXT)] for z in i["rahmen"]], colWidths=[38 * mm, 129 * mm])
        r.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LEINEN), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        inh.append(r)
    if i.get("schritte"):
        inh.append(abschnitt("Nächste Schritte"))
        inh += [pdf.Paragraph("• " + pdf.esc(s), ParagraphStyle("zli", parent=_TXT, leftIndent=10, firstLineIndent=-8, spaceAfter=3)) for s in i["schritte"]]
    inh += [Spacer(1, 10), pdf.p("Dieses Dokument fasst die wesentlichen Inhalte des Gesprächs zusammen und dient als Entscheidungsgrundlage. Es ist vertraulich und nur für den genannten Empfänger bestimmt.", pdf.KLEIN)]
    steuer = " · ".join(x for x in [f"Steuernummer: {firma['steuernummer']}" if firma.get("steuernummer") else "", f"USt-IdNr.: {firma['ustid']}" if firma.get("ustid") else ""] if x)
    return pdf.dokument("Zusammenfassung Erstgespräch", "Zusammenfassung Erstgespräch", inh, firma, steuer)
