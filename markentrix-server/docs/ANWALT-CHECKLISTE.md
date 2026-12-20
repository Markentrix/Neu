# Checkliste für die Rechtsberatung (vor dem ersten zahlenden Kunden)

Das Paket enthält Vorlagen und technische Umsetzung, aber **keine geprüften Rechtstexte**. Bitte von einem Anwalt (IT-/Datenschutzrecht) prüfen lassen:

1. **Hauptvertrag und AGB** für Kunden (Leistung, Laufzeit, Kündigung, Haftung, Preise, Zahlungsziel, Mahnwesen, Referenzkunden-Klausel, Rabatte).
2. **Auftragsverarbeitungsvertrag (AVV)**: Vorlage in `docs/AVV-Vorlage.md`; Unterauftragnehmer (Hetzner, E-Mail-Anbieter, Anthropic, Telefonie-Anbieter …) mit Standort und Drittlandübermittlung vollständig und aktuell halten.
3. **Datenschutzerklärung** und **Impressum** des Portals und der Kunden-Websites (Texte kommen aus den Firmendaten; prüfen, ob Inhalte und Cookies/Tools stimmen).
4. **KI-Kennzeichnung**: Entwurf in `docs/KI-KENNZEICHNUNG.md`.
5. **Vertriebler-/Handelsvertretervertrag** einschließlich Provisionsregeln, Rückbuchung/Stornohaftung und Ausgleichsanspruch nach § 89b HGB; Abgrenzung freie Mitarbeit/Scheinselbständigkeit.
6. **Rechnungen**: Pflichtangaben, Kleinunternehmer/Umsatzsteuer, **E-Rechnung** (schrittweise Pflicht ab 2025/2027/2028; PDF allein reicht dann für B2B nicht mehr, Lösung mit Steuerberatung festlegen).
7. **Aufbewahrung und Löschung**: Fristen für Rechnungen/Verträge, was beim Vertragsende gelöscht wird (siehe Offboarding in ANLEITUNG.md), Löschkonzept.
8. **Verzeichnis der Verarbeitungstätigkeiten**, technische und organisatorische Maßnahmen (TOM, Anlage der AVV), ggf. Datenschutz-Folgenabschätzung für den Telefon-/Chat-Assistenten.
9. **Zweiter Faktor, Zugriffsrechte, Protokollierung** (vorhanden) als Teil der TOM beschreiben lassen.
10. **AVV per Klick bestätigen**: Reicht die elektronische Bestätigung im Portal (Textform, Nachweis mit Name, Zeit, IP, Prüfsumme) für Art. 28 Abs. 9 DSGVO und für deine Kundengruppe, oder soll zusätzlich unterschrieben werden? Wortlaut des Bestätigungsvermerks prüfen lassen.
11. **Drittlandübermittlung**: Anthropic, Google, Meta (Irland, Konzernmutter USA): Rechtsgrundlage (Standardvertragsklauseln / EU-US Data Privacy Framework) und Folgen für die Unterauftragnehmer-Liste prüfen. Telefon-Assistent: Anbieter in der EU (Famulor) mit eigener Unterauftragnehmer-Liste, Aufzeichnungs- und Ansagepflichten klären.
12. **Leads aus Website-Check und Kontaktformular**: Speicherung im CRM, Löschfrist (12 Monate), Nachfassen per Mail oder Telefon (UWG § 7), Hinweise in der Datenschutzerklärung (Abschnitt Website-Check und Kontaktformular) ergänzen.
13. **Folgemails und Terminbuchung**: Automatische Nachfass-Mails (UWG § 7, Einwilligungstext, Abmeldelink) und Einwilligung bei der Terminbuchung prüfen, bevor die Folgemails eingeschaltet werden.
14. **SEPA-Lastschrift und Mahnwesen**: Mandatstext im Kundenportal (Online-Erteilung, Nachweis mit Zeit und IP), Ankündigungsfrist (Standard 3 Tage, vertraglich vereinbaren), automatische Zahlungserinnerungen/Mahnungen (Fristen, Mahntexte, B2B/B2C). Die Einzugsdatei vor dem ersten Echteinsatz mit der eigenen Bank testen (Format pain.008.001.02).
15. **Anrufprotokoll und Push-Nachrichten**: Telefon-Assistent als Auftragsverarbeitung, Hinweispflicht ggü. Anrufern (KI, Aufzeichnung), Löschfrist 180 Tage für Nummern und Zusammenfassungen; Push-Nachrichten enthalten keine Personendaten.


