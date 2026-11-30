# Umsetzungsvorgabe „markentrix.de überarbeiten“ (Stand 30.11.2026): Umsetzungsstand

Quelle: `Markentrix-Website-Umsetzungsvorgabe.pdf` (Kapitel 1 bis 12). Der Inhaber hat am 30.11.2026 die Umsetzung freigegeben („Mache und ändere alles wirklich in Perfektion“). Preise, Garantie, Ich-Form und Zielgruppe Handwerk/Werkstatt sind wie in der Vorgabe übernommen. **Keine Platzhalter auf der Seite:** Offenes steht nur hier.

## Paket A: erledigt
Handy-Kopf „Anrufen“, „Livegang“ statt „Go-Live“, Knopftexte (Kern vereinheitlicht), Vertriebler-Abschnitt von „Über uns“ entfernt.

## Paket B: umgesetzt (Stand 30.11.2026)
| Punkt | Stand |
|---|---|
| Kopf: vier Punkte, Hauptknopf „Website kostenlos prüfen lassen“, Telefonnummer als Text | erledigt (Leistungen mit drei Zielen und „Alle Leistungen“, Referenzen, Preise, Über mich) |
| Fuß: drei Stufen zuerst, Spalte Unternehmen neu | erledigt |
| Startseite: acht Abschnitte (Kopf, Problem, So funktioniert es, Echte Betriebe, Stufen, Garantie, Wer das baut, Website prüfen) | erledigt; ElbDetail zuerst, Belegzeile, Google-Bewertungen bei den Projekten |
| Vorher-Nachher-Regler | verschoben auf `/referenzen` |
| Preise: drei Stufen, zwei Einstiege, Zusatzoptionen, Garantie, sechs Fragen | erledigt; Weihnachtsspecial bleibt bis 24.12. oben und verschwindet danach selbst |
| Kontakt: neue H1, verstecktes Feld `stufe`, Frage „verpasste Anrufe“ | erledigt; Server nimmt `stufe` (nur 1 bis 3) und `verpasste_anrufe` an und gibt beide im Webhook weiter |
| Ereignis `stufe_gewaehlt` | eingebaut (nur mit Einwilligung); die übrigen Ereignisse der Vorgabe (`check_start`, `check_fertig`, `termin_gebucht`, `anfrage_gesendet`) wurden nicht geprüft oder ergänzt |
| Über mich: H1 und Texte | erledigt, ohne die Werdegang-Zeilen und ohne „zwei neue Projekte im Monat“ |
| Referenzen: ElbDetail zuerst, Regler, Musterseiten auf `/beispiel` | erledigt |
| Neue Seiten | `/leistungen/anfragen-system`, `/weitere-leistungen` (Personal Branding, Lead), `/beispiel` (Entwürfe nach Branche) |
| Titel, Beschreibungen, strukturierte Daten (OfferCatalog, HowTo) | Start, Preise, Referenzen, Über mich, Kontakt angepasst; `llms.txt` neu |

## Bewusst anders als die Vorgabe
- Startseite: kein Karten-Ersatz „Heute im Portal“ (laut Vorgabe nur mit echten, freigegebenen Einträgen), die Projekt-Vorschau bleibt mit ElbDetail zuerst.
- „Drei Betriebe, die Sie anrufen können“ → „Drei Projekte, die live sind.“ (Anrufen-Zustimmung liegt nicht vor).
- Keine Platzhalter: Nummer zum Ausprobieren, Zitate, Werdegang, Starttermin-Kapazität.
- Hörtext/Audio auf der Startseite **entfernt**: Die Aufnahme sagt „zwei echte Projekte“ und „KI-Assistent“. Datei `static/audio/willkommen.mp3` liegt noch; neue Aufnahme nötig (Skript und Stimme festlegen).
- Mehrverbrauch: 0,55 € je Minute (Zusatzoptionen der Vorgabe). Die Vorgabe nennt an anderer Stelle auch 0,49 €; bitte bestätigen.
- Die Frage „Kann ich später in eine höhere Stufe wechseln?“ wird neutral beantwortet (Erweiterungen vorab schriftlich, Umfang und Preis vor Beginn). Ob ein Wechsel zugesagt wird, entscheiden Sie.

