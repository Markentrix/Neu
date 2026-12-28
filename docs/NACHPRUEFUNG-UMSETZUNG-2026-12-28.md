# Nachprüfung 28.12.2026: Befund → Status

Grundlage: „Markentrix_Nachpruefung_2026-12-28.md“ und CSV (94 Seiten) vom Nutzer. Jeder Befund wurde gegen den aktuellen Code geprüft.

| Nr. | Befund | Status | Nachweis / Rest |
|---|---|---|---|
| P1-1 | Feiertags- und Freitagssperre wirkt nicht auf den verwendeten Buchungskalender | **Nur im Portal lösbar, OFFEN** | Der Kalender ist der externe Portal-Baustein `portal.markentrix.de/static/js/erstgespraech.js`. Der Auftrag steht in `docs/PORTAL-AUFTRAG-TERMINKALENDER-2026-12-28.md` (Slots begrenzen und den Buchungs-POST serverseitig prüfen). Die Website kann das nicht beheben, ohne die Termine nur auszublenden. |
| P1-2 | ROI-Button übergibt falsches Paket | **Behoben** | `/kontakt?anliegen=…&vergleich=…&ergebnis=…&anrufe=…`: Agent einzeln bleibt „Agent einzeln“, Stufe-Vergleich führt zu „Stufe Immer erreichbar“, negatives Ergebnis zu „Noch unklar, bitte beraten“ (Button „Ergebnis im Erstgespräch besprechen“). Die Nachricht im Formular wird aus festen Bausteinen vorbelegt und ist änderbar. Browser-Test mit 3 Fällen. |
| Zusatz | Gewinnschwelle „nicht erreichbar“ bei Werten über dem Eingabebereich | **Behoben** | Es steht der errechnete Wert samt Hinweis „außerhalb des Eingabebereichs von bis zu 50“. |
| 3 | Social: Leistungsumfang unbestimmt | **Entschieden und umgesetzt (28.12.2026)** | 30 eigene Inhalte, Videos nach Absprache, Community-Management nur Social Plus, Bilder mit KI plus Kundenfotos, Monatsplan vorab freigeben, monatlicher Kurzbericht. Preise unverändert. OFFEN: Zahl der Korrekturschleifen, Videozahl, Beiträge je Plattform. |
| 4 | Google Ads: Messung/Bericht/Übergabe im Angebot statt im Paket | **Entschieden und umgesetzt (28.12.2026)** | Kampagne mit Betreuung: Erfolgsmessung (Formular, Telefon- und WhatsApp-Klicks), Bericht nach 4 Wochen, danach pausiert bis zur Weiterbetreuung. Preise unverändert. OFFEN: Tracking bei „ohne Betreuung“ (249 €), Berichtsform. |
| 5 | Logo/CI-Angebot erweitert | **Bestätigt** durch Christian (Angebot auf Anfrage, exklusive Nutzungsrechte); juristische Prüfung OFFEN. |
| 6 | Website-Check zeigt keine negativen Einzelbefunde | **Behoben (28.12.2026, Entscheidung Christian)** | Die drei wichtigsten offenen Punkte (hohes Gewicht zuerst, höchstens zwei je Bereich) erscheinen mit Beschreibung und Empfehlung im Ergebnis und in der Kurzfassung per E-Mail. Alle weiteren Befunde bleiben im internen Bericht und werden im Erstgespräch besprochen. Mit echtem PHP gegen eine absichtlich schwache Testseite geprüft. OFFEN: Aufbewahrungsdauer der internen Mail; Test mit echtem SMTP. |
| 7 | Portal-Nachweis ohne echte Demo | **OFFEN** | Braucht anonymisierten echten Ablauf oder eine Aufnahme von Christian. |
| 8 | SEO-Inhaltstiefe; „SEO Celle“ passt nicht zu Suchintention „SEO-Agentur“ | **Teilweise behoben** | Christian: Markentrix betreut Kunden auch langfristig mit SEO. Die Aussage „keine laufende SEO-Betreuung“ wurde auf 9 Seiten und in `llms.txt` ersetzt durch „auf Anfrage als eigenes Angebot, nicht im Festpreis der drei Stufen; Umfang und Preis im schriftlichen Angebot“. Keine Preise, keine Leistungsliste erfunden. Tiefere Inhalte brauchen echte Belege (Projekte, Kennzahlen mit Freigabe). |
| Startseite | Hero-Erklärung zu lang | **Behoben** | Kürzerer Einleitungssatz plus drei Nutzenpunkte. |
| Messung | Core Web Vitals, reale Geräte, Ende-zu-Ende-Formular | **OFFEN** | Nach Livegang messen. |

## Entscheidungen für Christian

**Social (Befund 3):** Gesamtzahl eigenständiger Inhalte? Veröffentlichungen je Plattform (Crossposts ja/nein)? Anzahl Videos/Reels? Ausgangsmaterial (Kunde liefert Fotos oder Markentrix)? Anzahl Korrekturschleifen? Freigabeablauf? Auswertung (Bericht, Rhythmus)? Community-Management enthalten oder Zusatz? Reels, lokales Targeting: Paket oder Zusatz?

**Google Ads (Befund 4):** Welche Erfolgsmessung wird im Festpreis eingerichtet (Conversion-Tracking für Formular/Anruf)? Welchen Bericht erhält der Kunde und wann? Was passiert nach den 4 Wochen: übergeben, pausiert oder separat weiterbetreut?

**Laufende Betreuung (entschieden 28.12.2026 durch Christian):** SEO und GEO, Pflege des Google-Profils und ein Blog mit drei Beiträgen pro Monat, als eigenes Angebot auf Anfrage. OFFEN: Preis, Laufzeit, Berichte, was „Pflege des Profils“ konkret umfasst (Beiträge, Antworten auf Rezensionen), Ablauf der Freigabe der Blogbeiträge. Auf der Website steht nur „auf Anfrage als eigenes Angebot, nicht im Festpreis der drei Stufen; Umfang und Preis im schriftlichen Angebot“.

**Website-Check (Befund 6), Vorschlag:** Zwei bis drei offene Punkte mit höchster Wirkung samt kurzer Maßnahme im Ergebnis zeigen, die vollständige Liste weiter per E-Mail. Aufwand: `check.php` (Antwort um `top` erweitern), `initCheck()`, Datenschutztext. Test nur mit Staging-PHP.
