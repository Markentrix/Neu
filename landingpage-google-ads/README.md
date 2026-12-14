# Landingpage „Google-Ads-Startpaket 249 €“

Eigenständige Seite für bezahlten Traffic. Gleiches Design, gleiche Anbindung wie `../landingpage/` (Formular-Endpunkt, Cookie-Banner, Bewertungen, Google-Ads-Conversion).
Vorschlag für den Pfad: `https://markentrix.de/google-ads/`. Die Seite steht auf `noindex`. Sie muss auf `https://markentrix.de` liegen, sonst greifen `/api/anfrage.php`, `/assets/consent.js` und die Bewertungen nicht.

## Leistungsumfang (von dir bestätigt)

- **Kampagne:** eine komplette Performance-Max-Kampagne („Max-Kampagne“) für eine Leistung (eine Asset-Gruppe) in einer Region.
- **Lieferzeit:** 1 bis 5 Werktage nach Vorgespräch, Kontozugang, Fotos und Logo. Du hattest „Tage“ geschrieben; auf der Seite steht „Werktage“, damit Wochenenden und Feiertage nicht mitzählen. Wenn ihr Kalendertage meint, bitte Bescheid geben.
- **Frist:** 249 € netto gelten für Aufträge bis 31.12.2026. Die Einrichtung darf danach stattfinden.

So steht der Umfang auf der Seite, bitte einmal gegenlesen:

| Punkt | Auf der Seite |
|---|---|
| Vorgespräch | 30 Minuten, Telefon oder Video, auch direkt buchbar |
| Suchthemen und Ausschlüsse | Suchthemen, Zielgruppen-Signale, ausschließende Keywords |
| Texte und Erweiterungen | 15 Titel, 5 lange Titel, 5 Beschreibungen, Sitelinks, Zusatzinformationen, Telefonnummer |
| Bilder und Logo | Fotos und Logo des Kunden, zugeschnitten auf quer, quadratisch, hochkant. Kein Video nötig |
| Messung der Anfragen | inklusive, wenn wir Zugriff auf die Website haben; bei externem Dienstleister eine Anleitung für ihn |
| Einrichtung | im Konto des Kunden, Region, Gebotsstrategie, Tagesbudget, pausiert bis zur Freigabe |
| Korrekturrunde | 1 Runde für Texte und Bilder inklusive |
| Übergabe | Hinweise zur Zielseite, kurze Erklärung für die ersten Wochen |
| Nicht enthalten | Werbebudget, laufende Betreuung (Zusatz 399 €/Monat), weitere Kampagnen oder Asset-Gruppen (nach Angebot), Fotoshooting, Video, Website |

## Optimierung und Pflege (399 €)

Auf der Seite als optionaler Zusatz neben dem Startpaket, als „399 € im Monat, netto“. Bitte bestätigen:
- **Monatlich?** Ich habe „im Monat“ angenommen. Falls einmalig oder anders gemeint, bitte sagen.
- **Umfang auf der Seite:** Suchanfragen prüfen und Ausschlüsse ergänzen, Budget und Gebote anpassen, Texte und Bilder testen und austauschen, monatliche Auswertung (Kosten, Anfragen, Kosten pro Anfrage), fester Ansprechpartner.
- **Laufzeit und Kündigung:** Die Seite sagt nur „halten wir im schriftlichen Angebot fest“. Eine kurze Laufzeit („monatlich kündbar“) auf der Seite würde die Hürde senken.

Im Formular gibt es dazu eine Frage (ja / vielleicht / nein). Sie zählt in die Lead-Bewertung (ja 2, vielleicht 1, nein 0; heiß jetzt ab 6 Punkten) und steht in `nachricht_text` sowie im Feld `betreuung`. Der Knopf „Mit Betreuung anfragen“ wählt „ja“ vor.

## Referenzen

Genannt werden **Reifen- und Autoservice Koops GmbH** (Google Ads) und **ElbDetail** (Google Ads und Website), ohne Zahlen, Zitate oder Links. Bitte prüfen:
- Schreibweise des Firmennamens Koops
- Sind beide damit einverstanden, als Referenz genannt zu werden? ElbDetail steht schon auf markentrix.de, Koops bisher nicht.
- Sobald es Ergebnisse oder eine Kundenstimme mit Freigabe gibt (z. B. „X Anfragen im ersten Monat“, mit Zeitraum), gehört sie direkt in diesen Abschnitt.

## Terminbuchung

Das Widget aus dem Portal (`erstgespraech.js`) ist eingebunden, wie auf der ersten Landingpage. Es bucht ein allgemeines „Erstgespräch“ und kennt kein Thema. Eine Buchung über diese Seite verrät also nicht, dass es um das Startpaket geht. Tipp: Termine, die von `/google-ads/` kommen, im Portal prüfen, oder dem Widget im Portal ein Thema-Feld geben. Die Buchung zählt als Conversion (`terminbuchung`, Wert wie „heiß“). Die Buchung funktioniert nur auf `https://markentrix.de`; sonst erscheint der Hinweis mit Telefonnummer.

## Zum Jahresende

- In Google Ads für die Kampagne, die diese Seite bewirbt, das **Enddatum 31.12.2026** setzen.
- Am 1.1.2027 die Seite anpassen (neuer Preis oder Verlängerung). Die Seite zeigt sonst weiter „bis 31.12.2026“.
- markentrix.de FAQ: Dort steht „Anzeigen … betreut Markentrix nicht“. Das stimmt mit der Betreuung für 399 € nicht mehr und muss geändert werden, ebenso „Werbeanzeigen“ in den Listen „nicht enthalten“ auf /preise und /leistungsumfang (dort ggf. „nicht in den Stufen enthalten, eigenes Angebot“).

