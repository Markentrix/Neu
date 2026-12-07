# Änderung markentrix.de: Google-Ads-Messung mit Einwilligung

Damit Google Ads sieht, welche Anzeige eine Anfrage gebracht hat, braucht die Seite das Google-Ads-Tag. Das ist Werbe-Tracking und darf nur mit Einwilligung laufen. Bisher fragt der Banner nur nach „Statistik“.

Diese Mappe enthält die fertige Änderung. Sie muss auf den Server von markentrix.de. Ich habe keinen Zugriff darauf.

## 1. `consent.js` ersetzen

Datei: `consent.js` in diesem Ordner → ersetzt `/assets/consent.js` auf markentrix.de. Danach die Versionsnummer `?v=…` in den Seiten erhöhen, damit Browser die neue Datei laden.

Was sich ändert (alles andere ist unverändert, auch Texte und Farben):

- Neue Kategorie **„Marketing – Google Ads Conversion-Messung“**. „Alle akzeptieren“ schließt sie ein, „Nur notwendige“ nicht.
- Mit Zustimmung: `ad_storage` und `ad_user_data` auf `granted`, Google-Ads-Tag laden. `ad_personalization` bleibt `denied`, es gibt also keine personalisierte Werbung und kein Remarketing.
- Widerruf: `_gcl…`-Cookies werden gelöscht, die Seite lädt neu.
- `VERSION` 2 → 3: Alle Besucher sehen den Banner einmal neu, weil ihre alte Einwilligung die neue Kategorie nicht abdeckt.
- `window.mxConsent.marketing()` liefert die Zustimmung. Die Landingpage nutzt das.

**Vor dem Hochladen eintragen:** In der ersten Zeile `ADS_ID='AW-XXXXXXXXXX'` durch eure Google-Ads-ID ersetzen. Solange der Platzhalter drinsteht, lädt kein Ads-Tag.

Getestet (lokal, ohne echte Google-Aufrufe):

| Auswahl | Gespeichert | Ads-Tag | Conversion | gclid/UTM in der Anfrage |
|---|---|---|---|---|
| Alle akzeptieren | Statistik ja, Marketing ja | geladen | gesendet | ja |
| Nur Marketing | Statistik nein, Marketing ja | geladen | gesendet | ja |
| Nur notwendige | beides nein | nicht geladen | nicht gesendet | nein |
| Marketing widerrufen | Marketing nein | `_gcl_au` gelöscht, Neuladen | – | – |
| Alte Einwilligung (v2) | – | – | Banner erscheint neu | – |

## 2. Google Ads einrichten

1. Google Ads › Ziele › Conversions › Neue Conversion-Aktion › Website › manuell einrichten.
2. Kategorie „Lead-Formular senden“, Wert „Unterschiedliche Werte“, Zählung „Eine“.
3. Unter „Tag einrichten“ › „Google-Tag selbst installieren“ stehen:
   - die **ID** `AW-…` → in `consent.js` als `ADS_ID`
   - das **Label** → in der Landingpage `MK.adsConversion = "AW-…/Label"`
4. Diese Conversion als **primär** markieren. Die aus GA4 importierte `generate_lead`, falls vorhanden, auf sekundär setzen, sonst zählt jeder Lead doppelt.

## 3. Datenschutzerklärung ergänzen

Entwurf, bitte rechtlich prüfen lassen (z. B. mit dem IHK-Rechtscheck). Die Formulierungen folgen dem Stil der bestehenden Abschnitte.

**Abschnitt 11, Einleitung:** „…ob Sie der Nutzung von Statistikdiensten zustimmen“ ändern in:

> …ob Sie der Nutzung von Statistikdiensten und der Messung des Erfolgs unserer Google-Anzeigen zustimmen (siehe Abschnitte 12 und 12a).

**Abschnitt 11, Eintrag `mx-consent`:**

> Speichert Ihre Auswahl im Einwilligungsbanner (Statistik ja/nein, Marketing ja/nein, Zeitpunkt). …

**Abschnitt 11, Eintrag `mx-utm`, und Abschnitt 5:** „Nur wenn Sie der Statistik zugestimmt haben“ ändern in:

> Nur wenn Sie der Statistik oder dem Marketing zugestimmt haben: …, einschließlich der Google-Klick-Kennung (gclid), wenn Sie über eine Google-Anzeige gekommen sind.

**Abschnitt 12: Satz anpassen.** „Google Signals und Werbefunktionen sind deaktiviert.“ bleibt für Google Analytics richtig. Darunter neu:

> ### 12a. Google Ads Conversion-Messung (nur mit Einwilligung)
> Sofern Sie im Einwilligungsbanner der Kategorie „Marketing“ zustimmen, nutzen wir die Conversion-Messung von Google Ads, einem Dienst der Google Ireland Limited, Gordon House, Barrow Street, Dublin 4, Irland („Google“). Wenn Sie über eine unserer Google-Anzeigen auf unsere Website kommen, setzt Google die Cookies _gcl_au und _gcl_aw (Laufzeit bis zu 90 Tage). Senden Sie anschließend ein Formular ab oder buchen einen Termin, erfährt Google, dass zu dieser Anzeige eine Anfrage eingegangen ist, und wir sehen in Google Ads, welche Anzeigen Anfragen bringen. Ihren Namen oder Ihre Kontaktdaten erhält Google dabei nicht. Wir nutzen keine personalisierte Werbung und kein Remarketing.
>
> Zweck: Erfolgsmessung und Steuerung unserer Anzeigen. Rechtsgrundlage: Ihre Einwilligung nach Art. 6 Abs. 1 lit. a DSGVO und § 25 Abs. 1 TDDDG, jederzeit widerrufbar über „Cookie-Einstellungen“ im Seitenfuß. Es kann eine Übermittlung an die Google LLC, USA, erfolgen; Google ist unter dem EU-US Data Privacy Framework zertifiziert (Art. 45 DSGVO). Datenschutzerklärung von Google: https://policies.google.com/privacy

**Hinweis Google-Anforderung:** Google verlangt für Nutzer im EWR Consent Mode v2 und eine Einwilligung für `ad_user_data`. Beides erfüllt die neue `consent.js`.

## Reihenfolge

1. Conversion-Aktion in Google Ads anlegen (ID und Label notieren).
2. `ADS_ID` in `consent.js` eintragen, Datenschutzerklärung ergänzen, beides gleichzeitig hochladen.
3. In der Landingpage `MK.adsConversion` eintragen, Landingpage nach `https://markentrix.de/erstgespraech/` hochladen.
4. Mit Google Tag Assistant prüfen: Banner „Alle akzeptieren“, Formular mit dem Vermerk TEST absenden. In Google Ads erscheint die Conversion nach einigen Stunden.
