"""Vorlagen für Angebote nach Muster: drei Stufen. Texte und Preise stammen aus dem Muster von Markentrix.
Was je Kunde neu geschrieben wird, steht als ⟦Platzhalter⟧ drin; solange einer offen ist, lässt sich das Angebot nicht ausstellen oder versenden."""
import copy

_WEB = ("Bis zu sieben Seiten: Start, Leistungen, ⟦Unterseiten des Kunden⟧, Über uns, Kontakt. Alle Seiten auf Deutsch und Englisch. Texte und Bildauswahl von mir. Für Handy und Computer, "
        "Grundlagen für Google und KI-Antworten, Impressum und Datenschutzseite nach Ihren Angaben.")
_TERMIN = ("Online-Terminbuchung", "Kunden wählen freie Termine auf der Website. Anbindung an Ihr Kalendersystem, sonst Google Calendar. Bestätigung per E-Mail, Erinnerung 24 Stunden, 6 Stunden und 1 Stunde vor dem Termin.", 0)
_WA = ("Agent für ⟦Kanal, z. B. WhatsApp⟧", "Einrichtung auf Ihrer Geschäftsnummer, Gesprächsleitfaden, Wissensbasis mit Ihren Leistungen und Preisen, Übergaberegeln, "
       "Testbetrieb vor dem Livegang. Der Agent weist beim ersten Kontakt darauf hin, dass er ein KI-System ist.", 149000)
_TEL = ("Agent am Telefon", "Einrichtung auf einer Rufnummer oder Weiterleitung Ihres Betriebs. Gesprächsleitfaden, Wissensbasis, Übergaberegeln, Kalenderanbindung für die Terminvergabe, Testbetrieb vor dem Livegang, Datenschutzdokumentation. Der Agent weist zu Beginn des Gesprächs darauf hin, dass er ein KI-System ist.", 99000)
_GOOGLE = ("Google-Profil", "Einmalige Überarbeitung: Stammdaten, Öffnungszeiten, Leistungen, Beschreibung, Fotos, die Sie liefern.", 0)
_BEW = ("Bewertungsanfragen", "Fester Ablauf: Nach Abschluss eines Auftrags erhält Ihr Kunde eine Bitte um Bewertung.", 0)
_PORTAL = ("Kundenportal", "Zugang für zwei Personen, Einweisung von 30 Minuten.", 0)
_VORTEIL = "Paketvorteil Anfragen-System"

_STUFEN = [
    {"key": "auftritt", "name": "Auftritt", "text": "Nur die Website mit Portal, ohne Agent und Terminbuchung.", "einmalig": "4.490 €", "monatlich": "und 89 € im Monat"},
    {"key": "anfragen", "name": "Anfragen-System", "text": "Website, Terminbuchung, Agent für ⟦Kanal⟧, Google-Profil, Bewertungen.", "einmalig": "5.490 €", "monatlich": "und 549 € im Monat"},
    {"key": "erreichbar", "name": "Immer erreichbar", "text": "Zusätzlich Agent am Telefon, 600 Minuten und 3.000 Nachrichten.", "einmalig": "6.480 €", "monatlich": "und 899 € im Monat"},
]
_BED = [
    {"titel": "Laufzeit", "text": "Die laufende Betreuung hat eine Laufzeit von zwölf Monaten ab Livegang. Danach verlängert sie sich auf unbestimmte Zeit und ist mit einer Frist von einem Monat kündbar. Der Monatsbetrag bleibt dabei unverändert."},
    {"titel": "Zahlung", "text": "50 % des Festpreises bei Auftragserteilung, 50 % bei Abnahme, jeweils innerhalb von 7 Tagen nach Rechnung. Die Monatsrate wird zu Monatsbeginn per SEPA-Lastschrift eingezogen. Alle Preise netto zuzüglich gesetzlicher Umsatzsteuer."},
    {"titel": "Umfang", "text": "Es gilt der in diesem Angebot beschriebene Umfang. Zusätzliche Wünsche stimme ich vorher mit Ihnen ab und berechne sie nur nach Ihrer Freigabe."},
    {"titel": "Mitwirkung", "text": "Sie stellen Texte, Bilder, Logo und Zugänge bereit und sind für die Rechte an gelieferten Inhalten verantwortlich. Fehlende Inhalte verschieben den Livegang entsprechend."},
    {"titel": "Rechte und Daten", "text": "Mit vollständiger Zahlung erhalten Sie die Nutzungsrechte an den für Sie erstellten Arbeitsergebnissen. Die Domain läuft auf Ihren Namen. Bei Vertragsende erhalten Sie Ihre Daten auf Wunsch innerhalb von 30 Tagen. Wir schließen einen Vertrag zur Auftragsverarbeitung nach Art. 28 DSGVO."},
]