## Website-Dienste (Formular, Terminbuchung, Bewertungen, PayPal)
- Leistungsbeschreibung im AVV um die Verarbeitung von Formular- und Buchungsdaten der Website-Besucher ergänzen (wir verarbeiten sie als Auftragsverarbeiter; Speicherung: Anfragen im Kundenportal, Termine 180 Tage nach dem Termin).
- Anlage 3: Google (Places API, Abruf öffentlicher Bewertungsdaten) und Mailversand über unseren Server aufnehmen.
- Mustertext für die Datenschutzerklärung der Kunden-Websites: Kontaktformular, Online-Terminbuchung (inkl. Kalender-Einladung per E-Mail), PayPal (Zahlung direkt an den Kunden), Google-Bewertungen.
- Eigenes Postfach des Kunden (SMTP): Zugangsdaten verschlüsselt gespeichert, nur zum Versand der Website-Mails genutzt.

## Website-API (Anfragen, Termine, Statistik)
- Datenschutzerklärung der Kunden-Websites: Anfrage- und Terminformular (Zweck, Speicherdauer, Empfänger Hoster/Markentrix als Auftragsverarbeiter), Eingangsbestätigung per E-Mail.
- Besucherstatistik ohne Cookie und ohne IP-Speicherung (täglich wechselnder Hash, Aufbewahrung bis 400 Tage): Formulierung für die Datenschutzerklärung prüfen lassen.
- Terminbuchung mit Anzahlung per PayPal.Me: Hinweise zu Widerruf/Stornierung auf der jeweiligen Website durch den Kunden bzw. dessen Anwalt prüfen lassen.

## Terminerinnerungen und Überwachung der Websites
- Erinnerungs-Mails an Website-Besucher sind Service-Mails zu einer gebuchten Leistung (kein Werbeinhalt, kein Tracking); Hinweis in der Datenschutzerklärung der Kunden-Websites, dass die E-Mail-Adresse für Bestätigung, Erinnerung und Absage-Link genutzt wird.
- Nichterschienen-Vermerk (Name/E-Mail des Besuchers) ist ein personenbezogenes Datum des Kunden: Speicherung bis 180 Tage nach dem Termin, keine Weitergabe; Zweck und Löschfrist im AVV nennen.
- Wachdienst ruft nur die öffentlichen Seiten der Kunden ab und speichert keine Besucherdaten (nur Status, Antwortzeit, Zertifikats-Restlaufzeit).
- Vorschau-Freigabe: Name, Zeit und IP der freigebenden Person werden als Nachweis gespeichert (Berechtigtes Interesse/Vertragsdurchführung), Aufbewahrung wie die übrigen Kundenfreigaben.

## Mail-Protokoll, Datenexport und Wiederherstellung
- Mail-Protokoll speichert nur Zeitpunkt, Art, Empfänger-Domain und Fehlertext (90 Tage); im Verzeichnis der Verarbeitungstätigkeiten und AVV (Anlage 2) aufnehmen.
- Selbstbedienungs-Export (Art. 20 DSGVO): Format ZIP/JSON/PDF, Hinweis in der Datenschutzerklärung; Export wird im Audit-Log festgehalten.
- Kündigung im Portal ist verbindlich (Textform) und wird automatisch bestätigt: AGB/Vertrag müssen die Kündigung per Portal ausdrücklich zulassen, die Kündigungsfrist (Einstellung „Kündigung durch Kunden“, Standard 30 Tage zum Monatsende) und die Mindestlaufzeit nennen. Rücknahme nur innerhalb von 24 Stunden. Bei Verbrauchern zusätzlich Kündigungsbutton nach § 312k BGB prüfen.
- Wiederherstellung einzelner Kundendaten aus der Sicherung: Zugriff nur für Admins, Auszug wird nach spätestens 24 Stunden gelöscht, Vorgang steht im Audit-Log.

## Bewertungsanfragen und Wartungsverträge
- Bewertungsanfrage nach Termin ist eine Werbe-/Kundenpflege-Mail (§ 7 UWG): nur mit Opt-in des Kunden und Hinweis bei der Buchung bzw. in der Datenschutzerklärung der Kundenwebsite; jede Mail enthält einen Abmeldelink, abgemeldete Adressen werden gesperrt gespeichert (nur Kunde und E-Mail-Adresse).
- Wiederkehrende Rechnungen: Leistungszeitraum steht auf der Rechnung; Vertrag/AGB müssen Turnus, Vorauszahlung und automatische Rechnungsstellung regeln. Rechnungsnummern laufen fortlaufend im selben Nummernkreis.
- DNS-/Livegang-Check liest nur öffentliche DNS-Daten und die öffentlichen Seiten der Kunden.

