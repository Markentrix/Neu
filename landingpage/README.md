# Google-Ads-Landingpage Markentrix

Eigenständige Seite für bezahlten Traffic. Eine statische Datei (`index.html`), Schriften und Bilder lokal unter `assets/`. Nutzt Formular-Endpunkt, Cookie-Banner und Terminbuchung von markentrix.de.
Vorschlag für den Pfad: `markentrix.de/erstgespraech/`. Die Seite ist auf `noindex` gesetzt, damit sie der Startseite bei Google keine Konkurrenz macht.

## Anbindung (aus markentrix.de übernommen)

- **Anfragen:** `POST /api/anfrage.php` (JSON), derselbe Endpunkt wie das Kontaktformular. Feldnamen wie dort: `quelle`, `name`, `firma`, `email`, `tel`, `website`, `thema`, `stufe`, `kanal`, `unternehmer`, `einwilligung`, `nachricht_text`. Die Antworten aus dem Formular und die Lead-Qualität stehen lesbar in `nachricht_text`. Zusätzlich gehen `lead_score`, `lead_qualitaet`, `stufe_empfohlen`, `variante`, `gclid`, `gbraid`, `wbraid`, `utm_*` mit.
- **Einwilligung und Messung:** Die Seite lädt `/assets/consent.js` der Hauptseite: gleiches Cookie-Banner, Google Analytics 4 (`G-E1VP4SYQ7K`) und Metricool erst nach Zustimmung. Events werden wie in `site.js` mit `gtag('event', …)` gesendet.
- **Google-Bewertungen:** live aus dem Portal (`https://portal.markentrix.de/site/mk_6xb7iXYlvoTa/bewertungen`, gleiche Site-ID wie die Startseite). Ohne Antwort bleibt der feste Text „11 Google-Bewertungen (Stand November 2026)“ stehen.
- **Logo:** echte Datei von markentrix.de (`assets/img/markentrix-logo.svg`), ohne Link zur Startseite, damit Besucher auf der Landingpage bleiben.
- **Schriften:** dieselben Dateien wie markentrix.de (`/fonts/…`), eigene Kopie als Rückfall.
- **Terminbuchung:** Widget aus dem Portal (`https://portal.markentrix.de/static/js/erstgespraech.js`) im Abschnitt `#termin`. Die Portal-Schnittstelle erlaubt nur den Ursprung `https://markentrix.de`. Die Seite muss deshalb genau dort liegen, nicht unter `www.` oder einer Testdomain. Sonst erscheint der Hinweis mit Telefonnummer.

**Voraussetzung:** Die Seite muss auf `https://markentrix.de/…` liegen, sonst greifen `/api/anfrage.php`, `/assets/consent.js` und die Terminbuchung nicht. Vorschlag: `https://markentrix.de/erstgespraech/`.

## Noch offen

1. **Google Ads misst noch nicht.** Auf markentrix.de gibt es weder Google Tag Manager noch ein Google-Ads-Tag, nur Google Analytics 4. Das Cookie-Banner fragt nur nach Statistik, nicht nach Werbung. Möglichkeiten:
   - GA4 mit Google Ads verknüpfen und `generate_lead` als Conversion importieren. Ohne Einwilligung in Werbezwecke ist das nur eingeschränkt zulässig und messbar.
   - Banner um eine Kategorie „Marketing“ erweitern (`ad_storage`, `ad_user_data`) und das Google-Ads-Tag laden. Das ändert Banner und Datenschutzerklärung und braucht deine Freigabe.
   - Ohne Cookies: Abschlüsse per `gclid` aus den Anfragen als Offline-Conversion in Google Ads hochladen.
2. **`/api/anfrage.php` prüfen:** Ob der Server die Zusatzfelder (`lead_score`, `gclid` …) speichert oder nur bekannte Felder übernimmt, ist von außen nicht sichtbar. `nachricht_text` kommt in jedem Fall an. Bitte eine als Test gekennzeichnete Anfrage nach dem Hochladen absenden.
3. **Social Media** wird inzwischen als eigenes Angebot verkauft, ist aber nicht Teil der drei Stufen. Die Landingpage nennt es nur unter „nicht im Festpreis“.

## Conversions für Google Ads

| Event (dataLayer) | Auslöser | In Google Ads anlegen als |
|---|---|---|
| `generate_lead` | Formular gesendet (`lead_type: kontaktformular`, `value` 100/40/5 € nach Lead-Qualität) oder Termin im Portal gebucht (`lead_type: terminbuchung`, `value` 100 €) | **Primäre Conversion**, Wert aus `value` übernehmen |
| `click_phone` | Klick auf eine Telefonnummer | Sekundär (oder primär, wenn Anrufe wichtig sind) |
| `click_whatsapp` | WhatsApp-Knopf nach dem Senden | Sekundär |
| `form_start`, `form_step`, `calc_used` | Formular begonnen, Schritt geschafft, Rechner benutzt | Nur Beobachtung, keine Gebotsgrundlage |

Events gehen per `gtag` an GA4, sobald eingewilligt wurde. Mit dem Wert pro Lead lernt die Gebotsstrategie „Conversion-Wert maximieren" heiße Leads höher zu gewichten als kalte.

## Positionierung: System statt Website

Die Seite verkauft das „Markentrix-System“ mit fünf Stationen: Gefunden werden → Anfrage annehmen → Im Portal ordnen → Termin eintragen → Bewertung erhalten (und wieder von vorn).
Jede Station besteht nur aus Leistungen, die laut Preisseite in den Stufen enthalten sind. Das Formular zeigt nach Schritt 2 eine persönliche Empfehlung mit Preis: eine der drei Stufen oder, wer seine Website behalten will, ein Agent-Paket (ONE, BUSINESS, KOMPLETT).

## Lead-Bewertung

Mit der `gclid` lassen sich abgeschlossene Aufträge später als Offline-Conversion an Google Ads zurückmelden. Das ist das stärkste Signal für gute Leads.

Lead-Score: Mitarbeiter (0–3) + Start (0–3) + Budget (−3 bis 3) + Ziel (0–1) + Website (0–1). Ab 7 Punkten „heiss“, ab 4 „warm“.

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
