# Aufgaben im Markentrix-Portal (aus dem Prüfbericht vom 21.11.2026)

Diese Punkte liegen nicht in der ElbDetail-Website, sondern im gemeinsamen Portal-Skript `portal.markentrix.de/static/js/site.js` oder in der Portal-Verarbeitung. **Änderungen am Skript wirken auf alle Kundenwebsites**, die es einbinden. Vorher auf einer Testseite prüfen.

## 1. Analytics-Widerruf technisch wirksam machen (A04, P1)

**Befund im ausgelieferten Skript (Stand 21.11.2026):**
- `banner()` → „Ablehnen“ ruft nur `merke('nein')` auf und schließt das Fenster. Wurde vorher „Erlauben“ geklickt (auch über „Statistik-Einstellungen“ auf derselben Seite), ist `gtag.js` schon geladen und sendet in diesem Seitenaufruf weiter.
- Die Cookies `_ga` und `_ga_<ID>` bleiben nach dem Widerruf stehen.
- Es gibt kein Consent Mode (`gtag('consent', …)`) und kein `window['ga-disable-<ID>']`.
- `anonymize_ip` wirkt in Google Analytics 4 nicht. Der Bannertext „Wir möchten anonym zählen“ trifft auf GA4 nicht zu.
- Das Fenster nennt keine Speicherdauer, keinen Anbieter und keine Drittlandübermittlung.
- `data-datenschutz` ist auf allen Seiten `/datenschutz.html`, auch auf den englischen Seiten unter `/en/`.

**Vorschlag (Kern, im Portal-Skript):**

```js
function gaAus(id) {
  window['ga-disable-' + id] = true;                       // gtag sendet nichts mehr
  if (window.gtag) window.gtag('consent', 'update', { analytics_storage: 'denied' });
  var host = location.hostname.split('.'), domains = [];
  for (var i = 0; i < host.length - 1; i++) domains.push(host.slice(i).join('.'));
  document.cookie.split(';').forEach(function (c) {
    var n = c.split('=')[0].trim();
    if (n === '_ga' || n.indexOf('_ga_') === 0) domains.concat(['']).forEach(function (d) {
      document.cookie = n + '=; Max-Age=0; path=/' + (d ? '; domain=.' + d : '');
    });
  });
}
function gaLaden(id) {
  if (window.__mkGa) { window['ga-disable-' + id] = false; window.gtag('consent', 'update', { analytics_storage: 'granted' }); return; }
  window.__mkGa = true;
  window.dataLayer = window.dataLayer || []; window.gtag = function () { window.dataLayer.push(arguments); };
  window.gtag('consent', 'default', { analytics_storage: 'granted', ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied' });
  window.gtag('js', new Date()); window.gtag('config', id);
  document.head.appendChild(el('script', { async: true, src: 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(id) }));
}
// im Banner: nein.addEventListener('click', function () { merke('nein'); gaAus(id); b.remove(); });
// in „Statistik-Einstellungen“: vor dem erneuten Fragen gaAus(a.id) aufrufen, nicht nur den Speicher leeren.
```

**Bannertext ohne „anonym“, mit Pflichtangaben**, z. B.: „Wir möchten mit Google Analytics (Google Ireland Limited) auswerten, wie unsere Website genutzt wird. Dabei setzt Google Cookies (bis zu 2 Jahre) und Daten können in die USA übermittelt werden. Nur mit Ihrer Zustimmung, jederzeit widerrufbar über „Statistik-Einstellungen“.“ Die englische Fassung zeigt das Portal auf Seiten mit `<html lang="en">`, dort mit Link auf `/en/datenschutz.html`.

**Abnahme mit Netzwerkprotokoll** (Browser-Entwicklertools, Filter `google-analytics.com` und `googletagmanager.com`):
1. Frischer Besuch ohne Auswahl → keine Anfrage an Google.
2. „Ablehnen“ → keine Anfrage, kein `_ga`-Cookie.
3. „Erlauben“ → `gtag/js` und `collect`-Anfragen.
4. „Statistik-Einstellungen“ → „Ablehnen“ auf derselben Seite → keine weiteren `collect`-Anfragen, `_ga`-Cookies gelöscht.
5. Seitenwechsel und Neuladen → weiterhin nichts.

## 2. Widerruf ohne Einwilligungsfeld annehmen (A06, P1)

