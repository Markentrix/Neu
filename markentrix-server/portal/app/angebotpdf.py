"""Angebot nach Muster: Seiteninhalte (Befunde, Rechnung, Positionen mit Beschreibung, Zahlungsplan, Stufen, Ablauf, Zusage, Bedingungen, Annahme).
Baut nur die Inhalte; Kopf, Fuß und Seitenzahl kommen aus pdf.dokument."""
from decimal import Decimal

from reportlab.lib import colors
from reportlab.platypus import KeepTogether, PageBreak, Spacer, Table, TableStyle

from . import pdf
from .pdf import AKZENT, F_FETT, HELL, KLEIN, KUPFER, LEINEN, NAVY, NEBEL, ParagraphStyle, mm
from .pdf import TXT as _TXT

TXT = ParagraphStyle("atxt", parent=_TXT, spaceBefore=0)      # Standardabsatz hat sonst 6 pt Abstand davor


def p(text, stil=None):
    return pdf.p(text, stil or TXT)



LABEL = ParagraphStyle("alab", parent=KLEIN, spaceBefore=0, fontName=F_FETT, fontSize=7.5, leading=10, textColor=AKZENT)
FETT = ParagraphStyle("afett", parent=TXT, fontName=F_FETT)
FETT_R = ParagraphStyle("afettr", parent=FETT, alignment=2)
R = ParagraphStyle("ar", parent=TXT, alignment=2)
KL_R = ParagraphStyle("aklr", parent=KLEIN, spaceBefore=0, alignment=2)
KL = ParagraphStyle("akl", parent=KLEIN, spaceBefore=0, fontSize=8.1, leading=10.6)
FETT_T = ParagraphStyle("afettt", parent=TXT, fontName=F_FETT, leading=12)
H2K = ParagraphStyle("ah2k", parent=pdf.H2, spaceBefore=9, spaceAfter=4)
TH = ParagraphStyle("ath", parent=TXT, fontName=F_FETT, textColor=colors.white, fontSize=9)
TH_R = ParagraphStyle("athr", parent=TH, alignment=2)
W = 167 * mm


def _haken():
    from reportlab.graphics.shapes import Circle, Drawing, PolyLine
    d = Drawing(5 * mm, 5 * mm)
    d.add(Circle(2.5 * mm, 2.5 * mm, 2.3 * mm, fillColor=AKZENT, strokeColor=None))
    d.add(PolyLine([1.5 * mm, 2.6 * mm, 2.3 * mm, 1.7 * mm, 3.7 * mm, 3.6 * mm], strokeColor=colors.white, strokeWidth=1.2, strokeLineCap=1, strokeLineJoin=1))
    return d


def _fett(t) -> pdf.Paragraph:
    return pdf.Paragraph(pdf.esc(t), FETT_T)


def _netto(pos) -> int:
    from .belege import runden
    return runden(Decimal(str(pos["menge"])) * pos["preis_cent"])


