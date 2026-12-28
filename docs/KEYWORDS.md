# Suchbegriffe und Zielseiten (Stand 30.11.2026)

Je Suchbegriff genau eine Zielseite. Der Begriff steht dort in Title, H1 und im ersten Absatz. `python3 tools/keyword_check.py` prüft das (läuft auch in `tools/qa.py`).

| Suchbegriff | Zielseite | Hinweis |
|---|---|---|
| webdesign celle | `/` | Title „Webdesign Celle: Kein Anruf geht verloren“, H1 „Webdesign in Celle für inhabergeführte Unternehmen“ (seit 28.12.2026; vorher „für den Mittelstand“) |
| website erstellen lassen celle | `/leistungen/webdesign/website-erstellen-lassen` | |
| landingpage erstellen lassen | `/leistungen/landingpage/landingpage-erstellen-lassen` | Seite erklärt Aufbau und Ablauf; Landingpage ist kein eigenes Paket mehr (Stufe Auftritt) |
| seo agentur celle | `/seo-celle` | Title/H1 „SEO und GEO in Celle: Grundlagen inklusive“; keine laufende SEO-Betreuung im Angebot |
| webagentur celle | `/leistungen/webdesign/webdesign-celle` | |
| ki agentur celle | `/leistungen/ki-automatisierung/ki-agentur-celle` | |
| ki telefonassistent celle | `/leistungen/ki-automatisierung/ki-telefonassistent-celle` | |
| whatsapp assistent celle | `/leistungen/ki-automatisierung/whatsapp-assistent-celle` | |
| ki telefonassistent | `/leistungen/ki-automatisierung/ki-telefonassistent` | Hauptseite `/leistungen/ki-automatisierung` trägt „KI-Telefonassistent“ im Title |
| google ads celle | `/leistungen/marketing/google-ads-lokal` | neu 25.12.2026; Google Ads als Performance-Marketing, Kampagne mit oder ohne Betreuung; Preise nur auf `/preise#google-ads` |
| google unternehmensprofil optimieren | `/leistungen/google-unternehmensprofil` | |
| relaunch rankings erhalten | `/leistungen/website-relaunch/relaunch-ohne-rankingverlust` | Titel/H1 ohne „ohne Rankingverlust“ (nicht zusagbar); Relaunch läuft über die Stufe Auftritt |
| website für handwerker celle | `/website-handwerker` | |
| website autowerkstatt | `/website-autowerkstatt` | |
| preise website agent | `/preise` | FAQ-Daten (FAQPage) und Angebotsdaten (OfferCatalog) |
| webdesigner celle | `/ueber-uns` | aus Search Console (Position 12) ergänzt |
| website check | `/website-check` | bringt die meisten Klicks laut Search Console |
| website referenzen celle | `/referenzen` | aus Search Console (Position 28) ergänzt |
| website redesign celle | `/leistungen/website-relaunch` | neu 25.12.2026 (Search Console: Position 16, 27 Impressionen); Begriff im ersten Absatz, nicht im Title |
| responsive website erstellen lassen | `/leistungen/webdesign` | aus Search Console (172 Impressionen) ergänzt |

## Mittelstand-Cluster (25.12.2026)
Rechercheansätze, nicht validiert, keine Zielseite zugewiesen: siehe `docs/MITTELSTAND-STRATEGIE.md`, Abschnitt 4. Erst nach Prüfung von Suchvolumen, Wettbewerb und Intention in die Tabelle oben aufnehmen.

## Was gemacht ist
Eine H1 je Seite, Title bis 65 Zeichen, Description 70 bis 160, Canonical je Seite, Sitemap mit allen indexierbaren Seiten, strukturierte Daten (Organisation, Angebote, Ablauf, FAQ), interne Links von Startseite und Fuß auf die lokalen Seiten, Seitenladezeit durch statische Seiten und lokale Schriften.

## Messwerte
Ausgangswerte und Auswertung des Search-Console-Exports vom 30.11.2026: `docs/SEARCH-CONSOLE-2026-11-30.md`.

