# Landingpage „Google-Ads-Startpaket 249 €“

Eigenständige Seite für bezahlten Traffic. Gleiches Design, gleiche Anbindung wie `../landingpage/` (Formular-Endpunkt, Cookie-Banner, Bewertungen, Google-Ads-Conversion).
Vorschlag für den Pfad: `https://markentrix.de/google-ads/`. Die Seite steht auf `noindex`. Sie muss auf `https://markentrix.de` liegen, sonst greifen `/api/anfrage.php`, `/assets/consent.js` und die Bewertungen nicht.

## Bitte vor dem Livegang bestätigen: Leistungsumfang

Den Umfang für 249 € habe ich als Vorschlag festgelegt. Alles steht so auf der Seite und ist für Kunden verbindlich lesbar. Bitte prüfen und mir Änderungen nennen:

| Punkt | Vorschlag auf der Seite |
|---|---|
| Vorgespräch | 30 Minuten, Telefon oder Video |
| Suchbegriffe | bis zu 20, passende Wortgruppe oder genau passend |
| Ausschlüsse | Liste ausschließender Keywords |
| Anzeige | 1 responsive Suchanzeige, 15 Titel, 4 Beschreibungen |
| Erweiterungen | 4 Sitelinks, 4 Zusatzinformationen, Anruferweiterung |
| Einrichtung | 1 Suchkampagne, 1 Leistung, 1 Region, im Konto des Kunden, pausiert bis zur Freigabe |
| Zielseite | schriftliche Hinweise zu Zielseite und Messung (keine Einrichtung der Messung) |
| Übergabe | kurze Erklärung für die ersten Wochen |
| Nicht enthalten | Werbebudget, laufende Betreuung, weitere Kampagnen, Einrichtung der Conversion-Messung, Website |

Außerdem offen:
- **Lieferzeit:** Die Seite nennt keine. Wenn ihr eine zusagen könnt (z. B. „innerhalb von 5 Werktagen nach dem Vorgespräch“), steigert das die Anfragen. Ich trage sie ein.
- **„Angebot“:** Ist 249 € ein befristeter Preis? Dann bitte das Enddatum nennen. Ein durchgestrichener „Normalpreis“ geht nur, wenn ihr ihn vorher wirklich verlangt habt.
- **Zahlung:** Die Seite sagt nichts zum Zeitpunkt der Rechnung. Vorschlag: Rechnung nach Übergabe.
- **markentrix.de FAQ:** Dort steht „Anzeigen … betreut Markentrix nicht“. Das bleibt richtig (nur einmalige Erstellung), sollte aber das neue Paket erwähnen, damit es nicht widersprüchlich wirkt.

## Anbindung

- **Anfragen:** `POST /api/anfrage.php` mit denselben Feldnamen wie das Kontaktformular. Als `thema` wird „Noch unklar, bitte beraten“ gesendet, weil es auf markentrix.de (noch) kein Thema „Google Ads“ gibt und der Server unbekannte Werte womöglich ablehnt. Das Angebot steht deutlich in der ersten Zeile von `nachricht_text`: „ANFRAGE GOOGLE-ADS-STARTPAKET (249 € netto)“. Zusätzlich gehen `angebot`, `leistung`, `region`, `lead_score`, `lead_qualitaet`, `variante` und, nur mit Einwilligung, `gclid`/UTM mit. Bitte eine als TEST gekennzeichnete Anfrage absenden.
- **Conversion:** `generate_lead` an GA4; mit Marketing-Einwilligung und eingetragenem `MK.adsConversion` zusätzlich die Google-Ads-Conversion. Setzt die neue `consent.js` aus `../markentrix-de-aenderungen/` voraus. Am besten eine eigene Conversion-Aktion „Anfrage Startpaket“ anlegen, damit sie sich von den System-Anfragen trennen lässt.
- **Lead-Wert** (`MK.leadValue`): heiß 60 €, warm 25 €, kalt 5 €. Annahme, bitte an eure Abschlussquote anpassen.
- **Lead-Bewertung:** Budget (unter 300 € = 0, 300–1.000 € = 2, über 1.000 € = 3, „bitte beraten“ = 1) + Zielseite (eigene Unterseite 2, Startseite 1, keine 0) + Erfahrung (bringt zu wenig 2, sonst 1). Ab 5 heiß, ab 3 warm.
- **Varianten:** `?b=handwerk`, `?b=werkstatt`, `?b=dienstleister` ändern die Zeile über der Überschrift.

## Vorschlag: Kampagne, die diese Seite bewirbt

Nach dem Skill: eine Leistung = eine Anzeigengruppe, Wortgruppe/genau passend, Region, Kampagne **pausiert** anlegen, Budget nur nach Freigabe.

**Suchbegriffe:** [google ads einrichten lassen], [google ads erstellen lassen], "google ads kampagne erstellen lassen", "google anzeige schalten lassen", "google ads agentur celle", "google ads agentur hannover", "google werbung für handwerker"

**Ausschließende Keywords:** kurs, lernen, schulung, zertifikat, selbst, selber, anleitung, tutorial, youtube, kostenlos, gratis, job, jobs, gehalt, ausbildung, praktikum, login, support, hotline, gutschein

**Titel (max. 30 Zeichen, geprüft):**
Google Ads einrichten lassen (28) · Google-Anzeige für 249 € netto (30) · Festpreis, kein Abo (19) · Kampagne in Ihrem Konto (23) · Start erst nach Ihrer Freigabe (30) · Google Ads Einrichtung Celle (28) · Keywords, Text, Einrichtung (27) · Markentrix aus Celle (20) · Für Betriebe in der Region (26) · Jetzt Anzeige anfragen (22) · Suchanzeige für 249 € netto (27) · Ads-Kampagne zum Festpreis (26) · Nur für Unternehmen (19) · Weniger teure Fehlklicks (24) · Rückmeldung in 24 Stunden (25)

**Beschreibungen (max. 90 Zeichen, geprüft):**
1. Wir recherchieren Suchbegriffe, schreiben Ihre Anzeige und richten die Kampagne ein. (84)
2. 249 € netto einmalig. Ihr Konto, Ihr Budget, Start erst nach Ihrer Freigabe. (76)
3. Mit Liste ausschließender Keywords gegen teure Fehlklicks und Check Ihrer Zielseite. (84)
4. Nur für Unternehmen. Rückmeldung werktags innerhalb von 24 Stunden. (67)

**Hinweis Markenrecht:** Google schränkt die Nutzung seiner Marke in Anzeigentexten ein. Werden Titel mit „Google“ abgelehnt, laufen die Varianten ohne „Google“ (Suchanzeige …, Ads-Kampagne …) weiter.

**Budget:** nicht festgelegt. Vorschlag erst mit euren Zahlen: Wert eines Auftrags, Anteil der Anfragen, die beauftragen, Ziel-Kosten pro Anfrage.
