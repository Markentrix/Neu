"""Pflichtangaben-Vorprüfung für Rechnungen (§ 14 UStG): vor dem Ausstellen, damit keine unvollständige Rechnung rausgeht."""
from fastapi import HTTPException

LEISTUNG_STANDARD = "entspricht dem Rechnungsdatum"


def fehlende_angaben(f: dict, b: dict, emp: dict, ohne_steuernummer: bool = False) -> list[str]:
    fehlt = []
    if not (f.get("name") and f.get("strasse") and f.get("plz") and f.get("ort")):
        fehlt.append("Firmenname und Anschrift (Einstellungen → Firmendaten)")
    if not ohne_steuernummer and not (f.get("steuernummer") or f.get("ustid")):
        fehlt.append("Steuernummer oder USt-IdNr. (Einstellungen → Firmendaten)")
    if not (emp.get("firma") or emp.get("ansprechpartner")):
        fehlt.append("Name des Kunden")
    if not (emp.get("strasse") and emp.get("plz") and emp.get("ort")):
        fehlt.append("vollständige Anschrift des Kunden (Straße, PLZ, Ort)")
    if not f.get("kleinunternehmer") and not (f.get("mwst_satz") or 0) > 0:
        fehlt.append("Umsatzsteuersatz (oder Kleinunternehmer-Hinweis)")
    for i, p in enumerate(b.get("positionen") or [], 1):
        if not (p.get("text") or "").strip():
            fehlt.append(f"Bezeichnung der Leistung in Position {i}")
        if not (p.get("menge") or 0) > 0:
            fehlt.append(f"Menge in Position {i}")
    return fehlt


def pruefen(f: dict, b: dict, emp: dict, ohne_steuernummer: bool = False):
    fehlt = fehlende_angaben(f, b, emp, ohne_steuernummer)
    if fehlt:
        raise HTTPException(400, "Die Rechnung ist noch nicht vollständig (§ 14 UStG). Es fehlt: " + "; ".join(fehlt) + ".")
