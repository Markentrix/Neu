# App-Oberfläche: Umsetzung und Prüfstand

## Grundlage

Ausgangsbranch: `ux-ueberarbeitung`, Commit `0352a451d6ddc929435ba007f4fd47c3f73240b8`.
Der ursprünglich verlinkte Branch `server-paket` enthält die neue UX-Überarbeitung nicht.
Die UX-Version änderte Rollen und Abläufe, das zentrale Stylesheet jedoch nur minimal.

## Umgesetzt

- Gemeinsame App-Kopfzeile für Kunde, Vertrieb und Admin, mit aktuellem Bereich, Rollenbezeichnung, Bereichssuche, Benachrichtigungen und Darstellungswechsel.
- Gemeinsame visuelle Ebene für bestehende Unterseiten: Navigation, Typografie, Karten, Listen, Tabellen, Eingabefelder, Reiter und Dialoge.
- Mobile App-Navigation mit Safe-Area-Abständen, größeren Touch-Zielen und Platz für vorhandene Aktionsknöpfe.
- Rollenbezogene mobile Hauptnavigation für Setter und Closer dauerhaft, auch nach der Einarbeitung.
- Für die Büro-Kundenrolle eigene berechtigte Tabs statt des nicht freigegebenen Heute-Tabs.
- Durchsuchbares Verzeichnis ausschließlich aus den bestehenden Rollen- und Modulfiltern; doppelte Favoriten werden nicht doppelt gezeigt.
- Alte mobile Kopfzeile wird für die neue App-Hülle nicht mehr zusätzlich erzeugt.
- Onboarding-Hinweise bleiben auch auf mobilen Unterseiten sichtbar.
- Public Forms und eingebettete Website-Widgets laden das neue Stylesheet nicht.

## Funktionserhalt

Onboarding, gespeicherte Fortschritte, Pflichtbestätigungen, Rollenfilter, Geschäftsabläufe,
Preise, Verträge und Provisionsberechnung wurden nicht ersetzt. Bestehende Seiten-IDs,
API-Routen und Deep Links bleiben erhalten. Keine Datenbankmigration und keine neuen Rechte.

Die neue CSS-Datei wird auf den drei authentifizierten Einstiegsseiten nach der bisherigen
Komponenten-Datei geladen. Dies ist eine abgegrenzte gemeinsame Darstellungsebene, keine
Entfernung aller bisherigen komponentenspezifischen Styles. Eine vollständige Konsolidierung
der historisch gewachsenen CSS-Datei ist noch ausstehend.

## Nachgewiesene Prüfungen

`node --test tests/frontend/app-shell.test.cjs`: 11 Tests erfolgreich.

Geprüft mit den tatsächlichen Renderfunktionen und einer kleinen virtuellen DOM-Umgebung:
- Büro erhält keine unberechtigten Heute- oder Anfragen-Tabs.
- Onboarding-Routen und übergebene Onboarding-Inhalte bleiben erhalten.
- Gebuchte Module begrenzen die verfügbaren Kundenseiten weiterhin.
- Empfang erhält keine Inhaber- oder Finanzseiten.
- Suche dedupliziert, findet deutsche Begriffe und zeigt einen Leerzustand.
- Verzeichnis erzeugt keine zusätzlichen, unberechtigten Routen.
- Admin-Verzeichnis respektiert bestehende Rechte.
- Setter und Closer erhalten ihre rollenbezogenen Tabs vor und nach der Einarbeitung.
- Alle drei HTML-Einstiegsseiten laden die neue Darstellungsebene.

JavaScript-Syntax der geänderten Module mit `node --check` geprüft.

## Vorschau

`tests/frontend/app-preview.html` verwendet die tatsächlichen gemeinsamen Komponenten und
Styles mit gekennzeichneten Beispieldaten. Kunde, Setter, Closer und Admin sind wählbar;
eine 390-Pixel-Mobilansicht und helle/dunkle Darstellung sind enthalten.

`node tests/frontend/build-app-preview.cjs` baut daraus eine eigenständige HTML-Datei
unter `docs/preview/Markentrix-App-Vorschau.html`, inklusive bestehender Schriften und Logo.
Die Vorschau ersetzt keine angemeldete Produktansicht und führt keine produktiven Schreibaktionen aus.

## Offene Abnahme vor Merge/Deployment

Die Browserversuche konnten die lokale Vorschau nicht erreichen (Timeout auf Loopback;
auch der Dateiaufruf lieferte keinen bestätigten gerenderten Zustand). Deshalb keine
abgeschlossene visuelle Abnahme, keine geprüften Screenshots und keine Behauptung einer
vollständigen Live-Funktionsprüfung.

Erforderlich bleiben:
- Angemeldete echte Ansichten aller drei Rollen prüfen, inklusive Erstlogin und offenem Onboarding.
- Sichtprüfung bei 360, 390, 768, 1280 und 1440 Pixeln; helle und dunkle Darstellung.
- Lange Firmennamen, umfangreiche Listen, Kalender, Formulare und Bildschirmtastatur testen.
- Tastaturbedienung, Fokusführung der bestehenden Dialoge und Kontraste im Browser abnehmen.
- Bestehende Backend-/Integrationstests in der vollständigen Projektumgebung ausführen.
- Benachrichtigungen, Datensatzsuche und bestehende App-Funktionen im Zusammenspiel prüfen.

Der Änderungsstand ist zur Review vorgesehen. Kein Merge und kein produktives Deployment durchgeführt.
