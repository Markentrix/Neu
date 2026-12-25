# Strategische Neuausrichtung: Mittelstand first (Stand 25.12.2026)

Grundlage: Vorgabe von Christian vom 25.12.2026 („Strategische Neuausrichtung – Mittelstand first“). Sie hat Vorrang vor abweichenden Zielgruppen im früheren Master-Prompt. Dieses Dokument hält fest, **was übernommen, was umgesetzt und was noch offen ist**. Nichts davon ist eine Zusage zu Ranking, Anfragen oder Rechtssicherheit.

## 1. Übernommene Vorgaben
| Bereich | Vorgabe | Stand |
|---|---|---|
| Zielgruppe (ICP) | Etablierte, oft inhabergeführte Mittelständler, etwa 10 bis 250 Mitarbeiter, Größe nur Orientierung | übernommen; Startseite und `/mittelstand` sprechen sie an |
| Entscheider | Geschäftsführung, Inhaber, Marketing-, Vertriebs-, kaufmännische Leitung, Digitalisierung | Sprache der Startseite auf Nutzen für das Unternehmen ausgerichtet; `docs/SPRACHREGELN-ENTSCHEIDER.md` gilt weiter |
| Positionierung | „Marketing und Digitalisierung für den Mittelstand“, Claim „Mehr Anfragen. Weniger Aufwand.“ bleibt | Startseite: Zeile über der H1 und Unterzeile; **finale Positionierung nicht durch Wettbewerbsanalyse validiert (OFFEN)** |
| Fünf Kompetenzbereiche | Web & Digital Experience · Performance Marketing · SEO & GEO · KI & Automatisierung · Branding & Kommunikation | Startseite zeigt die fünf Bereiche, verlinkt nur auf **bestehende** Seiten |
| Design | Corporate-Editorial: Typografie, Weißraum, ruhiger Kopfbereich, keine automatische Rotation | Stand der V2 von Christian (Kopfbereich, Fokusmarkierung, Projektauswahl nur per Klick) übernommen |
| Conversion | Erstgespräch primär, Website-Check sekundär, Qualifizierung ohne Hürde | Kontaktformular um drei **optionale** Felder erweitert (siehe 3) |
| Preise | Keine Änderung verbindlicher Preise oder Bedingungen | **nicht geändert** |
| Kleine Betriebe | dürfen angesprochen werden, bestimmen nicht die Markenwahrnehmung | Handwerker-/Werkstatt-Seiten bleiben, die Startseite führt mit dem Mittelstand |

## 2. Was ich NICHT auf die Seite gesetzt habe (Quelle fehlt oder kein Angebot)
Die Vorgabe nennt Leistungen, die Markentrix heute nicht anbietet oder nicht belegt. Sie stehen **nicht** auf der Seite, bis Christian sie freigibt:
- **Meta Ads** und **B2B-Leadgenerierung** als Kampagnenleistung (heute: Google Ads, Social-Media-Betreuung einzeln buchbar)
- **Individuelle Webentwicklung**, **individuelle Schnittstellen**, **Vertriebsautomatisierung**, **Prozessautomatisierung** über die vorhandenen Agenten hinaus
- **Markenstrategie, Grafikdesign, Werbemittel, klassische Werbekampagnen** (heute: Corporate Identity mit Logo, Farben, Schriften)
- **Marketing-Potenzialanalyse**, **Digitalisierungsberatung**, **Analysebericht** als eigene Angebote (heute: Erstgespräch, Website-Check)
- **Branchenseiten** für Industrie, Maschinenbau, Großhandel, Logistik, Immobilien, Wohnmobil/Caravan: Es gibt dazu keine Referenzen und keine eigenen Inhalte. Vorgabe verbietet massenhaft duplizierte Branchenseiten. Vorschlag: höchstens eine Seite je Branche mit echten Fachinhalten, erst wenn eine belegbare Erfahrung oder Referenz vorliegt.
- **Kennzahlen, Referenzen, Zitate, Betriebsgrößen von Kunden**: keine erfunden. Referenzen heute: ElbDetail, Pony Club Lila, Anadolu Market (alle klein bis mittel), 11 Google-Bewertungen. Das stützt „Mittelstand mit mehreren hundert Mitarbeitern“ **nicht**.

## 3. Umgesetzt am 25.12.2026
1. **Startseite**: Zeile „Marketing und Digitalisierung“, Unterzeile mit Claim und Positionierung, neuer Abschnitt „Fünf Kompetenzbereiche“ (nur Überschriften verlinkt), Optik der V2.
2. **Kontaktformular**: drei optionale Auswahlfelder: Größe des Unternehmens (bis 9 · 10 bis 49 · 50 bis 249 · 250 und mehr), Branche (Liste der priorisierten Branchen plus „Sonstige“), Zeitraum („Wann soll es losgehen?“). Kein Pflichtfeld. `static/api/anfrage.php`: `mitarbeiter` in Reihenfolge und Feldnamen aufgenommen (`branche` und `zeitplan` gab es schon). **Investitionsrahmen bewusst nicht abgefragt** (Preise nur auf `/preise`, zusätzliche Hürde); die Rolle wird schon abgefragt.
3. **Lead-Qualität im Portal**: die Felder kommen in der internen Mail an. **OFFEN:** Ob das Portal sie in der Ansicht anzeigt und nach Größe/Branche filtern kann, ist nicht geprüft (Portal-Backend liegt nicht im Repository).