## Statusseite, Preiserhöhung, Zahlungsverzug, Zugänge
- Statusseite: öffentlich nur über geheimen Link, enthält keine personenbezogenen Daten; im Verzeichnis der Verarbeitungstätigkeiten als Betriebstransparenz aufführen.
- Preiserhöhung: Einseitige Preisanpassungen brauchen eine wirksame Preisanpassungsklausel (bei Verbrauchern und AGB strenge Anforderungen) oder die Zustimmung des Kunden. Die Mindestfrist im Portal beträgt 30 Tage, der Vertrag kann mehr verlangen. Ankündigung, Lesebestätigung und Einwand werden mit Zeitpunkt gespeichert (Nachweis).
- Zahlungsverzug: Die Pause von Formular und Terminbuchung (Option) ist eine Leistungsbeschränkung; sie muss im Vertrag/den AGB vorgesehen sein (Zurückbehaltungsrecht, § 320 BGB) und nach Zahlung sofort enden (macht das Portal automatisch). Standardmäßig aus.
- Rolle Empfang und befristete Zugänge: Zugriffsbeschränkung nach dem Erforderlichkeitsprinzip; Enddatum wird erzwungen, Vorgänge stehen im Audit-Log.
- Fotos von Besuchern (Anfrage/Termin): Das Foto-Feld ist freiwillig und pro Betrieb abschaltbar; Besucher sehen die Löschfrist (Standard 90 Tage, 7 bis 365) direkt beim Hochladen. Standort- und Kameradaten werden entfernt, Fotos liegen nur in der Datenbank des Betriebs, sind für andere Kunden nicht abrufbar und werden nach der Frist automatisch gelöscht (nicht abgeschickte Uploads nach 24 Stunden). Zu prüfen: Hinweis in der Datenschutzerklärung des Betriebs (Zweck: Einschätzung von Aufwand und Preis, Rechtsgrundlage vorvertragliche Maßnahmen bzw. Einwilligung), ob die gewählte Standardfrist angemessen ist, Fotos mit erkennbaren Personen oder Kennzeichen, Aufnahme in das Löschkonzept und den AVV (Mail-Anhang an den Betrieb, Datenexport bei Vertragsende).


## Online-Shop (Kunden-Websites mit kleinem Shop)
- Bestellungen enthalten personenbezogene Daten der Endkundschaft (Name, Adresse, Mail, Bestellung). Bitte AVV und Löschkonzept prüfen: Export und Löschung beim Vertragsende sind eingebaut, die Aufbewahrungsfrist je Betrieb (Handelsrecht/Steuerrecht) ist nicht geklärt.
- Pflichtangaben im Shop sind Sache der Website und des Betriebs (AGB, Widerrufsbelehrung, Preisangaben, Versandkosten, Lieferzeit, Impressum, Button „zahlungspflichtig bestellen“). Das Portal fordert nur die Häkchen „Datenschutz“ und „AGB“ ein.
- Bestell-Mails und die Bestätigung sind **keine Rechnung**. Ob und wie Rechnungen mit Umsatzsteuer oder Kleinunternehmer-Hinweis erzeugt werden sollen, bitte mit Steuerberatung klären.
- Zahlung läuft nur über PayPal.Me-Link oder bei Abholung. Das Portal prüft keinen Zahlungseingang. Eine mögliche Zahlungsdienst-Einordnung bitte mitprüfen lassen.
- Personalisierte Artikel (Wunschtext): Hinweis zum Ausschluss des Widerrufsrechts bei Anfertigung nach Kundenwunsch gehört in die AGB des Betriebs.
- **Rechnung durch den Betrieb (Migration 221, standardmäßig aus):** Der Betrieb trägt Steuernummer/USt-IdNr., Kleinunternehmer-Status und Steuersatz selbst ein und erstellt die Rechnung im Kundenportal (fortlaufende Nummer je Betrieb und Jahr). Markentrix prüft die Angaben nicht. Bitte prüfen: (1) Pflichtangaben nach § 14 UStG (u. a. Leistungszeitpunkt: wir schreiben „Rechnungsdatum, sofern nicht anders vereinbart“), (2) Gutscheine als Zahlungsmittel auf der Rechnung, (3) Rechnungen an Unternehmen als Käufer: E-Rechnungspflicht im B2B, das PDF ist keine E-Rechnung, (4) Aufbewahrung und Löschung der Rechnungsdaten beim Offboarding, (5) Hinweistext im Portal („Steuerberatung klären“).
- **Aktionspreis und Streichpreis (Migration 221):** Der frühere Preis (Streichpreis) wird vom Betrieb eingetragen; das Portal prüft nicht, ob es der niedrigste Preis der letzten 30 Tage war (§ 11 PAngV). Hinweis im Portal vorhanden; bitte prüfen, ob das genügt.
- **Automatische Stornierung unbezahlter Bestellungen (Migration 221, aus):** Der Betrieb stellt eine Frist ein; danach wird storniert und die Kundschaft per Mail informiert. Bitte prüfen, ob die Frist in den AGB des Betriebs stehen muss.

