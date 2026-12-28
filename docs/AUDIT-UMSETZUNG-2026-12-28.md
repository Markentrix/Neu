# Umsetzung Detailaudit vom 28.12.2026

Jeder Befund wurde am aktuellen Code geprüft. Status: **umgesetzt**, **schon behoben** (nicht erneut geändert), **OFFEN** (fehlende Fakten oder Entscheidung), **nicht umgesetzt** (mit Grund).

| Befund | Status | Was |
|---|---|---|
| Positionierung: inhabergeführte Unternehmen statt „Mittelstand“ | umgesetzt | H1, Meta-Description, Lead, Branchen-Absatz der Startseite. `/mittelstand` bleibt für mehrere Teams. Abweichung von `docs/MITTELSTAND-STRATEGIE.md` ist Christians neuere Vorgabe. |
| Startseite: Nutzen vor Technik, Preisorientierung | umgesetzt | Neuer Lead, Preiszeile im Kopf, Angebotsabschnitt mit den drei Stufenpreisen, FAQ mit drei Fragen, Reihenfolge: Projekte → Angebot → Ablauf → Portal. `tools/qa.py` Prüfung 4c prüft statt Verbot jetzt, dass jeder Betrag auf der Startseite wortgleich auf `/preise` steht. |
| Referenzen: wiederholte „Kennzahlen nur mit Freigabe“ | umgesetzt | Ein Hinweis statt drei; Abschnitt „Zahlen nur mit Freigabe“ entfernt. |
| Referenzen: Vorschaubilder uneinheitlich / abgeschnittener Text | umgesetzt | Einheitliches Format 3:2, Beschnitt rechts (links oben bleibt sichtbar). |
| ElbDetail: Fallstudie dünn | umgesetzt | Block „Auf einen Blick“ (Ausgangslage, Entscheidungen, Umsetzung, Nachweis) nur aus vorhandenen Angaben der Seite. Keine Messwerte, keine Zitate. |
| Portal-Seite: Beispiel | schon vorhanden | Beispielansicht mit fiktiven Daten und „Beispielablauf, frei erfunden“ sind bereits gekennzeichnet. |
| Logo-Seite widerspricht sich | umgesetzt (neu entschieden) | Christian: Markentrix entwickelt Logos und Corporate Identity. Alle Aussagen „erstellt keine Logos“ entfernt (Logo-Seite, Hub, FAQ samt Schema, Blog, Leistungsumfang, llms.txt, Kontaktformular-Auswahl), jetzt „auf Anfrage als eigenes Angebot, nicht im Festpreis“. Adresse passt wieder zum Inhalt. **OFFEN:** Preis, Umfang, Ablauf, Nutzungsrechte. |
| Social Plus „30 Beiträge auf fünf Plattformen“ unklar | umgesetzt (Text) | Hinweis: Beiträge je Plattform, Videoformate und Korrekturablauf stehen im schriftlichen Angebot. Preis 399/599 € unverändert. |
| Google Ads: Umfang unklar | umgesetzt (Text) | Hinweis: Tracking, Auswertung und Weiterführung nach 4 Wochen stehen im Angebot. 249/399 € unverändert. **OFFEN:** konkrete Festlegungen (Christian). |
| „Website, Agent und Google“ (Preise) | umgesetzt | „Google-Unternehmensprofil“. |
| Website-Check: „einmal abrufen“ | umgesetzt | Widget nennt jetzt Startseite, robots.txt, Sitemap, llms.txt, Fehlerseite, bis zu drei Stichproben; Speicherung getrennt benannt. |
| ROI-Rechner: Abschlussquote, Rettungsquote, Einrichtungskosten, Annahmen | umgesetzt | Neue Eingaben, Vergleichsbasis (Agent einzeln / Stufe gegenüber Auftritt), Verteilung der Einrichtung auf 12/24/36 Monate, drei Szenarien, Gewinnschwelle, offene Rechengrundlage. Kosten gegen `/preise` per qa geprüft (neue Prüfung 4d). |
| Buchungskalender / Feiertage | teilweise | Eigener Wunschtermin-Code kennt Feiertage (Niedersachsen), wird aber aktuell auf keiner Seite eingebunden. Das echte Erstgespräch-Widget ist Portal-Code: Auftrag in `docs/PORTAL-AUFTRAG-TERMINKALENDER-2026-12-28.md`. **OFFEN:** 24.12./31.12. |
| robots.txt: Bot-Gruppen nur `Allow: /` | umgesetzt | `/api/` und `/downloads/` pro Gruppe gesperrt (RFC 9309), Kommentar im File. |
| Schema: `totalTime: P15D`, `datePublished 2025-06-30` | umgesetzt | Beide Angaben entfernt (P15D ist Kalendertage, Zusage sind Werktage; Datum nicht belegbar). |
| Formulare, Fokusführung | schon behoben | Audit selbst: Fehler-Fokus und Modal OK; formulare-Test unverändert bestanden. |
| Performance (CSS 236 kB, JS 78 kB) | nicht umgesetzt | Keine Minifier installiert (Hinweis im Build); ohne Messung kein Eingriff. **OFFEN:** Lighthouse/CWV-Messung, Komprimierung am Server prüfen. |
| Ortsseiten | nicht umgesetzt | Keine neuen Ortsseiten, keine URL-Änderungen, daher keine 301 nötig. |
| Bewertung 4,9/11 pflegen, Branchen-URLs, GA4 Key Events, Staging-Tests, Rechtsprüfung | OFFEN | Siehe PRUEFBERICHT-Nachtrag 28.12.2026. |
