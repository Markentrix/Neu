# Markentrix Masterclass V4.1 – Umsetzung und Abnahme
Stand: 26.12.2026 · Ausgangsstand: `394b8ae758a0f453975323237125b3f066e6590e` (`claude/hopeful-bell-fov3tm`).

## Umsetzung nach der unabhängigen V4-Prüfung

1. **Texte:** Startseite und Mittelstand konkretisieren Website, Portal, Rollen und die je Stufe verfügbaren Kanäle. Leistungshubs Marketing, SEO/GEO, Corporate Identity und Webdesign unterscheiden Arbeitsaufgaben, Grenzen und belegte Projekte. Keine neue Kundenzahl, Bewertung, Frist, Vertragsbedingung oder Wirkungsgarantie.
2. **Gestaltung:** Mittelstand mit zugänglicher Rollenliste, bestehender ausdrücklich fiktiver Portalansicht und redaktionellen Zeilen statt mehrfacher Dreierkarten. SEO/GEO zeigt eine ausdrücklich beispielhafte Suchfrage, CI ein bestehendes Kundenprojekt. Marketing behält den Ablauf, nutzt aber redaktionelle Problemzeilen. Mobile CSS bricht Inhalt einspaltig um. Echte Browserprüfung OFFEN.
3. **Preise:** transparente Einleitung vor dem Gespräch; drei tatsächliche Stufen behalten. Vergleichende Spalten, feine Trennlinien, keine dekorativen Häkchenkreise in den Stufen, beschriftete Listen. Preis-, Mengen-, Vertrags- und Zahlungsinhalte außerhalb der Einleitung byte-/textgeprüft unverändert.
4. **Blog:** Alle 17 Artikel geprüft, elf Einleitungen konkretisiert, sechs sinnvolle Einleitungen behalten. 200 Wörter/Minute, aufgerundet; H1, Lead, Artikel, Praxisabschnitt und FAQ zählen; TOC, Metadaten, Quellen und UI nicht. Build liefert Artikel/Übersicht aus derselben Berechnung; keine doppelt manuell gepflegten Zeiten. Die Lesezeit bleibt eine Schätzung, keine Nutzerstudie.
5. **Startseite:** H1 mit Webdesign, Celle und Mittelstand; bisheriger Markenclaim steht separat. Bestehende Buchung bleibt primär, bestehendes Ziel `/preise#stufen` sekundär im Hero. Projekte sind weiterhin im Referenzabschnitt verlinkt.
6. **Datumsangaben:** V4 hatte 90 von 93 Quelldateien, 85 von 88 Sitemap-Einträgen auf 26.12.2026 gesetzt. Inhaltlich bloß umformulierte Einleitungen FAQ, Leistungsumfang, Prozess, Seitenübersicht und Sicherheit erhalten ihre nachweislichen Daten 02.12.2026 zurück; `dateModified` passend gesetzt. Bestehende AGB-/Datenschutzlinks in den Einleitungen wieder hergestellt. Materielle Änderungen (u. a. Portal-Paketabgrenzung, neue Anfragewege, Artikelpraxis, neue Darstellung) behalten ihren nachvollziehbaren Änderungsstand. Jetzt 85/93 bzw. 80/88 am 26.12.; URL-Menge unverändert. Kein künstliches Aktualisierungsdatum.
7. **Bilder:** vorhandene ElbDetail-Screenshots ohne KI-Neugenerierung zugeschnitten (Desktop 1200×600, 900×450, 600×300; mobil 720×1040, 360×520). Kein sichtbarer Kunden-Eurobetrag; mobile Momentaufnahme zeigt keine veraltete Tagesverfügbarkeit. Dateinamen und Seitenziele erhalten, HTML-Maße angepasst. Originale bleiben im V4-Commit. Bestehendes Porträt und bewilligtes Referenzmaterial behalten. Neue echte Arbeits-/Kundenfotos: OFFEN (Aufnahme und Freigabe). Keine Ersatz-Stockfotos.
8. **Analytics:** V4-Ereignislogik und Consent unverändert; Anleitung unten. Keine Änderungen an produktiver GA4-/Ads-Konfiguration ohne überprüfbaren Zugriff/Abnahme.
9. **Branchen-URLs:** Google-URL-Prüfung am 26.12. erneut ausgeführt: Arztpraxis 404 (letzter Crawl 25.12.), Gastronomie 404 (letzter Crawl 26.12.). In V4 nicht vorhanden; historische Impressionen 264/191 laut vorheriger Bewertung. Keine pauschale Weiterleitung und keine Änderung der festgelegten URL-Menge. OFFEN: strategische Freigabe und originale Inhalte. Bei fortbestehendem Angebot dieselbe Adresse mit eigenständigem Inhalt wiederherstellen (separate Freigabe für Sitemap), bei echter gleichwertiger Nachfolgeseite 301, sonst 404 belassen. Keine Weiterleitung auf die Startseite ohne inhaltliche Entsprechung.
10. **Staging:** konkrete Matrix unten. Keine echten Anfragen, Terminbuchungen oder Kundendaten in der Live-Umgebung ausgelöst.

