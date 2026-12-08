"""Eingangsrechnungen als E-Rechnung einlesen: ZUGFeRD/Factur-X (XML in der PDF) und XRechnung (CII oder UBL als XML-Datei).
Die Angaben stammen exakt aus dem XML, nicht aus einer KI-Auslesung. Es wird nichts gespeichert; geprüft und gespeichert wird in den Ausgaben."""
import io
import re
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation

MAX_XML = 2_000_000


def _lokal(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _finde(el, *pfad):
    """Erstes Element unter el, dessen Namensfolge (ohne Namensraum) dem Pfad entspricht; tief suchend."""
    if not pfad:
        return el
    for k in el.iter():
        if k is not el and _lokal(k.tag) == pfad[0]:
            r = _finde(k, *pfad[1:])
            if r is not None:
                return r
    return None


def _text(el, *pfad) -> str:
    r = _finde(el, *pfad) if el is not None else None
    return (r.text or "").strip() if r is not None and r.text else ""


def _betrag(t: str) -> Decimal | None:
    try:
        return Decimal(t.strip()) if t and t.strip() else None
    except InvalidOperation:
        return None


def _datum(t: str) -> str:
    t = (t or "").strip()
    if re.fullmatch(r"\d{8}", t):
        return f"{t[:4]}-{t[4:6]}-{t[6:]}"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", t):
        return t[:10]
    return ""


def xml_aus_pdf(roh: bytes) -> bytes | None:
    """Das eingebettete Rechnungs-XML (ZUGFeRD/Factur-X) einer PDF, sonst None."""
    try:
        from pypdf import PdfReader
        anh = PdfReader(io.BytesIO(roh)).attachments
    except Exception:  # noqa: BLE001 - beschädigte PDF: kein XML
        return None
    for name, teile in anh.items():
        for t in teile:
            if len(t) <= MAX_XML and (name.lower().endswith(".xml") or t.lstrip()[:5] == b"<?xml") and b"Invoice" in t[:4000] + t[-4000:]:
                return bytes(t)
    return None


def _satz(netto_pro_satz: dict) -> tuple[str, bool]:
    if not netto_pro_satz:
        return "", False
    haupt = max(netto_pro_satz, key=lambda s: netto_pro_satz[s])
    return str(haupt.normalize() if haupt else 0).replace("E+", ""), len(netto_pro_satz) > 1


def parsen(xml: bytes) -> dict | None:
    """Liest eine E-Rechnung (CII oder UBL). Gibt dieselben Felder wie die KI-Auslesung zurück, oder None, wenn es keine Rechnung ist."""
    if len(xml) > MAX_XML or re.search(rb"<!(DOCTYPE|ENTITY)", xml[:5000], re.I):
        return None
    try:
        w = ET.fromstring(xml)
    except ET.ParseError:
        return None
    name = _lokal(w.tag)
    sub = {}
    if name == "CrossIndustryInvoice":
        l = _finde(w, "SellerTradeParty")
        lieferant, nr = _text(l, "Name"), _text(w, "ExchangedDocument", "ID")
        datum = _datum(_text(w, "ExchangedDocument", "IssueDateTime", "DateTimeString"))
        brutto, netto = _betrag(_text(w, "GrandTotalAmount")), _betrag(_text(w, "TaxBasisTotalAmount"))
        art = _text(w, "ExchangedDocument", "TypeCode")
        bez = _text(w, "IncludedSupplyChainTradeLineItem", "SpecifiedTradeProduct", "Name")
        for t in w.iter():
            if _lokal(t.tag) == "ApplicableTradeTax":
                s, b = _betrag(_text(t, "RateApplicablePercent")), _betrag(_text(t, "BasisAmount"))
                if s is not None and b is not None and _finde(t, "TypeCode") is not None and _text(t, "TypeCode") in ("VAT", ""):
                    sub[s] = sub.get(s, Decimal(0)) + b
    elif name in ("Invoice", "CreditNote"):
        p = _finde(w, "AccountingSupplierParty")
        lieferant = _text(p, "PartyLegalEntity", "RegistrationName") or _text(p, "PartyName", "Name")
        nr, datum = "", ""
        for k in w:                                # nur direkte Kinder, damit nicht eine Position die Rechnungsnummer liefert
            if _lokal(k.tag) == "ID" and not nr:
                nr = (k.text or "").strip()
            if _lokal(k.tag) == "IssueDate" and not datum:
                datum = _datum(k.text or "")
        lm = _finde(w, "LegalMonetaryTotal")
        brutto, netto = _betrag(_text(lm, "TaxInclusiveAmount")), _betrag(_text(lm, "TaxExclusiveAmount"))
        art = _text(w, "InvoiceTypeCode") or ("381" if name == "CreditNote" else "")
        bez = _text(w, "InvoiceLine", "Item", "Name")
        for t in w.iter():
            if _lokal(t.tag) == "TaxSubtotal":
                s, b = _betrag(_text(t, "TaxCategory", "Percent")), _betrag(_text(t, "TaxableAmount"))
                if s is not None and b is not None:
                    sub[s] = sub.get(s, Decimal(0)) + b
    else:
        return None
    if brutto is None and netto is None:
        return None
    satz, mehrere = _satz(sub)
    if netto is not None and brutto is not None and not sub and brutto != netto:
        satz = ""
    hinweise = []
    if mehrere:
        hinweise.append("Die Rechnung hat mehrere Steuersätze. Es ist der Satz mit dem größten Nettobetrag eingetragen, bitte prüfen.")
    if art in ("381", "384"):
        hinweise.append("Das ist eine Gutschrift oder Rechnungskorrektur, nicht eine normale Rechnung.")
    f = {"lieferant": lieferant[:200], "datum": datum, "belegnummer": nr[:60], "bezeichnung": bez[:200], "netto": f"{netto:.2f}" if netto is not None else "",
         "ust_satz": satz, "brutto": f"{brutto:.2f}" if brutto is not None else "", "kategorie": "sonstiges"}
    return {"felder": f, "hinweis": " ".join(hinweise)}


def lesen(roh: bytes) -> dict | None:
    """PDF mit eingebettetem XML oder reine XML-Datei einlesen. None = keine E-Rechnung erkannt (dann liest die KI weiter)."""
    xml = xml_aus_pdf(roh) if roh.startswith(b"%PDF") else (roh.lstrip() if roh.lstrip().startswith(b"<") else None)
    return parsen(xml) if xml else None