Die Website sendet beim Widerruf (`typ: "widerruf"`) **kein Feld `einwilligung` mehr**. Rechtsgrundlage ist Art. 6 Abs. 1 lit. c DSGVO, eine Einwilligung darf keine Hürde sein. Pflicht sind `name`, `email` und **entweder** `vorgang` **oder** `nachricht` (Beschreibung des Vertrags).

- Das Portal muss `typ=widerruf` ohne `einwilligung` annehmen. **Solange es das nicht tut, scheitert der Widerruf mit 422**. Die Website zeigt dann WhatsApp, E-Mail und Telefon als Ausweg, aber das darf live nicht so bleiben.
- Die Eingangsbestätigung per E-Mail muss beim Widerruf **den Inhalt des Widerrufs** (Name, E-Mail, Vorgangsnummer bzw. Beschreibung) **sowie Datum und Uhrzeit des Eingangs** enthalten (§ 356a BGB), nicht nur die Vorgangsnummer.

## 3. Einwilligungsfeld der übrigen Formulare (A07)

Kontakt, Termin, Gutschein und Firmenkunden senden weiter `einwilligung: "ja"`. Das Häkchen bedeutet jetzt „Datenschutzhinweise zur Kenntnis genommen“, keine Einwilligung (Rechtsgrundlage Vertrag bzw. Vertragsanbahnung). Im Portal den Feldnamen bzw. die Anzeige entsprechend lesen und nicht als Marketing-Einwilligung verwenden.

## 4. Weitere Portal-Einstellungen

- **Empfänger für Anfragen** eintragen (bisher „Kein Empfänger eingetragen“).
- **Google-Bewertungen**: Abfrage läuft (geprüft 26.11.2026: 5,0 Sterne, 27 Bewertungen, 5 Rezensionen mit Text). Die Website übernimmt die Werte des Bausteins `data-mk="bewertungen"` in ihre eigenen Karten und in alle Zahlen mit `data-mk-bew="sterne|anzahl|stand"` (auch Terminseite und Ratgeber, dort über einen unsichtbaren Baustein). Liefert das Portal nichts, bleiben die festen Werte aus `content/site.json` stehen.
  - Wunsch ans Portal: `data-mk-bew` selbst füllen (wie im Skill beschrieben) und die Werte zusätzlich als Daten liefern (z. B. `data-*`-Attribute am `.mk-box`), dann muss die Website den angezeigten Text nicht auslesen. Die Website-Brücke bleibt damit verträglich.
  - Rezensionen kommen in der Sprache der Google-Abfrage (Deutsch); die englische Seite zeigt sie im Wortlaut und sagt das im Hinweis.
- **Buchungszeitraum** von 3 Wochen auf mindestens 3 Monate.
- **Eine Hauptadresse (Prüfbericht vom 21.11.2026, „HTTPS und einheitliche Hauptadresse“):** `https://elbdetail.de/` und `http://…` per 301 auf `https://www.elbdetail.de/` leiten (gleicher Pfad). Canonical, Sitemap und hreflang der Website nennen bereits `https://www.elbdetail.de/`.
- **Suchbegriffe im Prüf-Profil:** „Fahrzeugaufbereitung & Autoaufbereitung Celle“ ist der Seitentitel, kein Suchbegriff. Besser als zwei Einträge „Fahrzeugaufbereitung Celle“ und „Autoaufbereitung Celle“ führen. Die Website erfüllt seit dem 23.11.2026 trotzdem beide Schreibweisen (Titel und H1 der Startseite).

## 5. Hinweise zum automatischen Prüfbericht

- **„Keine überholten Angaben: Google Maps“** ist ein Fehlalarm. Die Karte steht auf `/kontakt.html` und wird erst nach Klick auf „Karte laden“ eingebunden, deshalb findet der Prüfer sie beim Abruf nicht. Die Datenschutzerklärung nennt jetzt ausdrücklich die Kontaktseite.
- **„Preise mit Hinweis zur Umsatzsteuer“** betraf nur die englischen Seiten: Der Prüfer erkennt „VAT“ nicht. Vom 23.11.2026 bis 31.12.2026 stand dort „no VAT (Umsatzsteuer) is charged“ (§ 19 Abs. 1 UStG). Ab 01.01.2027 ist René umsatzsteuerpflichtig; im Fußbereich jeder Seite und an den Preisen steht jetzt „All prices are final prices including 19% VAT“ (deutsch: „Endpreise inklusive 19 % Umsatzsteuer“). Die USt-IdNr. für das Impressum ist noch offen (`content/site.json → legal.vatId`), bis dahin entfällt dort der Abschnitt „Umsatzsteuer“.