## Ergebnis der Regressionstests (lokaler Build)

- `MX_TODAY=2026-12-26 python3 tools/qa.py`: 94 Seiten, 0 Fehler, 3 bekannte Hinweise zu Zierbildern (lp/webdesign-celle, lp/website-check, referenzen).
- `python3 tools/keyword_check.py`: 22 Ziel-Suchbegriffe, 0 Lücken.
- `python3 tools/tests/masterclass-static.py`: 94 HTML-Dateien, 0 Fehler Assets/Labels/IDs/alt/JSON-LD.
- `python3 tools/tests/masterclass-release.py`: 94 HTML-Dateien, 72 FAQ-Seiten, 352 FAQ-Fragen, 17 Artikel, 40 optionale Rückrufstrecken, 88 Sitemap-URLs, 0 Fehler.
- `node tools/tests/masterclass-logic.mjs`: PASS für Consent, Attribution, HTTP-/JSON-Szenarien, Timeout, Buchungs-Fallback, verzögertes Widget, CTA und URL-Redaktion; isolierte VM, keine echte PHP-/SMTP-Antwort.
- `python3 tools/tests/masterclass-v41.py ../masterclass-v4-review`: 0 Fehler; 17 synchronisierte Lesezeiten, exakte Sitemap- und HTML-Pfadmengen, Titel, Canonicals, Robots, Preis-/Leistungsbedingungen außerhalb der Einleitung, geschützte Backend-/Consent-/JS-Dateien; neue Hero- und Rollenfunktion im HTML, Bildmaße.
- Originalbilder und korrigierte Ausschnitte visuell geprüft. Playwright-Ausführung versucht, Chromium-Launcher meldet fehlende ausführbare Datei `/usr/lib/chromium/chromium`. Browser-/axe-, Kontrast-, Touch-, Fokus-, Zoom- und Reflow-Abnahme nicht bestanden/fehlgeschlagen behauptet: **MANUELL PRÜFEN** (Test konnte nicht starten). Claudes axe-Ergebnis für V4 ist nicht automatisch ein Ergebnis für V4.1.

## GA4 – Umstellung und Abnahme
1. Aktuellen Stand der Schlüsselereignisse und Ads-Importe als Export/Screenshot festhalten; Zeitpunkt der produktiven Einführung dokumentieren (OFFEN bis Rollout).
2. In https://analytics.google.com/ die Markentrix-Property wählen. Verwaltung → Datenanzeige → Ereignisse. Nach verifizierter Testannahme `generate_lead` als Schlüsselereignis markieren. Ist es noch nicht sichtbar, erst im richtigen Stream/DebugView testen.
3. `mx_form_attempt`: validierter Absendeversuch; `mx_form_accepted`: angenommene Übermittlung aller Formulararten; `generate_lead`: Backend-Annahme bei Rückruf, Erstberatung, Kontaktformular bzw. bestätigte Terminbuchung. `mx_booking_confirmed` darf nicht zusätzlich als zweiter Gesamtlead summiert werden. `mx_website_check_bericht_accepted`: Berichtsanfrage (separat). `phone_click`, `mail_click`, `whatsapp_click`: Interesse, keine bestätigte Anfrage. `form_submit` kann durch GA4 Enhanced Measurement unabhängig entstehen; nicht mit echten Anfragen gleichsetzen.
4. Vorhandene Schlüsselereignisse mit reinen Versuchen/Klicks nur nach Prüfung von Berichten und Ads-Importen abwählen. Keine automatischen historischen Überschreibungen; Berichte vor/nach tatsächlicher Einführung getrennt rechnen. Kein Ereignis aus `mx_form_attempt` zu `generate_lead` duplizieren.
5. Tag Assistant/DebugView im Staging mit Einwilligung prüfen. Ablehnung: keine optionalen Tracker. Erfolg: genau ein erwartetes Lead-Ereignis, Fehler/Timeout/abgelehnter JSON-Erfolg: kein Lead. Keine Anfragedaten (Name, E-Mail, Telefon, Nachricht, Termintext) in GA4. Checkliste/Bewerbung/Bericht nicht als Sales-Lead zusammenfassen. Tatsächliche Vertriebsqualifikation separat im CRM auswerten.
6. Erst nach fachlicher Abnahme ggf. Google Ads-Conversion-Importe aktualisieren, vorhandene Kampagnenstrategie und Doppelzählung prüfen.
Offizielle Anleitungen: https://support.google.com/analytics/answer/13128484 und https://support.google.com/analytics/answer/7201382 .
**OFFEN:** echte Property-Konfiguration, Definition der qualifizierten Leads im CRM, Ads-Importe, Produktions-Rollout.

## Staging-Abnahme (BLOCKED bis zu den P0/P1-Freigaben)
Nur freigegebene Staging-URL, isolierter Testdatensatz und Test-E-Mail-Adressen; keine unaufgeforderten Live-Tests. Jede Zeile mit Zeitpunkt, Gerät, Soll/Ist, PASS/FAIL und Beleg dokumentieren.