## Sicherungskopie auf dem PC des Inhabers
- Der Inhaber holt täglich die neueste Server-Sicherung auf seinen Windows-PC (Ordner „Markentrix-Server-Backup“, 30 Tage Aufbewahrung, die 3 neuesten bleiben). Die Sicherung enthält Kundendaten (auch Endkunden-Daten aus Shop und Anfragen) und die Zugangsdaten der `.env`. Zu klären: Passt die Kopie auf dem PC zum Löschkonzept und zum AVV (Anlage 2, Aufbewahrung 30 Tage)? Pflicht zu verschlüsseltem Laufwerk (BitLocker) und keiner Cloud-Synchronisation? Eintrag im Verzeichnis der Verarbeitungstätigkeiten.

## Terminvorschläge im Angebot
- Der Empfänger wählt im Angebots-Link einen Beratungstermin; das Portal speichert Name und E-Mail im Gespräch und schickt eine Bestätigung mit Kalendereinladung. Prüfen: reicht der Hinweis im Angebot/Datenschutztext als Information, oder braucht es beim Wählen einen Einwilligungshinweis?
- Bei Angeboten an bestehende Kunden entsteht der Online-Link erst beim Senden (derselbe Link bleibt bei erneutem Senden gültig). Öffnungsmessung nur über den Link, kein Tracking-Pixel.

## Statistik-Baustein (site.js) und Widerruf über die Website
- Cookie-Fenster nennt jetzt Google Analytics, Anbieter Google Ireland Limited, Cookies bis zu 2 Jahre, mögliche Übermittlung in die USA, Widerruf über „Statistik-Einstellungen“ (deutsch und englisch). Wortlaut und die Laufzeitangabe vom Anwalt abnehmen lassen. Ablehnen stoppt Analytics sofort und löscht `_ga`-Cookies.
- Das Formularfeld `einwilligung` bedeutet „Datenschutzhinweise zur Kenntnis genommen“, nicht Werbe-Einwilligung. Widerruf über `POST /api/anfrage` braucht sie nicht; Pflicht sind Name, E-Mail und Vorgangsnummer oder Beschreibung. Die Bestätigungsmail nennt Name, E-Mail, Vorgang/Angaben sowie Datum und Uhrzeit des Eingangs.

## E-Rechnung (ZUGFeRD / Factur-X)
- Technik: Jede ausgestellte Rechnung und Stornorechnung wird als PDF/A-3b mit eingebettetem `factur-x.xml` (Profil EN 16931, Leitfaden `urn:cen.eu:en16931:2017`) ausgeliefert. Geprüft mit dem Mustang-Validator (PDF/A-3b, XML-Schema, EN-16931-Regeln); die XRechnung-Zusatzregeln (z. B. Leitweg-ID Pflicht) werden bewusst nicht verlangt.
- Für die Steuerberatung: (1) Ab wann das Unternehmen Rechnungen als E-Rechnung versenden muss und ob ein ZUGFeRD-PDF dafür genügt; (2) bei Kleinunternehmern (§ 19 UStG) Steuerkategorie „E“ mit dem Befreiungsgrund im XML; (3) fehlt das Leistungsdatum im XML (nur Freitext „Leistungszeitraum“ als Hinweis), soll das Rechnungsdatum als Leistungsdatum gelten?; (4) Stornorechnung geht als Gutschrift (Typ 381) mit Bezug auf die Ursprungsrechnung; (5) Aufbewahrung: das XML ist der maßgebliche Rechnungsinhalt, das PDF-Bild darf nicht abweichen (beides entsteht aus denselben Daten).
- Für Behörden als Empfänger: Das Portal erzeugt keine reine XRechnung (nur XML). Leitweg-ID kann als Käuferreferenz mitgegeben werden.