## 6. Google Ads (Stand 26.11.2026, auf der Website umgesetzt)

- **Einwilligung:** Die Website hat jetzt ein eigenes Fenster „Datenschutz-Einstellungen“ mit zwei getrennten Punkten, „Statistik“ (Google Analytics) und „Werbeerfolgsmessung“ (Google Ads), beide standardmäßig aus. Die Knöpfe sind „Alle erlauben“, „Auswahl speichern“ und „Ablehnen“. Das Fenster des Portals bleibt per CSS verborgen. Die Statistik-Wahl gibt die Website an das Portal weiter (`mk_statistik:<site>` bzw. Klick auf dessen Knöpfe), das Portal lädt Google Analytics also wie bisher. Im Fußbereich steht „Datenschutz-Einstellungen“ statt „Statistik-Einstellungen“.
- **Google-Tag** `AW-18502160520` lädt erst nach Einwilligung in „Werbeerfolgsmessung“, mit `ad_personalization: denied` (kein Remarketing). Es gibt keinen GTM-Container, nur gtag.
- **Conversion „Termin angefragt“** (`w1VICISV_L8dEIihwvZE`): auf der Danke-Seite nach erfolgreichem Termin- oder Kontaktformular, nur mit Vorgangsnummer, je Vorgang einmal (`transaction_id`).
- **Conversion „WhatsApp-Klick“** (`5_ZNCNzz-78dEIihwvZE`): bei Klick auf jeden `wa.me/491727613807`-Link und auf „Stattdessen per WhatsApp senden“.
- **Conversion „Kauf“** (`Iv7CCM6tx9gdEIihwvZE`, eingebaut 30.12.2026): auf der Danke-Seite der Gutscheinbestellung mit Bestellwert (`value`, EUR) und Vorgangsnummer (`transaction_id`), je Vorgang einmal.
- **Conversion „Telefon-Klick“** (`x6rUCNGtx9gdEIihwvZE`, eingebaut 30.12.2026): bei Klick auf jeden `tel:`-Link, Wert 1 EUR, mit `transport_type: beacon`. Nicht über `onclick="return gtag_report_conversion(…)"` gelöst: Ohne Einwilligung ist `gtag` nicht geladen, der Link wäre dann tot. Die Website hängt das Ereignis an den gemeinsamen Klick-Handler und blockiert den Link nie. Anrufe über Anzeigen-Anruferweiterungen zählt Google zusätzlich selbst.
- **Hinweis zur Google-Mail „kein Google-Tag gefunden“:** Googles Prüfung sieht das Tag nicht, weil es erst nach Einwilligung lädt. Das ist so gewollt. Prüfen mit Google Tag Assistant: Seite öffnen, „Alle erlauben“, Termin absenden bzw. WhatsApp antippen.
- **Optional im Portal:** Das Portal-Fenster könnte dieselben zwei Punkte bekommen, damit auch andere Kundenseiten Google Ads sauber nutzen können. Für ElbDetail ist das nicht mehr nötig.

**Kauf-Conversion Gutschein (vorbereitet 04.12.2026, Label seit 30.12.2026 eingetragen):** Nach einer Gutscheinbestellung landet der Kunde auf `danke.html?typ=gutschein&ref=G…&wert=<Betrag>`. Sobald in Google Ads eine Conversion-Aktion „Gutschein bestellt“ (Kategorie Kauf, Wert je Conversion verwenden, Zählung „Eine“) angelegt ist, ihr Label in `content/site.json` unter `googleAds.conversions.gutschein` eintragen. Die Website sendet dann die Conversion mit Vorgangsnummer (transaction_id) und Bestellwert in EUR, nur mit Einwilligung, je Vorgang einmal. Hinweis: Das ist die Bestellung, nicht der Zahlungseingang (bezahlt wird danach per Überweisung oder PayPal). Pakete werden nicht online gekauft, sondern über die Terminanfrage gebucht (`typ=termin`, bestehende Conversion).