def seiten(b: dict, f: dict, emp: dict, S: dict, nr: str, gueltig, agb_version: str | None) -> list:
    out: list = []
    kleinu = bool(b["kleinunternehmer"])
    satz = float(b["ust_satz"])
    pos = b["positionen"]
    einmalig = [x for x in pos if not x.get("monatlich")]
    monatlich = [x for x in pos if x.get("monatlich")]
    # ---------------------------------------------------------------- Seite 1
    if S.get("anrede"):
        out += [p(S["anrede"]), Spacer(1, 6)]
    if b.get("einleitung"):
        out += [p(b["einleitung"]), Spacer(1, 4)]
    if S.get("befunde"):
        out += [p(S.get("befunde_titel") or "Was ich bei Ihnen gefunden habe", H2K)]
        out += [Table([[p(f"{i}.", TXT), p(t)] for i, t in enumerate(S["befunde"], 1)], colWidths=[7 * mm, W - 7 * mm],
                      style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))]
    if S.get("rechnung_zeilen"):
        out += [p(S.get("rechnung_titel") or "Was Sie das heute kostet", H2K)]
        if S.get("rechnung_intro"):
            out += [p(S["rechnung_intro"]), Spacer(1, 4)]
        zeilen = [[p(a), p(w, R)] for a, w in S["rechnung_zeilen"]]
        stil = [("LINEBELOW", (0, 0), (-1, -2), 0.25, LEINEN), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]
        if S.get("rechnung_fazit"):
            zeilen.append([p(S["rechnung_fazit"][0], FETT), p(S["rechnung_fazit"][1], FETT_R)])
            stil += [("LINEABOVE", (0, -1), (-1, -1), 0.8, NAVY), ("LINEBELOW", (0, -2), (-1, -2), 0, colors.white)]
        out += [Table(zeilen, colWidths=[W - 45 * mm, 45 * mm], style=TableStyle(stil))]
    if S.get("aenderungen"):
        out += [p(S.get("aenderung_titel") or "Was sich für Sie ändert", H2K)]
        out += [Table([[_haken(), pdf.Paragraph(f"<b>{pdf.esc(a['fett'])}</b>" + (" " + pdf.esc(a["text"]) if a.get("text") else ""), TXT)] for a in S["aenderungen"]],
                      colWidths=[7 * mm, W - 7 * mm], style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))]
    out += [PageBreak()]
    # ---------------------------------------------------------------- Seite 2
    if S.get("empfehlung_titel"):
        out += [p(S["empfehlung_titel"], H2K)]
    if S.get("empfehlung_text"):
        out += [p(S["empfehlung_text"]), Spacer(1, 6)]
    positiv = [x for x in einmalig if x["preis_cent"] >= 0]
    abzug = [x for x in einmalig if x["preis_cent"] < 0]

    def preis_zelle(x):
        return p(pdf.euro(_netto(x)), R) if x["preis_cent"] > 0 else p("enthalten", R)

    pad = 3.5 if len(einmalig) <= 7 else 2      # viele Positionen: engere Zeilen, damit die Seite 2 eine Seite bleibt

    def tab(kopf_links, kopf_rechts, liste, start):
        zeilen = [[p("Pos.", TH), p(kopf_links, TH), p(kopf_rechts, TH_R)]]
        for i, x in enumerate(liste, start):
            inh = [_fett(x["text"])] + ([pdf.Paragraph(pdf.esc(x["beschreibung"]), KL)] if x.get("beschreibung") else [])
            zeilen.append([p(str(i)), inh, preis_zelle(x)])
        t = Table(zeilen, colWidths=[12 * mm, W - 12 * mm - 38 * mm, 38 * mm], repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), AKZENT), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 1), (-1, -1), 0.25, LEINEN),
                               ("TOPPADDING", (0, 0), (-1, -1), pad), ("BOTTOMPADDING", (0, 0), (-1, -1), pad), ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6)]))
        return t
    n_einm = sum(_netto(x) for x in positiv)
    if positiv:
        out += [tab("Leistung und Umfang", "Einzelpreis netto", positiv, 1)]
        summe = [[p("Summe der Einzelleistungen", R), p(pdf.euro(n_einm), R)]] if abzug else []
        for x in abzug:
            summe.append([p(x["text"], R), p("− " + pdf.euro(-_netto(x)).lstrip("-"), R)])
        summe.append([p("Festpreis einmalig, netto" if not kleinu else "Festpreis einmalig", FETT_R), p(pdf.euro(b["netto_cent"]), FETT_R)])
        t = Table(summe, colWidths=[W - 38 * mm, 38 * mm], style=TableStyle([("BACKGROUND", (0, -1), (-1, -1), LEINEN), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 6)]))
        out += [Spacer(1, 4), t]
        out += [Spacer(1, 3), p(("zuzüglich " + f"{satz:g}".replace(".", ",") + f" % Umsatzsteuer {pdf.euro(b['ust_cent'])} · brutto {pdf.euro(b['brutto_cent'])}") if not kleinu else "Gemäß § 19 UStG wird keine Umsatzsteuer berechnet.", KL_R)]
    m_summe = sum(_netto(x) for x in monatlich)
    if monatlich:
        out += [Spacer(1, 12), tab("Laufende Betreuung, ab Livegang", "Monatlich netto", monatlich, len(positiv) + 1)]
        ust_m = round(m_summe * (0 if kleinu else satz) / 100)
        out += [Spacer(1, 3), p((f"zuzüglich {satz:g} % Umsatzsteuer {pdf.euro(ust_m)} · brutto {pdf.euro(m_summe + ust_m)}") if not kleinu else "Gemäß § 19 UStG wird keine Umsatzsteuer berechnet.", KL_R)]
    # So zahlen Sie | Nicht enthalten
    proz = int(S.get("anzahlung_prozent", 50)); mon = int(S.get("laufzeit_monate", 12))
    anz = round(b["netto_cent"] * proz / 100)
    pl = [[p(f"Bei Auftragserteilung, {proz} %"), p(pdf.euro(anz), R)]]
    if proz < 100:
        pl.append([p(f"Bei Abnahme zum Livegang, {100 - proz} %"), p(pdf.euro(b["netto_cent"] - anz), R)])
    if monatlich:
        pl.append([p("Monatlich ab Livegang, per Lastschrift"), p(pdf.euro(m_summe), R)])
        pl.append([p("Im ersten Jahr zusammen, netto" if mon == 12 else f"In {mon} Monaten zusammen, netto", FETT), p(pdf.euro(b["netto_cent"] + m_summe * mon), FETT_R)])
    links = Table(pl, colWidths=[52 * mm, 25 * mm], style=TableStyle([("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                                                    ("LINEABOVE", (0, -1), (-1, -1), 0.8, NAVY) if monatlich else ("LINEABOVE", (0, 0), (0, 0), 0, colors.white)]))
    rechts = [p("Nicht enthalten", H2K), p(S["nicht_enthalten"], KL)] if S.get("nicht_enthalten") else [Spacer(1, 1)]
    zweispaltig = Table([[[p("So zahlen Sie", H2K), links], rechts]], colWidths=[W * 0.5, W * 0.5], style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (0, 0), 14)]))
    out += [Spacer(1, 4), KeepTogether([zweispaltig]), PageBreak()]
    # ---------------------------------------------------------------- Seite 3
    if S.get("stufen"):
        out += [p("Wenn Sie anders einsteigen möchten", H2K)]
        zellen, stile = [], [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]
        for i, s in enumerate(S["stufen"]):
            inh = ([pdf.Paragraph("MEINE EMPFEHLUNG", LABEL)] if s.get("empfohlen") else [pdf.Paragraph("&nbsp;", LABEL)]) + [pdf.Paragraph(pdf.esc(s["name"]), FETT)]
            if s.get("text"):
                inh.append(pdf.Paragraph(pdf.esc(s["text"]), KL))
            inh += [Spacer(1, 4), pdf.Paragraph(f"<b>{pdf.esc(s.get('einmalig', ''))}</b>", TXT)] + ([pdf.Paragraph(pdf.esc(s["monatlich"]), KL)] if s.get("monatlich") else [])
            zellen.append(inh)
            stile.append(("BACKGROUND", (i, 0), (i, 0), NEBEL if s.get("empfohlen") else colors.white))
            stile.append(("BOX", (i, 0), (i, 0), 0.8 if s.get("empfohlen") else 0.5, AKZENT if s.get("empfohlen") else LEINEN))
        n = len(zellen)
        out += [Table([zellen], colWidths=[W / n] * n, style=TableStyle(stile))]
        if S.get("stufen_hinweis"):
            out += [Spacer(1, 4), p(S["stufen_hinweis"], KL)]
    if S.get("ablauf"):
        out += [p("So läuft es ab", H2K)]
        n = len(S["ablauf"])
        out += [Table([[[pdf.Paragraph(pdf.esc(a.get("datum", "")), ParagraphStyle("ad", parent=FETT, textColor=AKZENT)), pdf.Paragraph(pdf.esc(a["text"]), KL)] for a in S["ablauf"]]], colWidths=[W / n] * n,
                      style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("LINEABOVE", (0, 0), (-1, 0), 1.2, AKZENT), ("TOPPADDING", (0, 0), (-1, -1), 5)]))]
    if S.get("zusage"):
        z = Table([[[pdf.Paragraph("MEINE ZUSAGE", LABEL), Spacer(1, 2), p(S["zusage"])]]], colWidths=[W], style=TableStyle([("BACKGROUND", (0, 0), (-1, -1), HELL), ("LINEBEFORE", (0, 0), (0, 0), 3, KUPFER), ("LEFTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        out += [Spacer(1, 8), KeepTogether([z])]
    if S.get("brauche"):
        out += [p("Was ich von Ihnen brauche", H2K)]
        l = S["brauche"]; h = (len(l) + 1) // 2
        a, c = l[:h], l[h:] + [""] * (h - len(l[h:]))
        out += [Table([[[Table([[_haken(), p(x)]], colWidths=[7 * mm, 74 * mm], style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)])) if x else Spacer(1, 1) for x in col]
                       for col in (a, c)]], colWidths=[W / 2] * 2, style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))]
    bed = list(S.get("bedingungen") or [])
    if not bed and (f.get("angebotsbedingungen") or "").strip():
        bed = [{"titel": "", "text": f["angebotsbedingungen"].strip()}]
    gtxt = "Dieses Angebot richtet sich ausschließlich an Unternehmer (§ 14 BGB)" + (f" und gilt bis zum {pdf.datum(gueltig)}." if gueltig else ".")
    bed.append({"titel": "Geltung", "text": gtxt + (f" Es gelten die Allgemeinen Geschäftsbedingungen von {f['name']} (Version: {agb_version}). Sie liegen diesem Angebot als PDF bei." if agb_version else " Es gelten die Allgemeinen Geschäftsbedingungen von " + f["name"] + ".")})
    out += [p("Bedingungen", H2K)]
    for x in bed:
        out += [pdf.Paragraph((f"<b>{pdf.esc(x['titel'])}.</b> " if x.get("titel") else "") + pdf.esc(x["text"]), ParagraphStyle("abed", parent=KL, fontSize=7.7, leading=9.9, spaceAfter=2))]
    annahme = S.get("annahme_text") or (f"Nehmen Sie das Angebot über den Link in unserer E-Mail an, antworten Sie per E-Mail mit „Angebot {nr} angenommen“ oder unterschreiben Sie hier."
                                        + (f" Den Starttermin halte ich Ihnen bis zum {pdf.datum(gueltig)} frei." if (gueltig and S.get("starttermin")) else ""))
    sig = Table([[p("Ort, Datum", KLEIN), p("Unterschrift, " + (emp.get("firma") or ""), KLEIN)]], colWidths=[W * 0.45, W * 0.55], rowHeights=[None], style=TableStyle([("LINEABOVE", (0, 0), (0, 0), 0.6, NAVY), ("LINEABOVE", (1, 0), (1, 0), 0.6, NAVY), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 3)]))
    sig2 = Table([[sig]], colWidths=[W], style=TableStyle([("TOPPADDING", (0, 0), (-1, -1), 14), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    out += [KeepTogether([p("So nehmen Sie an", H2K), p(annahme), sig2])]
    return out