| Priorität | Prüfung | Soll | Status |
|---|---|---|---|
| P0 | Build/Links/Assets/JS-Logik | lokale Gates grün | PASS statisch/VM |
| P0 | PHP-Annahme, Kontakt und Rückruf, Fehler/Timeout/Spam | echte Annahme erst HTTP-Erfolg mit JSON ok:true; keine Erfolgsmeldung bei Fehler; Server-Validierung ohne Unternehmerbestätigung | MANUELL PRÜFEN |
| P0 | SMTP | Empfang beim vorgesehenen Team; erwartete Bestätigung nach realer Übermittlung, keine Doppelmail | MANUELL PRÜFEN |
| P0 | Website-Check (Kurzfassung und Bericht) | Kurzfassung ohne Kontaktdaten; Bericht nach Annahme; keine falsche Erfolgsmeldung | MANUELL PRÜFEN |
| P0 | Übergabe an Portal-CRM | nur bestehender Weg quelle=Website-Check, Header X-MK: 1 serverseitig, genau ein Testdatensatz; andere Formulare nutzen unveränderten vorgesehenen Weg | MANUELL PRÜFEN |
| P0 | Kalender | Verfügbarkeit, echte Testbuchung, Rückgabe/Bestätigung, Wiederholung, Stornierung und Freigabe des Testslots | MANUELL PRÜFEN |
| P0 | Keine optionalen Tracker ohne Einwilligung und nach Widerruf | Netzwerk prüfen, ungültige/alte Consent-Werte und Widerruf testen | PASS VM; MANUELL Browser |
| P0 | Impressum/Datenschutz und keine neuen unbelegten Behauptungen | alle Pflichtlinks vorhanden, keine erfundenen Nachweise | PASS statisch; Fakten/Verträge MANUELL |
| P0 | Navigation, Haupt-CTA, Tastatur | Mobilmenü, Escape, Dialogfokus/Rückgabe, Kontakt/Preise, Touch und Tastatur | MANUELL PRÜFEN |
| P1 | Conversion-UX | CTA/URLs konsistent, klarer Preiszugang, Kontaktabschnitte, tatsächlicher Erfolg und Fehler | PASS HTML, MANUELL Browser |
| P1 | Accessibility | lang, Landmarken, Labels, Struktur, alt und IDs; axe WCAG AA, sichtbarer Fokus, Kontraste, Touch, 200 % Zoom, Reduced Motion, Screenreader | PASS statische Teilprüfungen; MANUELL |
| P1 | SEO/Local/GEO | Titel, Canonical, Robots, 88-URL-Menge, strukturierte Daten, Keyword-Zuordnung, NAP und lokale Leistungen; reale Indexierung/OG | PASS statisch; MANUELL Live |
| P1 | Consent & Datenschutz | Requests/Storage inventarisieren, Ablehnung, Zustimmung, Widerruf, keine PII in Tracking, reale Anbieter/Verträge/Löschung, KI-Transparenz/BFSG-Anwendbarkeit | MANUELL PRÜFEN |
| P1 | Performance | Bilder responsive/maßhaltig, lokaler Font, keine neuen externen Skripte; Lab-Messung, reale CWV p75 (LCP ≤2,5 s, INP ≤200 ms, CLS ≤0,1) getrennt | PASS Asset-Teilprüfung; MANUELL Messung |
| P1 | Security/Deployment | HTTPS, CSP/HSTS/Headers, Servervalidierung, Rate-Limit, 404/500, keine sensiblen Daten in URL/Logs | MANUELL PRÜFEN |
| P2 | Gestaltung | Preisvergleich, neue Rollen-/Suche-Module, echte Bildausschnitte; keine abgeschnittenen Inhalte und keine dekorative Wiederholung | PASS Quellcode, MANUELL visuell |

### Browser-Matrix zum Nachholen
Mit vorhandener freigegebener Playwright-/Chromium-/axe-Installation die Programme in `tools/browser_tests/` nach Kopfzeile ausführen: `masterclass.mjs` (360, 390, 768, 1024, 1366, 1440, 1920 px), `axe-alle-seiten.mjs` (390/1440, alle anwendbaren Seiten), `einwilligung.mjs`, `tracking.mjs`, `formulare.mjs`, `formular-bewerbung.mjs`, `website-check.mjs`. Echte iOS/Safari- und Android/Chrome-Geräte, Chrome/Edge-Desktop, NVDA/VoiceOver, 200 % Zoom, Keyboard und Reduced Motion ergänzen. Keine Installation oder Konfigurationsänderung ohne Freigabe; kein Test an Produktiv-Daten.

**Release-Status: BLOCKED (Staging-P0/P1 offen).** V4.1 lokal statisch fertig und regressionsgeprüft. Nicht automatisch veröffentlichen/mergen, solange die offenen Funktions-, Geräte- und Trackingprüfungen nicht bestanden sind. Originalversion als Rückfallstand erhalten.
