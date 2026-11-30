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

## Paket C: nicht umgesetzt
Seiten `/leistungen/ki-automatisierung` (zu „Immer erreichbar“, Stand der Verfügbarkeit), `/leistungen/webdesign` (zu „Auftritt“), `/website-handwerker`, `/website-autowerkstatt`, `/portal` (Agent-Wortlaut); „Ein Wort für den Agenten“ auf allen Seiten; Eyebrow-Zeilen auf allen Seiten; Rechner auf verpasste Anrufe; Website-Check: drei Befunde in Alltagssprache; Zitate/Zahlen, echte Fotos; Search-Console-Auswertung und Zusammenlegen/Weiterleitungen der Regional- und Branchenseiten. Rund 60 Unterseiten nennen noch die alten Paketnamen (ONE, BUSINESS WEB, CI BASIC, LOCAL VISIBILITY …); die neue Preisseite zeigt sie nicht mehr.
