# Umsetzungsvorgabe „markentrix.de überarbeiten“ (Stand 30.11.2026): Umsetzungsstand

Quelle: `Markentrix-Website-Umsetzungsvorgabe.pdf` (Kapitel 1 bis 12). Der Inhaber hat am 30.11.2026 die Umsetzung freigegeben („Mache und ändere alles wirklich in Perfektion“). Preise, Garantie, Ich-Form und Zielgruppe Handwerk/Werkstatt sind wie in der Vorgabe übernommen. **Keine Platzhalter auf der Seite:** Offenes steht nur hier.

## Paket A: erledigt
Handy-Kopf mit Telefonnummer (zuerst „Anrufen“, am 30.11. auf Wunsch durch die Nummer ersetzt), „Livegang“ statt „Go-Live“, Knopftexte (Kern vereinheitlicht), Vertriebler-Abschnitt von „Über uns“ entfernt.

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

## Entschieden am 30.11.2026 (Inhaber: „so“)
1. **Stufe 2:** Die Karten nennen jetzt ausdrücklich, was in 5.490 € und 549 € im Monat steckt (Agent, Terminbuchung, Google-Profil und Bewertungsanfragen, auch bei Stufe 3). Preise unverändert. Wer die Summe aus der Preisliste bevorzugt (5.480 € / 438 €), sagt es, dann ändere ich die Beträge.
2. **Garantie:** Überschrift jetzt „Ihre Monatsrate beginnt erst, wenn Ihre Seite online ist. Ziel: live in 15 Werktagen.“ Der Satz gehört ins Angebot: Entwurf in `docs/ANGEBOT-KLAUSEL-LIVEGANG.md`, vor dem Einspielen juristisch prüfen lassen. Auf der Startseite steht im Kopf weiterhin „Live in 15 Werktagen“ (Vorgabe).
3. **Weihnachtsspecial:** von `/preise` entfernt; bis 24.12. nur noch Startseite, Landingpages und Angebotsleiste.

## Weiterhin offen
- Aussage „11 Bewertungen bei Google (Stand November 2026)“ ist von Hand gepflegt; Site-ID im Portal fehlt noch.
- `llms.txt` nennt das Weihnachtsspecial: nach dem 24.12. die Zeile entfernen.

## Paket C: Stand 30.11.2026 (zweiter Durchgang)
Erledigt:
- „Agent“ statt „KI-Assistent“ im Fließtext (51 Stellen, auch in FAQ-Daten). Stehen geblieben: Überschriften, Linktexte und die Bedeutung „KI-Assistenten“ = fremde KI-Antwortsysteme (GEO-Seiten).
- Eyebrow-Zeilen direkt über H1/H2 entfallen im Build (`strip_eyebrows` in `tools/build.py`); Eyebrows in Karten, Angebotsblock, Modal und Fußblock bleiben.
- `/leistungen/ki-automatisierung` (Title mit „KI-Telefonassistent“, H1 „Der Agent für Telefon, WhatsApp und E-Mail …“, Stand nur noch „seit November 2026“), `/leistungen/webdesign` (H1 „Der Auftritt, der Anfragen annimmt“, Preiszeile), `/website-handwerker` und `/website-autowerkstatt` (H1 „Website und Agent …“).
- Alle neun Branchenseiten: „Drei Wege“ mit den alten Paketkarten ersetzt durch die drei Stufen (Partial `stufen-kurz`), erfundene „Beispielszenarien“ entfernt.
- Rechner `/roi-rechner`: auf verpasste Anrufe umgebaut (vier Eingaben, entgangener Rohertrag als Obergrenze, passende Stufe, Hinweis bei Nicht-Rechnen auf Stufe Auftritt, Eingabe der Anrufe geht ins Kontaktformular).
- Website-Check: neue H1, Ergebnis-Knopf „Ergebnis in 30 Minuten besprechen“, zweiter Knopf entfällt.
- Die Tabelle „Namen der Pakete auf den Leistungsseiten“ war nur eine Zwischenlösung und wurde am 30.11.2026 wieder von `/preise` entfernt. Die alten Paketnamen auf den Unterseiten sind noch nicht auf die Stufen umgestellt (offen).
- Suchbegriffe: `docs/KEYWORDS.md`, Prüfung `tools/keyword_check.py` (in `tools/qa.py`), Titel von Start und Preise gekürzt, FAQPage-Daten auf der Preisseite, interne Links Startseite/Fuß auf die lokalen Seiten.