## Nutzen für Einsteiger

- **Überschrift:** „Mehr Aufträge über Google. Ihre Kampagne für 249 € netto.“ Zuerst der Nutzen, dann der Preis.
- **„Google Ads in 30 Sekunden erklärt“:** drei Schritte (jemand sucht → Ihre Anzeige erscheint → Anruf oder Anfrage) und der Vergleich „nur Website“ gegen „Website plus Google Ads“.
- **Rechner:** Werbebudget → Besucher → Anfragen → Aufträge → Umsatz, dazu Werbekosten pro Auftrag. Beispielwerte: 500 € Budget, 2,50 € pro Klick, 5 % Anfragen, 30 % Aufträge, 800 € Auftragswert. Sie sind als Beispiel und „keine Zusage“ gekennzeichnet. Passt die Werte an, wenn ihr aus den Kampagnen von Koops oder ElbDetail realistischere Zahlen habt (nur intern, nicht als Ergebnis veröffentlichen ohne Freigabe).

## Anbindung

- **Anfragen:** `POST /api/anfrage.php` mit denselben Feldnamen wie das Kontaktformular. Als `thema` wird „Noch unklar, bitte beraten“ gesendet, weil es auf markentrix.de (noch) kein Thema „Google Ads“ gibt und der Server unbekannte Werte womöglich ablehnt. Das Angebot steht deutlich in der ersten Zeile von `nachricht_text`: „ANFRAGE GOOGLE-ADS-STARTPAKET: PERFORMANCE-MAX-KAMPAGNE …“. Zusätzlich gehen `angebot`, `leistung`, `region`, `lead_score`, `lead_qualitaet`, `variante` und, nur mit Einwilligung, `gclid`/UTM mit. Bitte eine als TEST gekennzeichnete Anfrage absenden.
- **Conversion:** `generate_lead` an GA4; mit Marketing-Einwilligung und eingetragenem `MK.adsConversion` zusätzlich die Google-Ads-Conversion. Setzt die neue `consent.js` aus `../markentrix-de-aenderungen/` voraus. Am besten eine eigene Conversion-Aktion „Anfrage Startpaket“ anlegen, damit sie sich von den System-Anfragen trennen lässt.
- **Lead-Wert** (`MK.leadValue`): heiß 60 €, warm 25 €, kalt 5 €. Annahme, bitte an eure Abschlussquote anpassen.
- **Lead-Bewertung:** Budget (unter 300 € = 0, 300–1.000 € = 2, über 1.000 € = 3, „bitte beraten“ = 1) + Zielseite (eigene Unterseite 2, Startseite 1, keine 0) + Erfahrung (bringt zu wenig 2, sonst 1). Ab 5 heiß, ab 3 warm.
- **Varianten:** `?b=handwerk`, `?b=werkstatt`, `?b=dienstleister` ändern die Zeile über der Überschrift.

## Vorschlag: Kampagne, die diese Seite bewirbt

Nach dem Skill: eine Leistung = eine Anzeigengruppe, Wortgruppe/genau passend, Region, Kampagne **pausiert** anlegen, Budget nur nach Freigabe, Enddatum 31.12.2026.

**Suchbegriffe:** [google ads einrichten lassen], [google ads erstellen lassen], "google ads kampagne erstellen lassen", "performance max kampagne erstellen", "google anzeige schalten lassen", "google ads agentur celle", "google ads agentur hannover", "google werbung für handwerker"

**Ausschließende Keywords:** kurs, lernen, schulung, zertifikat, selbst, selber, anleitung, tutorial, youtube, kostenlos, gratis, job, jobs, gehalt, ausbildung, praktikum, login, support, hotline, gutschein

Für die eigene Werbung empfehle ich eine **Suchkampagne**: Wer „Google Ads einrichten lassen“ sucht, hat klare Absicht, und Kosten pro Anfrage lassen sich so am besten steuern.

**Titel (max. 30 Zeichen, geprüft):**
Google Ads einrichten lassen (28) · Google-Anzeige für 249 € netto (30) · Max-Kampagne für 249 € netto (28) · Angebot bis 31.12. (18) · Fertig in 1 bis 5 Werktagen (27) · Kampagne in Ihrem Konto (23) · Start erst nach Ihrer Freigabe (30) · Google Ads Einrichtung Celle (28) · Texte, Bilder, Einrichtung (26) · Markentrix aus Celle (20) · Für Betriebe in der Region (26) · Jetzt Kampagne anfragen (23) · Ads-Kampagne zum Festpreis (26) · Nur für Unternehmen (19) · Rückruf am selben Werktag (25)

**Beschreibungen (max. 90 Zeichen, geprüft):**
1. Wir richten Ihre Performance-Max-Kampagne komplett ein: Texte, Bilder, Ausschlüsse. (83)
2. 249 € netto einmalig, Angebot bis 31.12.2026. Ihr Konto, Ihr Budget, Ihre Freigabe. (83)
3. Fertig in 1 bis 5 Werktagen. Start erst, wenn Sie Texte, Bilder und Budget geprüft haben. (89)
4. Nur für Unternehmen. Rückruf am selben Werktag, Termin auch direkt online. (74)

**Hinweis Markenrecht:** Google schränkt die Nutzung seiner Marke in Anzeigentexten ein. Werden Titel mit „Google“ abgelehnt, laufen die Varianten ohne „Google“ (Max-Kampagne …, Ads-Kampagne …) weiter.

**Budget:** nicht festgelegt. Vorschlag erst mit euren Zahlen: Wert eines Auftrags, Anteil der Anfragen, die beauftragen, Ziel-Kosten pro Anfrage.