## 4. Keyword-Cluster (Rechercheansätze, NICHT validiert)
Ich habe keinen Zugriff auf Suchvolumen, Wettbewerb oder Search-Console-Daten (Ahrefs, Similarweb und Supermetrics sind in dieser Sitzung nicht angemeldet). Die folgenden Begriffe sind deshalb **nur Kandidaten**. Vor einer Zielseite: Suchvolumen, Wettbewerb, Intention und wirtschaftliches Potenzial prüfen.

| Cluster | Begriffe | Vorläufige Zielseite | Zustand |
|---|---|---|---|
| Agentur Mittelstand | marketing agentur mittelstand, digitalagentur mittelstand, online marketing mittelstand | `/mittelstand` | offen |
| Web B2B | webdesign für mittelständische unternehmen, b2b webdesign agentur, website relaunch mittelstand | `/leistungen/webdesign`, `/leistungen/website-relaunch` | offen |
| Performance | performance marketing mittelstand, b2b marketing agentur, b2b leadgenerierung, google ads agentur b2b | `/leistungen/marketing`, `/leistungen/marketing/google-ads-lokal` | offen (Leadgenerierung ist kein Angebot) |
| SEO | seo agentur mittelstand | `/leistungen/seo-geo` | offen |
| KI | ki automatisierung mittelstand, digitalisierung mittelständischer unternehmen, vertriebsautomatisierung b2b | `/leistungen/ki-automatisierung` | offen (Vertriebsautomatisierung ist kein Angebot) |
| Branche | marketing für industrieunternehmen, marketing für maschinenbau | keine Seite | **nicht anlegen**, bis Erfahrung belegt ist |
| Region | marketing agentur celle, marketing agentur niedersachsen | `/` bzw. `/leistungen/marketing` | offen |

**Entscheidung offen:** Die Startseite trägt weiter „webdesign celle“ in Title und H1-Zeile (Prüfung `keyword_check.py`), damit bestehende Platzierungen nicht verloren gehen. Ein Wechsel auf „Marketing Agentur …“ ist erst nach Validierung sinnvoll.

## 5. Vorschläge für größere Projekte (nur Vorschlag, nicht auf der Seite, keine Preise)
- **Mittelstandsprojekt**: Website, Kundenportal, Agent und Kampagne als abgestimmtes Gesamtprojekt mit festem Projektplan und Freigabepunkten, Angebot nach Erstgespräch.
- **Laufende Partnerschaft**: Betreuung mit festen Quartalsterminen und einem Bericht zu Anfragen und Sichtbarkeit (Messgrundlage: `docs/MESSUNG.md`).
- **Mehrere Standorte oder Gesellschaften**: Angebot nur schriftlich (steht schon so in den Hinweisen zu den Stufen).
- Vor Aufnahme auf die Seite: Leistungsumfang, Preisrahmen, Vertrag und Haftung festlegen (Christian), rechtlich prüfen.

## 6. Wettbewerbsanalyse und Designziele: OFFEN
- Keine Wettbewerbsanalyse durchgeführt (kein Zugriff auf Daten; ohne sie bleibt die Positionierung unvalidiert).
- „Hochwertige Unternehmensfotografie“ und „authentische Referenzen“ brauchen echtes Material (`docs/FOTO-AUFNAHMELISTE.md`). Ohne Fotos wirkt die Seite nicht wie eine große B2B-Agentur, daran ändert Layout wenig.
- „Professionelle Datenvisualisierung“: Es gibt keine belegten Kennzahlen, die man darstellen könnte. Nichts erfunden.

## 7. Prüffragen je Seite (ehrliche Einschätzung, 25.12.2026)
| Seite | Ernst genommen von GF eines größeren Betriebs? | Hauptlücke |
|---|---|---|
| Startseite | teilweise: Sprache und Struktur passen, Belege (Referenzen, Zahlen, Fotos) fehlen | Referenzen sind klein; keine Kennzahlen; keine Unternehmensfotos |
| `/mittelstand` | gut: eigene Seite für Teams und Abteilungen | gleiche Beleglücke |
| `/preise` | transparent, aber Festpreis-Stufen wirken für große Projekte zu klein | Rahmen für Großprojekte fehlt (Abschnitt 5) |
| `/leistungen/*` | sachlich und verständlich | Nutzen für das Unternehmen teils noch aus Sicht der Leistung beschrieben (`docs/SPRACHREGELN-ENTSCHEIDER.md`) |
| Branchenseiten (Handwerk, Werkstatt, B2B) | passend für kleine Betriebe, nicht für Industrie | keine Industrie-Referenzen |
| Regionalseiten | lokal sinnvoll | nicht Mittelstand-spezifisch |
| Blog | fachlich, aber auf kleine Betriebe zugeschnitten | Themen für Geschäftsführer fehlen (Vorschlag: Digitalisierung, Messbarkeit) |
Die Aussage „Markentrix unterscheidet sich erkennbar von durchschnittlichen Agenturen“ ist **belegbar nur** durch persönliche Betreuung, Festpreis, Monatsrate ab Livegang und Kundenportal-Login, nicht durch Größe oder Branchenreferenzen.

## 8. Nächste Schritte (Entscheidung Christian)
1. Welche der in Abschnitt 2 genannten Leistungen werden tatsächlich angeboten? Erst dann Seiten schreiben.
2. Search-Console-Export hochladen: dann Cluster aus Abschnitt 4 gegen echte Impressionen prüfen.
3. Referenzen und Fotos mit Mittelstandsbezug beschaffen (Kundenzustimmung nötig).
4. Rechtliche Prüfung der neuen Formularfelder (Datenschutz: zusätzliche optionale Angaben, Hinweistext) und der Texte.