## OFFEN: Ihre Bestätigung nötig
1. **Preise Stufe 2:** 5.490 € / 549 € weichen von der Summe aus Preisliste (Business Web 4.490 + ONE 1.490 − 500 Kombivorteil = 5.480 €; Monatsraten 89 + 349 = 438 €) ab. Gewollt?
2. **Garantie** („Live in 15 Werktagen. Sonst zahlen Sie keine Monatsrate, bis Ihre Seite online ist.“): Wortlaut mit den AGB abgleichen lassen. Die AGB (27.11.2026) enthalten keine Garantie; § 9 Abs. 2 regelt Beginn der Laufzeit.
3. **Weihnachtsspecial (599 € / 1.099 €)** steht bis 24.12. neben den neuen Stufenpreisen; Einstieg „Landingpage“ kostet regulär 2.290 €. Gewollt?
4. Aussage „11 Bewertungen bei Google (Stand November 2026)“ ist von Hand gepflegt; Site-ID im Portal fehlt noch.
5. `llms.txt` nennt das Weihnachtsspecial: nach dem 24.12. die Zeile entfernen.

## Paket C: Stand 30.11.2026 (zweiter Durchgang)
Erledigt:
- „Agent“ statt „KI-Assistent“ im Fließtext (51 Stellen, auch in FAQ-Daten). Stehen geblieben: Überschriften, Linktexte und die Bedeutung „KI-Assistenten“ = fremde KI-Antwortsysteme (GEO-Seiten).
- Eyebrow-Zeilen direkt über H1/H2 entfallen im Build (`strip_eyebrows` in `tools/build.py`); Eyebrows in Karten, Angebotsblock, Modal und Fußblock bleiben.
- `/leistungen/ki-automatisierung` (Title mit „KI-Telefonassistent“, H1 „Der Agent für Telefon, WhatsApp und E-Mail …“, Stand nur noch „seit November 2026“), `/leistungen/webdesign` (H1 „Der Auftritt, der Anfragen annimmt“, Preiszeile), `/website-handwerker` und `/website-autowerkstatt` (H1 „Website und Agent …“).
- Alle neun Branchenseiten: „Drei Wege“ mit den alten Paketkarten ersetzt durch die drei Stufen (Partial `stufen-kurz`), erfundene „Beispielszenarien“ entfernt.
- Rechner `/roi-rechner`: auf verpasste Anrufe umgebaut (vier Eingaben, entgangener Rohertrag als Obergrenze, passende Stufe, Hinweis bei Nicht-Rechnen auf Stufe Auftritt, Eingabe der Anrufe geht ins Kontaktformular).
- Website-Check: neue H1, Ergebnis-Knopf „Ergebnis in 30 Minuten besprechen“, zweiter Knopf entfällt.
- Preisseite: Tabelle „Namen der Pakete auf den Leistungsseiten“ ordnet ONE, BUSINESS WEB, CI BASIC usw. den Stufen zu (keine neuen Preise).
- Suchbegriffe: `docs/KEYWORDS.md`, Prüfung `tools/keyword_check.py` (in `tools/qa.py`), Titel von Start und Preise gekürzt, FAQPage-Daten auf der Preisseite, interne Links Startseite/Fuß auf die lokalen Seiten.

Nicht umgesetzt (braucht Material, Entscheidung oder Serverlogik):
- Website-Check: „Befunde in drei Sätzen“ und die neuen Bereichsnamen (Auswertung kommt vom Server, live nicht testbar).
- Zitate und Zahlen der Referenzbetriebe, echte Fotos und Bildschirmfotos aus dem Portal, Nummer zum Ausprobieren des Agenten.
- Weitere Leistungsseiten (Portal, Prozess, FAQ) nur im Wortlaut „Agent“/„Livegang“ angepasst, nicht inhaltlich umgebaut.
- Search-Console-Auswertung, Zusammenlegen und Weiterleiten von Regional- und Branchenseiten.
- Neue Aufnahme für das Audio „Kurz erklärt“ (Skript und Stimme nötig).
- Die 6 Pakete der Leistungsseiten (z. B. ONE/BUSINESS/KOMPLETT auf `/leistungen/ki-automatisierung`) zeigen weiter ihre eigenen Preise aus der Preisliste; sie sind nicht auf die drei Stufen umgeschrieben.