def _pos(titel, beschr, cent, monatlich=False):
    d = {"text": titel, "beschreibung": beschr, "menge": 1, "einheit": "", "preis_cent": cent}
    if monatlich:
        d["monatlich"] = True
    return d


def _betreuung(beschr, cent):
    return _pos("Betrieb und Betreuung", beschr, cent, True)


_BETR_AGENT = ("Hosting in Deutschland, tägliche Sicherung, Updates, Kundenportal, Agent mit bis zu ⟦Nachrichten⟧ Nachrichten im Monat, Bewertungsanfragen, "
               "kleine Inhaltsänderungen, fester Ansprechpartner mit Antwort an Werktagen innerhalb von 24 Stunden.")


def _basis(key: str) -> dict:
    stufen = copy.deepcopy(_STUFEN)
    for s in stufen:
        s["empfohlen"] = s.pop("key") == key
    titel = {s["name"] for s in stufen if s["empfohlen"]}.pop()
    web = _pos("Website", _WEB, 449000)
    if key == "auftritt":
        pos = [web, _pos(*_PORTAL), _betreuung("Hosting in Deutschland, tägliche Sicherung, Updates, Kundenportal, bis zu zwei kleine Inhaltsänderungen im Monat, fester Ansprechpartner mit Antwort an Werktagen innerhalb von 24 Stunden.", 8900)]
        nicht = "Terminbuchung · Agent für Telefon und Nachrichten · mehr als sieben Seiten · Fotos vor Ort · weitere Sprachen · Werbeanzeigen und Werbebudget · Domain-Umzug bei fremdem Anbieter, falls Zugangsdaten fehlen."
        ein = "Ihr Engpass ist der Auftritt im Netz. Dafür ist diese Stufe gebaut: ⟦Begründung mit Bezug auf das Gespräch⟧."
    elif key == "anfragen":
        pos = [web, _pos(*_TERMIN), _pos(*_WA), _pos(*_GOOGLE), _pos(*_BEW), _pos(*_PORTAL), _pos(_VORTEIL, "", -49000), _betreuung(_BETR_AGENT.replace("⟦Nachrichten⟧", "1.500"), 54900)]
        nicht = ("Telefon-Agent · mehr als sieben Seiten · Fotos vor Ort · weitere Sprachen · Werbeanzeigen und Werbebudget · Domain-Umzug bei fremdem Anbieter, falls Zugangsdaten fehlen. "
                 "Nachrichten über 1.500 im Monat werden nur nach Ihrer vorherigen Zustimmung berechnet.")
        ein = "Ihr Engpass sind die schriftlichen Anfragen nach Feierabend. Dafür ist diese Stufe gebaut. ⟦Hinweis zum Telefon: warum der Telefon-Agent heute nicht empfohlen wird⟧"
    else:
        pos = [web, _pos(*_TERMIN), _pos(*_WA), _pos(*_TEL), _pos(*_GOOGLE), _pos(*_BEW), _pos(*_PORTAL), _pos(_VORTEIL, "", -49000),
               _betreuung("Hosting in Deutschland, tägliche Sicherung, Updates, Kundenportal, Agent mit bis zu 600 Minuten und 3.000 Nachrichten im Monat, Bewertungsanfragen, kleine Inhaltsänderungen, fester Ansprechpartner mit Antwort an Werktagen innerhalb von 24 Stunden.", 89900)]
        nicht = ("Mehr als sieben Seiten · Fotos vor Ort · weitere Sprachen · Werbeanzeigen und Werbebudget · Domain-Umzug bei fremdem Anbieter, falls Zugangsdaten fehlen. "
                 "Minuten über 600 und Nachrichten über 3.000 im Monat werden nur nach Ihrer vorherigen Zustimmung berechnet.")
        ein = "Sie wollen auch am Telefon und schriftlich immer erreichbar sein. Dafür ist diese Stufe gebaut: ⟦Begründung mit Bezug auf das Gespräch⟧."
    seiten = {
        "anrede": "Guten Tag ⟦Herr/Frau Nachname⟧,",
        "befunde": ["⟦Befund 1: konkrete Beobachtung mit Datum und Uhrzeit, z. B. Antwortzeit auf Ihre Testanfrage⟧", "⟦Befund 2: z. B. Website ohne Anfrageformular, Ladezeit am Handy⟧", "⟦Befund 3: z. B. Google-Profil, Öffnungszeiten, letzte Bewertung⟧"],
        "rechnung_intro": "Gerechnet mit den Zahlen, die Sie mir im Gespräch genannt haben:",
        "rechnung_zeilen": [["Anfragen pro Woche, die außerhalb der Arbeitszeit eingehen", "⟦Zahl⟧"], ["Davon gehen verloren, weil die Antwort zu spät kommt", "⟦Anteil⟧"],
                            ["Durchschnittlicher Auftragswert", "⟦Betrag⟧"], ["Entgangener Umsatz im Monat", "⟦Betrag⟧"]],
        "rechnung_fazit": ["Entgangener Rohertrag im Monat bei ⟦Marge⟧ %", "⟦Betrag⟧"],
        "aenderungen": [
            {"fett": "Jede Anfrage bekommt sofort eine Antwort,", "text": "auch abends und am Wochenende. Der Agent nimmt das Anliegen auf und schlägt einen Termin vor."},
            {"fett": "Termine stehen direkt in Ihrem Kalender.", "text": "Kunden buchen über die Website, ohne dass jemand zurückrufen muss."},
            {"fett": "Sie sehen alles an einem Ort.", "text": "Anfragen, Termine und Bewertungen im Kundenportal, mit Mitteilung aufs Handy."},
            {"fett": "Ihre Website zeigt, was Sie können,", "text": "und führt in zwei Tippern zur Anfrage."}] if key != "auftritt" else [
            {"fett": "Ihre Website zeigt, was Sie können,", "text": "und führt in zwei Tippern zur Anfrage."},
            {"fett": "Sie sehen alles an einem Ort.", "text": "Anfragen und Bewertungen im Kundenportal, mit Mitteilung aufs Handy."}],
        "empfehlung_titel": "Meine Empfehlung: " + titel, "empfehlung_text": ein, "nicht_enthalten": nicht,
        "stufen": stufen, "stufen_hinweis": "Ein späterer Wechsel in eine höhere Stufe ist möglich. Umfang und Preis vereinbaren wir dann vorab schriftlich.",
        "ablauf": [{"datum": "⟦Datum Start⟧", "text": "Start. Ihr Material liegt vor, wir sprechen 30 Minuten über Inhalte."}, {"datum": "⟦Datum Entwurf⟧", "text": "Entwurf der Website und des Agenten zum Ansehen und Ausprobieren."},
                   {"datum": "bis ⟦Datum Rückmeldung⟧", "text": "Ihre Rückmeldung. Zwei Korrekturrunden sind enthalten."}, {"datum": "⟦Datum Livegang⟧", "text": "Livegang nach Ihrer Freigabe. Einweisung ins Portal."}],
        "zusage": "Ihre Monatsrate beginnt erst, wenn Ihre Seite online ist. Ziel ist der Livegang in 15 Werktagen ab Starttermin. Die Frist läuft, sobald Logo, Fotos und Ihre Antworten aus dem Gespräch vollständig vorliegen.",
        "brauche": ["Ihr Logo als Datei", "Zehn bis fünfzehn Fotos aus Betrieb und Projekten", "Zugang zu Domain und Google-Profil", "Ihre Geschäftsnummer für ⟦Kanal⟧", "Rund 60 Minuten: 30 für das Gespräch, 30 für Durchsicht und Freigabe"] if key != "auftritt" else
                  ["Ihr Logo als Datei", "Zehn bis fünfzehn Fotos aus Betrieb und Projekten", "Zugang zu Domain und Google-Profil", "Rund 60 Minuten: 30 für das Gespräch, 30 für Durchsicht und Freigabe"],
        "bedingungen": copy.deepcopy(_BED), "anzahlung_prozent": 50, "laufzeit_monate": 12, "starttermin": "⟦Starttermin, z. B. Montag, 11.01.2027⟧",
    }
    return {"betreff": "Angebot " + titel, "einleitung": "danke für das Gespräch am ⟦Datum⟧. ⟦Bezug auf das Gespräch: was Sie mir geschildert haben⟧ Dieses Angebot zeigt, was ich bei Ihnen gefunden habe, was ich empfehle und was es kostet.",
            "schluss": "", "positionen": pos, "seiten": seiten}


def liste() -> list[dict]:
    return [{"key": s["key"], "name": s["name"]} for s in _STUFEN]


def vorlage(key: str) -> dict | None:
    return _basis(key) if key in {s["key"] for s in _STUFEN} else None