**Rabattcodes (eingebaut 09.12.2026):** Die Website hat keinen Shop (Katalog im Portal leer, kein `typ="bestellung"`). Auf Wunsch gibt es das Feld „Rabattcode“ deshalb im **Gutscheinformular** (`typ="gutschein"`) und in der **Terminanfrage** (`typ="termin"`). Prüfung nur auf Knopfdruck über `POST /api/rabatt/pruefen {code, zwischensumme}`; beim Absenden gehen `rabattcode`, `rabatt`, `zwischensumme` (vor Rabatt) und `summe` (nach Rabatt) mit. Gutschein: Der Gutschein behält seinen vollen Wert, nur der Kaufpreis sinkt. Termin: Rabatt auf den Richtpreis, die Anzahlung (ab 01.01.2027 30 % des vereinbarten Gesamtpreises, vorher 15 % des Richtpreises) rechnet vom Preis nach Rabatt. Im Portal die Anzahlung ebenfalls auf 30 % stellen.
- **OFFEN (Portal):** Laut Vertrag rechnet das Portal Rabattcodes nur bei `typ="bestellung"` nach. Prüfen bzw. ergänzen, dass das Portal den Code auch bei `gutschein` und `termin` annimmt, nachrechnet, die Nutzung zählt (Limit) und in Mail/Übersicht zeigt; Antwort bei Erfolg mit `rabatt:{code, abgezogen}`, bei Ablehnung 422 `errors.rabattcode`. Solange das fehlt, zeigt die Website den Rabatt an, René muss ihn aber selbst berücksichtigen.
- **OFFEN (Betrieb/Anwalt):** Aktionsbedingungen und Preisangaben zu Rabattaktionen (PAngV), z. B. ob Rabatte auf Gutscheine gelten.
- Die Referenz `docs/KASSE-RABATTCODE.md` liegt nicht im Repository `markentrix-os` (Stand Juli 2026); umgesetzt nach dem Skill „website-mit-portal-shop“.

## 7. Sicherheits-Kopfzeilen auf dem Webserver (Prüfbericht 26.11.2026: 0 von 5)

Die Kopfzeilen sendet der Webserver (Caddy), nicht die Website. Die Website setzt nur zusätzlich `<meta name="referrer" content="strict-origin-when-cross-origin">`. Vorschlag für den Caddy-Block der Domain `www.elbdetail.de`. Die CSP zuerst einige Tage als `Content-Security-Policy-Report-Only` laufen lassen und in der Browser-Konsole prüfen (Formulare, Termin, PayPal, Karte, Einwilligung „Alle erlauben“), danach scharf schalten:

```caddy
header {
	Strict-Transport-Security "max-age=31536000; includeSubDomains"
	X-Content-Type-Options "nosniff"
	X-Frame-Options "SAMEORIGIN"
	Referrer-Policy "strict-origin-when-cross-origin"
	Permissions-Policy "camera=(), microphone=(), geolocation=(), payment=(self \"https://www.paypal.com\"), interest-cohort=()"
	Content-Security-Policy "default-src 'self'; script-src 'self' https://portal.markentrix.de https://www.googletagmanager.com https://www.paypal.com https://*.paypal.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://portal.markentrix.de https://*.google.com https://*.google.de https://*.googletagmanager.com https://*.google-analytics.com https://*.g.doubleclick.net https://*.paypal.com https://*.paypalobjects.com; connect-src 'self' https://portal.markentrix.de https://*.google-analytics.com https://*.analytics.google.com https://*.googletagmanager.com https://*.g.doubleclick.net https://www.google.com https://www.google.de https://*.paypal.com; frame-src https://www.google.com https://*.paypal.com; font-src 'self'; form-action 'self' https://portal.markentrix.de; base-uri 'self'; object-src 'none'; frame-ancestors 'self'"
	-Server
}
```

Hinweise:
- `includeSubDomains` nur, wenn alle Subdomains HTTPS haben. Sonst weglassen.
- Die Website selbst nutzt keine Inline-Skripte. JSON-LD wird von der CSP nicht blockiert. `'unsafe-inline'` ist nur bei Stilen nötig, weil Portal-Bausteine und einzelne Bildausschnitte `style`-Attribute setzen.
- Gilt für alle Kundenseiten mit Portal-Skript sinngemäß (Domains anpassen).
