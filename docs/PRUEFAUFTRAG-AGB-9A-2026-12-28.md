# Prüfauftrag AGB § 9a (Stand 28.12.2026)

Neu in `src/pages/agb.html`: **§ 9a Laufende Marketingleistungen: Social Media und Betreuung** (zwischen § 9 und § 10, damit die bestehende Nummerierung und alle Verweise unverändert bleiben). Stand der AGB: 28. Dezember 2026. Das ist keine Rechtsberatung; die Formulierung ist ein Entwurf nach den Entscheidungen von Christian vom 28.12.2026 und muss vor Veröffentlichung juristisch geprüft werden.

## Inhalt (Quelle: Entscheidungsliste Social)
| Absatz | Regelung | Entscheidung |
|---|---|---|
| 1 | Geltung; Inhalt zählt einmal, auch auf mehreren Plattformen; Videos und YouTube nur bei ausdrücklicher Vereinbarung | 30 Inhalte insgesamt; YouTube nur mit vereinbarten Videos |
| 2 | Monatsplan zur Freigabe, Freigabe bis sieben Tage vor Monatsbeginn; Hinweispflicht von Markentrix; Frist verlängert sich bei verspäteter Übermittlung; erster Monat laut Angebot | Freigabe sieben Tage vor Monatsbeginn |
| 3 | Nicht freigegebene Beiträge werden nicht veröffentlicht, gelten als bereitgestellt, kein Nachholen, Vergütung unberührt; Ausnahme bei Verschulden von Markentrix; Blog entsprechend mit Frist laut Angebot | Beitrag entfällt (wie Blog) |
| 4 | Zwei Korrekturschleifen je Monatsplan, § 7 Abs. 3 entsprechend | zwei wie AGB |
| 5 | Zugänge; Rechte an Kundenmaterial und Einwilligung abgebildeter Personen; § 6 Abs. 3 | Kunde sichert Rechte zu |
| 6 | Community-Management: Arbeitstage, keine feste Reaktionszeit, Standardantworten vorab, Sonderfälle nur nach Freigabe | werktags, Bewertungen, Freigabe bei Sonderfällen |
| 7 | Keine Zusage von Reichweite oder Anfragen; Werbebudgets nicht enthalten | bestehende AGB-Linie (§ 3 Abs. 3, § 4 Abs. 3) |

## Bewusst vorsichtig formuliert (bitte prüfen)
- **Absatz 3 (Verfall, „gelten als bereitgestellt, Vergütung unberührt“):** Kontrolle nach § 307 BGB (auch im B2B-Verkehr), Transparenz, Abgrenzung zur Abnahme (§ 7). Abgemildert durch Hinweispflicht, Verlängerung bei später Übermittlung und Ausnahme bei eigenem Verschulden.
- **Absatz 5 (Bildrechte, Einwilligung):** Reichweite der Zusicherung und Haftung; Verhältnis zur Freistellung in § 6 Abs. 3.
- **Absatz 6 (Gesundheit, Recht):** ob die genannten Themen ausreichen und ob Sonderfälle weiter gefasst werden sollten.
- **Einbeziehung:** gilt die neue Fassung für Bestandskunden nur nach Zustimmung? Hinweis im Angebot, dass die Fassung vom 28.12.2026 gilt.

## Nicht festgelegt, deshalb nicht in die AGB geschrieben
Genaue Uhrzeiten und Reaktionszeiten, Bewertungsplattformen (Google-Profil nur nach Angebot), Verhalten bei dauerhaft ausbleibender Freigabe, Pause bei fehlender Mitwirkung (Betreuung), konkrete Videomenge, Freigabefrist für Blogbeiträge (steht im Angebot), Zeitraum des ersten Plans.

## Test
Gate `tools/qa.py` 0 Fehler (Fragment-Link `/agb#agb-9a`), axe, Masterclass-Tests; keine rechtliche Prüfung durchgeführt.

## Nachtrag nach Prüfung V5 (28.12.2026)
Änderungen am Entwurf: Abs. 2 (Hinweispflicht in Textform, angemessene Prüfzeit, Teilfreigaben, Verlängerung bei Korrektur), Abs. 3 (differenzierte Vergütung statt „Vergütung unberührt“, Definition „bereitgestellt“, weitere Ausnahmen), Abs. 4 (redaktionelle Freigabe ersetzt keine Abnahme), Abs. 5 (Ausnahme für Agenturmaterial), § 8 Abs. 2 (Anzahlung ausdrücklich). Die ursprüngliche pauschale Fassung war „Beiträge … gelten als bereitgestellt, Vergütung bleibt unberührt“; sie ist ersetzt, weil sie erbrachte und nicht erbrachte Leistungen nicht trennte. Status und Tests je Befund: `docs/PRUEFUNG-V5-UMSETZUNG-2026-12-28.md`.
**Zur Entscheidung beim Anwalt:** gesetzliche Vergütungsfolge für nicht mehr ausgeführte Leistungen (§ 615 BGB beim Dienstvertrag, § 642 BGB beim Werk) und ob die AGB das genauer fassen sollen; Anzahlung statt Abschlag; Einbeziehung bei Bestandskunden (§ 311 Abs. 1 BGB).

## Nachtrag Geschäftsentscheidungen (28.12.2026)
Eingearbeitet in § 9a: Übermittlung spätestens 14 Tage, Freigabe bis 7 Tage vor Monatsbeginn; verkürzte Frist für den ersten Plan nach Angebot; Blog mit derselben Freigabefrist; ohne Freigabe entfallen nur die Beiträge, die übrigen Leistungen laufen weiter; keine Pause bei dauerhafter Nichtmitwirkung (Abs. 8); Arbeitstage mit Feiertagen am Sitz von Markentrix; Bewertungsprofile nach Angebot; Eskalation beim Inhaber. **Zusätzlich prüfen lassen:** Abs. 8 zusammen mit § 6 Abs. 2 (Terminverschiebung); ob „Leistung läuft weiter“ bei dauerhaftem Ausbleiben für beide Seiten angemessen ist; Bestandskunden: Bereitstellung im Portal und Zustimmung. Details: `docs/PRUEFUNG-V5-UMSETZUNG-2026-12-28.md`.