Nicht umgesetzt (braucht Material, Entscheidung oder Serverlogik):
- Website-Check: „Befunde in drei Sätzen“ und die neuen Bereichsnamen (Auswertung kommt vom Server, live nicht testbar).
- Zitate und Zahlen der Referenzbetriebe, echte Fotos und Bildschirmfotos aus dem Portal, Nummer zum Ausprobieren des Agenten.
- Weitere Leistungsseiten (Portal, Prozess, FAQ) nur im Wortlaut „Agent“/„Livegang“ angepasst, nicht inhaltlich umgebaut.
- Search-Console-Auswertung, Zusammenlegen und Weiterleiten von Regional- und Branchenseiten.
- Neue Aufnahme für das Audio „Kurz erklärt“ (Skript und Stimme nötig).
- Die 6 Pakete der Leistungsseiten (z. B. ONE/BUSINESS/KOMPLETT auf `/leistungen/ki-automatisierung`) zeigen weiter ihre eigenen Preise aus der Preisliste; sie sind nicht auf die drei Stufen umgeschrieben.

## Änderung vom 30.11.2026: Nikolaus-Special statt Weihnachtsspecial
Die Angebote Landingpage 599 € und Unternehmenswebsite 1.099 € (Weihnachtsspecial) sind **entfernt**. An ihrer Stelle steht auf Startseite, in der Angebotsleiste und auf den beiden Landingpages (`/lp/…`) ein **Nikolaus-Special bis einschließlich 6.12.2026**: Stufe Auftritt mit 50 % Rabatt auf den Einmalpreis, **2.245 € statt 4.490 €**, Monatsrate 89 € unverändert (erstes Jahr 3.313 €, netto, nur für Unternehmer). Aktionscode `nikolaus-auftritt` (Seite, Skript und `anfrage.php` bis 6.12.2026). Der Build entfernt das Special ab dem 7.12. selbst; `/preise` zeigt es nicht. Die frühere Zeile zum Weihnachtsspecial in `llms.txt` ist ersetzt und muss nach dem 6.12. gelöscht werden.
- **Zu klären (Preisangabe):** „statt 4.490 €“ ist ein Bezug auf den regulären Preis. Dieser steht erst seit dem 30.11.2026 auf der Seite. Vor dem Einspielen von einer Juristin oder einem Juristen prüfen lassen, ob die Preisgegenüberstellung so zulässig ist und ob der reguläre Preis tatsächlich (auch außerhalb der Aktion) verlangt wird.
- **Annahme:** 50 % bezieht sich nur auf den Einmalpreis (wie beim Pilotangebot). Gilt der Rabatt auch auf die Monatsrate, ist die Seite anzupassen.

## Paketdefinition vom 30.11.2026 (PDF) eingearbeitet
Die Stufenpreise sind damit bestätigt (Herleitung in `docs/PAKETDEFINITION-DREI-STUFEN.md`; der frühere Hinweis auf 5.480 €/438 € ist erledigt). Einzeln verkauft werden weiterhin Agent-Pakete, Websites, Sichtbarkeit, Corporate Identity, Personal Branding und Lead-Generierung, jetzt mit Preisen aus der Preisliste (September 2026) auf `/preise`, `/portal` und `/weitere-leistungen`. Damit sind die alten Paketnamen auf den Unterseiten wieder gültig; die geplante Umstellung der rund 60 Unterseiten entfällt.