## Was ich nicht zusagen kann
Ein Platz auf Seite 1 bei Google lässt sich nicht garantieren. Er hängt von Wettbewerb, Verlinkung von außen (Backlinks, Verzeichnisse), Bewertungen, Nutzersignalen und Zeit ab. Technik und Texte stimmen jetzt, die größten Hebel liegen außerhalb der Seite:
1. Google-Unternehmensprofil vollständig pflegen, Bewertungen mit festem Ablauf sammeln (`docs/LOKALE-SIGNALE.md`).
2. Einträge und Erwähnungen mit gleichem Namen, Adresse und Telefon (`docs/EINTRAEGE-UND-ERWAEHNUNGEN.md`), Rückverlinkung von den Kundenseiten (Anadolu Market verlinkt noch nicht auf markentrix.de).
3. Search Console auswerten (Suchanfragen, Seiten, Klickrate) und danach nachschärfen: Export fehlt noch, ohne ihn ist nicht erkennbar, welche der 93 Seiten Besucher bringen. Regional- und Branchenseiten erst danach zusammenlegen.
4. Vier Wochen Messwerte vor dem Umbau und danach vergleichen.

## Suchintention je Seite (Abgleich 28.12.2026)
Grundlage: Search-Console-Export vom 25.12.2026 (Tageszeilen 14.10. bis 23.12.2026, sehr kleine Zahlen, historische Durchschnittspositionen, keine Aussage zur Wirkung der Überarbeitung vom 26.12.). Jede URL hat genau eine Hauptfrage; ähnliche Seiten werden nicht zusammengeführt, ohne vorher Anfragen und URLs abzugleichen.

| Suchanfrage (Beispiel) | Zielseite | Nutzerfrage |
|---|---|---|
| webdesign celle | `/` | Wer baut mir als inhabergeführtem Unternehmen in Celle eine Website, was kostet das ungefähr? |
| webagentur celle, webdesign agentur celle | `/leistungen/webdesign/webdesign-celle` | Wie arbeitet die Agentur vor Ort, was bekomme ich? |
| webdesigner celle | `/ueber-uns` | Wer ist die Person dahinter? |
| website erstellen lassen celle | `/leistungen/webdesign/website-erstellen-lassen` | Kosten, Umfang, Ablauf |
| seo agentur celle, seo celle | `/seo-celle` | Was leistet SEO bei Markentrix (Grundlagen in jeder Website, keine laufende Betreuung)? |
| ki agentur celle | `/leistungen/ki-automatisierung/ki-agentur-celle` | Welche Assistenten für Telefon, WhatsApp, E-Mail? |
| marketing agentur celle, online marketing agentur celle | `/leistungen/marketing` | Google Ads und Social Media: Umfang und Preise |
| google ads celle | `/leistungen/marketing/google-ads-lokal` | Kampagne erstellen lassen |
| geo marketing | `/leistungen/seo-geo/geo-marketing` | Unterscheidung GEO (KI-Antworten) und Geomarketing; Traffic mit Standort-Absicht passt nur teilweise. Impressionen nicht als Vertriebserfolg werten. |
| logo erstellen lassen | `/leistungen/corporate-identity/logo-erstellen-lassen` | Was muss ein Logo können, entwickelt Markentrix eines? Ja, auf Anfrage als eigenes Angebot (seit 28.12.2026, Angabe Christian). Adresse passt jetzt zum Inhalt, keine 301 nötig. **OFFEN:** Preis, Umfang, Ablauf, Nutzungsrechte und Lieferdateien, bis dahin nur „Umfang und Preis im schriftlichen Angebot“. |
| website check | `/website-check` | Kostenloser Check |

`llms.txt` und FAQ-Markup sind kein Rankinghebel (Google bestätigt das für beide; FAQ-Rich-Results werden nicht mehr angezeigt). Beides bleibt als Beschreibung der Inhalte, die Seiten versprechen davon nichts. `tools/qa.py` prüft jetzt, dass jede Adresse in `llms.txt` im Build existiert.
