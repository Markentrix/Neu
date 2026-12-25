# Search Console und Analytics: Auswertung vom 25.12.2026

Quellen (Uploads von Christian): `markentrix.de-Performance-on-Search-2026-12-25.xlsx` (Suchtyp Web, 14.10. bis 23.12.2026, 71 Tage mit Daten), GA4-Exporte „Ereignisse“, „Bericht-Snapshot“, „Leads generieren – Übersicht“ (27.11. bis 24.12.2026). Vergleichsstand: `docs/SEARCH-CONSOLE-2026-11-30.md` (14.10. bis 28.11.).

## Zahlen
| Kennzahl | 14.10. bis 27.11. (6 Wochen) | 28.11. bis 23.12. (4 Wochen) | gesamt |
|---|---|---|---|
| Klicks | 51 (rund 8 je Woche) | 14 (rund 3,5 je Woche) | 65 |
| Impressionen | 6.369 | 6.447 | 12.816 |
| mittlere Position (nach Impressionen gewichtet) | 57,8 | 63,7 | |
Deutschland 59 Klicks, 12.096 Impressionen, Position 60,9. Handy 45 Klicks, Computer 20.

**Einordnung:** Die Sichtbarkeit (Impressionen) bleibt gleich, die Klicks pro Woche sind gesunken und die Position ist schlechter geworden. Die Zahlen sind klein; Ursache nicht belegbar (Schwankung bei einer neuen Domain, Umbau vom 30.11., 27 noch nicht indexierte Seiten laut Stand 27.11.). Ich kann nicht sagen, ob der Umbau geschadet hat.

## Befunde
1. **Keine Suchanfrage steht auf Seite 1** außer der Marke („markentrix“, Position 1) und „christian wien“ (5,6). Alles Übrige liegt auf Position 11 bis 95. **Platz 1 bei Google ist damit nicht in Reichweite und nicht zusagbar.**
2. **Nächste Chancen (Position 11 bis 35):** webdesigner celle (99 Impressionen, Pos. 11,7), website redesign celle (27, 16,2), internetagentur celle (11, 17,6), geo agentur celle (14, 13,3), webdesign celle (656, 30,9), seo agentur celle (220, 29,1), webagentur celle (182, 32,2).
3. **Verschlechtert seit dem 30.11.:** webdesign celle 19,4 → 30,9; seo agentur celle 12,1 → 29,1; „online marketing agentur celle“ (damals 2,9) taucht nicht mehr auf, „marketing agentur celle“ steht auf 85,6.
4. **Einziger Begriff mit mehreren Klicks:** „geo marketing“ (4 Klicks, 478 Impressionen, Pos. 55) auf `/leistungen/seo-geo/geo-marketing`.
5. **Viele Impressionen, keine Chance auf Seite 1:** `/website-check` (3.313 Impressionen, Pos. 75,5) für „webseite testen“, „website testen“, „webseiten check“, „website prüfen“ (Positionen 66 bis 94). Dort konkurrieren große Prüfwerkzeuge. Der Check bringt trotzdem Nutzung (GA4: 57 Starts von 9 Nutzern), aber wohl keine Mittelstandskunden.
6. **Braunschweig:** `/seo-braunschweig` (1.333) und `/ki-marketing-braunschweig` (1.042) zusammen 2.375 Impressionen, 0 Klicks, Position 78 bis 84; Gifhorn 229 Impressionen (Pos. 49,7), Hannover wenig. Keine realistische Chance ohne neue Inhalte und Verlinkung.
7. **Ranking-Bremsen, die kein Text löst:** wenig Links von außen, 11 Bewertungen, junge Domain, nur zwei Referenzen mit eigener Seite.

## Analytics (27.11. bis 24.12.)
- 54 aktive Nutzer, 47 neue, 116 Sitzungen, mittlere Aktivzeit 124 Sekunden.
- **Quellen (Sitzungen):** google/cpc 56, google/organic 46, direkt 12, Facebook 2. Von den 47 neuen Nutzern kamen 32 über bezahlte Suche, 5 über organische Suche, 10 direkt. **Die Hälfte des Verkehrs ist bezahlt.**
- Ereignisse: `form_start` 47 (8 Nutzer), `form_submit` 29 (6 Nutzer), `generate_lead` 9 (2 Nutzer), `website_check_start` 57 (9 Nutzer), `phone_click` 1. „Qualifizierte Leads“ und „Leads mit Conversion“: 0. **Offen:** ob unter `form_submit` und `generate_lead` Testsendungen von Christian oder vom Website-Check mitgezählt sind.
- Seiten mit den meisten Aufrufen: Startseite (121, Absprungrate 37 %), eine ältere Startseitenvariante (77, 47 %), Website-Check (56). Preisseiten 16 + 14 Aufrufe, 2 bis 5 Nutzer.
- Orte: Celle nur 4 aktive Nutzer; die übrigen verteilt (Frankfurt, Hannover, Wietzendorf, Berlin, Hamburg …). Das passt zur Mittelstand-Ausrichtung über Celle hinaus, stützt aber „Celle zuerst“ als Suchstrategie nur zum Teil.

## Geändert am 25.12.2026 (nur Texte, kleine Eingriffe)
- `/leistungen/webdesign/webdesign-celle`: erster Absatz nennt jetzt „Webdesign-Agentur und Internetagentur“ (für „internetagentur celle“, „webdesign agentur celle“).
- `/leistungen/website-relaunch`: erster Absatz „Relaunch oder Website-Redesign“ (für „website redesign celle“).
- `/website-check`: erster Absatz „testet und prüft Ihre Webseite“ (Begriffe der Suchenden).
- `docs/KEYWORDS.md`: „website redesign celle“ → `/leistungen/website-relaunch`.
- **Nicht geändert:** Titel der Startseite und anderer Seiten (wegen der Schwankung in den Positionen wäre ein weiterer Wechsel nicht auswertbar), Braunschweig-/Gifhorn-Seiten (keine Löschung ohne Entscheidung), „marketing agentur celle“ (131 Impressionen auf Position 86, zu wenig Nachfrage für eine Änderung).

## Empfehlung
1. **Vier Wochen nichts mehr an Titeln ändern**, damit die Wirkung der Änderungen vom 30.11. und 25.12. lesbar wird. Wieder exportieren am 22.01.2027.
2. **Hebel außerhalb der Seite** (nur Christian): Bewertungen von 11 auf 20 und mehr, Google-Unternehmensprofil mit Leistungen und Fotos, Einträge mit gleichem Namen, Adresse und Telefon (`docs/EINTRAEGE-UND-ERWAEHNUNGEN.md`), Rückverlinkung von Kundenseiten (ElbDetail, Pony Club Lila, Anadolu Market). Ohne Links von außen wird „webdesign celle“ nicht auf Seite 1 kommen.
3. **Braunschweig und Gifhorn:** entscheiden, ob dort Kunden gewonnen werden sollen. Wenn nein: zusammenlegen (301) oder so lassen, aber nicht ausbauen.
4. **Google Ads:** die Hälfte des Verkehrs ist bezahlt, aber nur 2 Nutzer lösen `generate_lead` aus. Im Konto den Suchbegriffsbericht prüfen (`docs/ADS-MITTELSTAND-2026-12-10.md`). Ich habe keinen Zugriff auf das Konto.
5. **Messung:** `form_submit` und `generate_lead` auf Testsendungen prüfen und trennen, sonst sind die Leadzahlen nicht belastbar.