## App-Funktionen am Handy (November 2026)
- [ ] **Spracheingabe** (optional, je Gerät vom Nutzer einzuschalten): Der Browser (Chrome: Google) verarbeitet die Aufnahme. Reicht der Hinweis im Einschalten-Fenster, brauchen Kunden-, Lead- und Vertriebsdaten eine zusätzliche Regelung (AVV, Drittlandübermittlung)? Oder Funktion für Kundenportal sperren?
- [ ] **Teilen mit Markentrix:** Geteilte Dateien liegen kurz im Zwischenspeicher des Browsers auf dem Gerät und werden nach dem Senden gelöscht. Genügt das als technische Maßnahme?


## Rechnungen ohne Steuernummer/USt-IdNr. (26.11.2026)
Das Portal stellt Rechnungen auch ohne Steuernummer oder USt-IdNr. aus (nur Warnhinweis, keine E-Rechnungsdaten). Zu klären: Ist das zulässig (§ 14 Abs. 4 UStG, Vorsteuerabzug des Empfängers, E-Rechnungspflicht), etwa für Gründer, deren Nummer noch aussteht? Gegebenenfalls Vermerk auf der Rechnung ergänzen.

## Staffelpreise und frei angelegte Pakete (neu)
- Staffelpreise (z. B. Monat 1: 149 €, Monat 2: 199 €, ab Monat 3: 249 €): Im Angebot und in der Rechnung müssen die Stufen klar benannt sein. Prüfen, ob die Darstellung für Unternehmerkunden ausreicht (Preisangabe, Laufzeit, Kündigung).
- Mindestlaufzeit je Paket (1, 3, 6, 12, 24 Monate): Kündigungsfristen und Verlängerung in den AGB regeln.

## AGB-Bestätigung und AGB-Versand (neu)
- Bestätigung der AGB durch den Inhaber bei der Anmeldung im Kundenportal (Haken, Version, Prüfsumme, Zeit, IP werden gespeichert): Reicht das als Einbeziehung der AGB? Aufbewahrungsfrist des Nachweises festlegen (Tabelle agb_zustimmungen bleibt beim Vertragsende erhalten).
- AGB als PDF im Anhang von Angebots- und Rechnungs-Mails sowie Link auf der Angebotsseite: Genügt das für die wirksame Einbeziehung vor Vertragsschluss?
- Neue AGB-Version: Kunden müssen erneut bestätigen. Prüfen, ob Änderungsmitteilungen vorab nötig sind.

- **Neuer Kunde aus Screenshot (Admin):** Das Bild (z. B. Impressum, Visitenkarte) geht zur Texterkennung an den KI-Anbieter (Anthropic), wird nicht gespeichert; nur die vom Büro geprüften Felder landen im Kunden. Prüfen: Auftragsverarbeitung/Drittlandübertragung, Datenschutzerklärung und Verarbeitungsverzeichnis, ob Daten aus fremden Impressen/Screenshots so verarbeitet werden dürfen.

## Fragebogen für neue Vertriebler (Migration 185)
- Der Fragebogen bewertet Antworten automatisch und schlägt eine Rolle (Setter/Closer) vor. Die Rolle setzt der Admin; es gibt keine automatische Zuweisung. Prüfen: Profiling/Art. 22 DSGVO, Information der Bewerber, Aufbewahrung und Löschung der Antworten (Offboarding).
- Fragetexte (Verkaufspsychologie, „Druck“-Antworten als schlechte Antwort) und die Einführungsregeln (Sperrliste, keine Garantien) auf Zulässigkeit und Wortlaut prüfen.

## Website-Check ohne Kontaktwunsch und Kampagnen „nur Schnittstelle“ (Migration 186)
- Jeder ausgefüllte Website-Check auf markentrix.de wird als Lead erfasst. Ohne Häkchen „Kontakt gewünscht“ steht er auf „consent_ausstehend“ (gesperrt, kein Anruf, keine Zuteilung, keine Nachfass-Aufgabe). Prüfen: Speicherung von E-Mail/Name ohne Kontaktwunsch, Datenschutzerklärung, Löschfrist (12 Monate).
- Die Kampagnen `website-check` und `google-ads` nehmen Leads auch ohne „Rechtlich geprüft“ an, weil die Einwilligung das Formular der Website einholt. Wortlaut dort prüfen.

