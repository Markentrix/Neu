# Google-Ads-Landingpage Markentrix

Eigenständige Seite für bezahlten Traffic. Eine statische Datei (`index.html`), Schriften und Bilder lokal unter `assets/`, keine Fremd-CDNs.
Vorschlag für den Pfad: `markentrix.de/erstgespraech/`. Die Seite ist auf `noindex` gesetzt, damit sie der Startseite bei Google keine Konkurrenz macht.

## Vor dem Livegang (OFFEN)

1. **Webhook eintragen:** In `index.html` oben im Skript `MK.endpoint` = die Adresse, an die das bestehende Kontaktformular sendet (POST, JSON).
   Ohne Eintrag öffnet sich als Rückfall das E-Mail-Programm mit allen Angaben an info@markentrix.de.
2. **Terminbuchung:** `MK.bookingUrl` = Link zum Kalender im Markentrix-Portal. Ohne Eintrag wird der Knopf auf der Danke-Ansicht ausgeblendet.
3. **Tracking:** `MK.gtmId` mit der Container-ID des Google Tag Managers füllen. Der Tag Manager wird erst geladen, wenn `window.mkConsentGranted()` aufgerufen wird. Das Cookie-Banner der Hauptseite muss auf dieser Seite eingebunden sein und diese Funktion nach Zustimmung aufrufen. Bis dahin landen die Ereignisse nur im `dataLayer` und werden nachgereicht, sobald der Tag Manager lädt.
6. **Logo:** `assets/img/logo-platzhalter.svg` ist nachgezeichnet. Durch die echte Logodatei ersetzen.
7. **Zu bestätigen:** Wer die Bewertungsanfrage auslöst (automatisch oder von Hand). Die Texte sagen dazu bewusst nichts, bis das geklärt ist.
4. **Google-Bewertungen:** Die Zahl steht in `<span data-mk-bew="anzahl">`. Wenn das Portal-Skript `site.js` mit Site-ID eingebunden wird, kommt die Zahl live aus dem Portal.
5. **Nikolaus-Special:** Endet automatisch am 6.12.2026 um 23:59 (`MK.dealEnd`). Danach sind Leiste und Rabattpreis ausgeblendet.

## Conversions für Google Ads

| Event (dataLayer) | Auslöser | In Google Ads anlegen als |
|---|---|---|
| `generate_lead` | Formular erfolgreich gesendet. Enthält `lead_qualitaet` (heiss/warm/kalt) und `value` (100/40/5 €) | **Primäre Conversion**, Wert aus `value` übernehmen |
| `click_phone` | Klick auf eine Telefonnummer | Sekundär (oder primär, wenn Anrufe wichtig sind) |
| `click_whatsapp` | WhatsApp-Knopf nach dem Senden | Sekundär |
| `form_start`, `form_step`, `calc_used` | Formular begonnen, Schritt geschafft, Rechner benutzt | Nur Beobachtung, keine Gebotsgrundlage |

Mit dem Wert pro Lead lernt die Gebotsstrategie „Conversion-Wert maximieren" heiße Leads höher zu gewichten als kalte.

## Positionierung: System statt Website

Die Seite verkauft das „Markentrix-System“ mit fünf Stationen: Gefunden werden → Anfrage annehmen → Im Portal ordnen → Termin eintragen → Bewertung erhalten (und wieder von vorn).
Jede Station besteht nur aus Leistungen, die laut Preisseite in den Stufen enthalten sind. Das Formular zeigt nach Schritt 2 eine persönliche Stufen-Empfehlung mit Preis.

## Was beim Webhook ankommt

`ziel`, `stufe_empfohlen`, `mitarbeiter`, `start`, `budget`, `name`, `firma`, `telefon`, `email`, `website`, `lead_score`, `lead_qualitaet`, `variante`, dazu `gclid`, `gbraid`, `wbraid` und `utm_*`, wenn vorhanden.
Mit der `gclid` lassen sich später abgeschlossene Aufträge als Offline-Conversion an Google Ads zurückmelden. Das ist das stärkste Signal für gute Leads.

Lead-Score: Mitarbeiter (0–3) + Start (0–3) + Budget (−3 bis 3) + Ziel (0–1). Ab 7 Punkten „heiss“, ab 4 „warm“.

## Text passend zur Anzeigengruppe

Den Parameter `?b=` an die finale URL der Anzeige hängen:

| Parameter | Überschrift |
|---|---|
| (keiner) | Ein System für alle Anfragen. Vom ersten Klingeln bis zum Termin. |
| `?b=handwerk` | Sie auf der Baustelle. Das System nimmt die Anfrage an. |
| `?b=werkstatt` | Vom Anruf bis zum Termin. Auch wenn Sie unterm Auto liegen. |
| `?b=b2b` | Jede Anfrage an einem Ort. Für Ihr ganzes Team. |
| `?b=telefon` | Ihr Telefon ist ab jetzt immer besetzt. |

## Hinweise

- Bilder sind aus den Screenshots der Live-Seite ausgeschnitten (Referenz ElbDetail, Beispielansicht Portal, Foto Christian Wien). Das Foto hat nur 96 px; besser die Originaldatei einsetzen.
- Schriften (Archivo, Source Sans 3) wurden nach den Screenshots gewählt. Wenn die Live-Seite andere Dateien nutzt, diese übernehmen.
