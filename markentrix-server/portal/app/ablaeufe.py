"""Verbindliche Abläufe: feste Schritte mit Frist, die als Aufgaben erscheinen (Heute zuerst, Kunden-Gesundheit). Die Vorlagen stehen hier im Code, damit sie sich nicht versehentlich ändern."""

# (Schlüssel, Aufgabentitel, Werktage bis zur Frist)
ABLAEUFE = {
    "gewonnen": {"name": "Neukunde gewonnen", "kunde": True, "beschreibung": "Vom Ja des Kunden bis zum ersten Gespräch.", "schritte": [
        ("avv", "Datenschutz-Vertrag (AVV) und AGB zur Bestätigung freigeben", 1),
        ("rechnung", "Rechnung für Einrichtung/erste Monatsgebühr stellen", 2),
        ("zugang", "Kundenzugang prüfen: Einladung angenommen, Zwei-Faktor empfohlen", 3),
        ("startpaket", "Startpaket auslösen und Briefing-Fragen schicken", 3),
        ("briefing", "Briefing-Gespräch führen und Ergebnis in die Akte schreiben", 7),
        ("erststand", "Ersten Stand zeigen (Freigabe oder Website-Entwurf)", 14)]},
    "kuendigung": {"name": "Kündigung bearbeiten", "kunde": True, "beschreibung": "Von der Kündigung bis zum sauberen Ende.", "schritte": [
        ("bestaetigen", "Kündigung schriftlich bestätigen (Datum, Vertragsende)", 1),
        ("grund", "Kündigungsgrund erfragen und eintragen", 3),
        ("daten", "Datenexport und Übergabe der Website/Domain anbieten", 5),
        ("schlussrechnung", "Schlussrechnung und offene Posten prüfen", 5),
        ("zugaenge", "Zum Vertragsende: Zugänge, Dienste und Domain-Zuordnung beenden", 10),
        ("loeschen", "Offboarding durchführen (Löschkonzept, Aufbewahrung)", 15)]},
    "monatsabschluss": {"name": "Monatsabschluss", "kunde": False, "beschreibung": "Jeden Monat für die Buchhaltung.", "schritte": [
        ("rechnungen", "Alle Rechnungen des Monats gestellt und versendet?", 3),
        ("ausgaben", "Ausgaben und Eingangsbelege des Monats erfassen", 4),
        ("zahlungen", "Zahlungsabgleich durchführen (Kontoauszug einlesen)", 5),
        ("mahnungen", "Überfällige Rechnungen prüfen (Mahnvorschläge)", 5),
        ("datev", "DATEV-Export an den Steuerberater schicken", 7),
        ("provisionen", "Provisionen des Monats prüfen", 7),
        ("system", "Sicherung, Systemstatus und Kunden-Gesundheit ansehen", 7)]},
}


def schluessel(code: str, ref: str, key: str) -> str:
    return f"ablauf:{code}:{ref}:{key}"