## Double-Opt-In im Funnel, Bewerbungen, Passwörter (Migration 210)
- Wortlaut der Bestätigungsmail und der Bestätigungsseite; reicht der Nachweis (Zeit, IP, Browser) und wie lange darf er gespeichert werden? Bestätigungsmail selbst: zulässig ohne vorherige Einwilligung?
- Datenschutzhinweis auf der Bewerbungsseite (Art. 13) und feste Löschfrist von 180 Tagen für abgelehnte/offene Bewerbungen prüfen.

## Datenschutz-Anfragen für Kunden, Vertriebler-Rechnungen, Vertretung (Migrationen 211/212)
- Betroffenenanfragen: Aufbewahrungsfrist für Shop-Bestellungen (Richtwert 10 Jahre) und Umfang der Anonymisierung prüfen; Rollenverteilung Kunde (Verantwortlicher) und Markentrix (Auftragsverarbeiter) im AVV, Unterstützungspflicht. Aufbewahrungsdauer der erfassten Anfragen selbst offen (keine automatische Löschung).
- Vertriebler: Pflichtangaben auf der Rechnung, Kleinunternehmer/Umsatzsteuer, Scheinselbständigkeit, Gutschriftverfahren statt Rechnung (Steuerberater). Aufbewahrung der hochgeladenen Rechnungen (Richtwert 10 Jahre) und Löschung bei Ende der Zusammenarbeit klären.
- Vertretung: Vollmacht und Datenzugriff der Vertretung, Verschwiegenheit und AVV-Zugriffsregeln, Dokumentation der Freischaltung (Protokoll vorhanden).


## Sprechen statt tippen und Kundenstimmen (Dezember 2026)
- [ ] **Spracheingabe im Gesprächsbogen:** Die Erkennung läuft über den Browser (Google bzw. Apple). Dabei kann Sprache mit Angaben zu Leads (Personenbezug) an diese Anbieter gehen. Prüfen: Ist das zulässig, braucht es einen Hinweis oder eine Einwilligung des Vertrieblers, und muss der Lead informiert werden? Alternative: serverseitige Erkennung mit eigenem Anbieter und AVV.
- [ ] **Kundenstimmen:** Wortlaut der Einwilligung (`kundenstimmen.py`, EINWILLIGUNG), Veröffentlichung mit Name und Firma, Widerruf (Text wird gelöscht, Nachweis bleibt), Aufbewahrung des Nachweises. Vor dem Einschalten freigeben lassen.


## Bankverbindung der Vertriebler (Dezember 2026)
- [ ] **IBAN im Portal:** Speicherung verschlüsselt (`bankverbindung.py`), Einsicht durch Admin wird protokolliert. Prüfen: Rechtsgrundlage und Hinweis in der Datenschutzerklärung bzw. im Handelsvertretervertrag, Löschfrist nach Vertragsende (Steuer-/Buchungsaufbewahrung der Provisionsabrechnungen bleibt davon getrennt), Verzeichnis der Verarbeitungstätigkeiten.


## Persönlicher Provisionssatz (Dezember 2026)
- [ ] Abweichende Provisionssätze je Vertriebler müssen im jeweiligen Handelsvertretervertrag stehen (Ausgleichsanspruch § 89b HGB, Gleichbehandlung, Textform). Prüfen, ob die Vertragsvorlage Platz für einen individuellen Satz vorsieht.

## Galerie mit Fotos und Videos (Dezember 2026, Modul „galerie“)
- Bild- und Urheberrechte: Der Betrieb lädt eigene Fotos und Videos hoch. Reicht ein Hinweis in den Nutzungsbedingungen bzw. im Vertrag, dass er die Rechte besitzt und uns freistellt?
- Personen auf Fotos und Videos (Mitarbeiter, Kunden, Kinder): Einwilligung/Recht am eigenen Bild ist Sache des Betriebs. Soll das Portal beim Hochladen einen Hinweis zeigen?
- Auslieferung: Fotos und Videos kommen direkt vom Markentrix-Server, ohne Drittanbieter (kein YouTube/Vimeo). Datenschutzerklärung der Website: genügt der übliche Abschnitt zum Hosting, Server-Logdaten?
- Aufbewahrung: Videos und Fotos liegen in der Datenbank und in den täglichen Sicherungen. Löschen im Portal entfernt sie sofort aus der Datenbank, aus Sicherungen erst mit deren Ablauf (Löschkonzept/AVV).
- Barrierefreiheit (BFSG): Alt-Texte stammen aus Titel bzw. Beschreibung; Untertitel/Transkripte für Videos gibt es nicht. Reicht das für Kleinstunternehmen?
