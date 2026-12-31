# Prüfliste: externe Zustellung und Integrationen (B07)

Diese Punkte lassen sich nur auf dem echten Server mit echten Konten prüfen. Jeder Punkt: durchführen, Ergebnis eintragen (ok / Fehler + Notiz).
Dieser Text wurde mit KI-Unterstützung vorbereitet.

## 1. Mail (SMTP, Zustellbarkeit)
- [ ] Admin → Einstellungen → E-Mail: „Testmail senden“ an eine eigene Adresse. Kommt an, Absender stimmt, nicht im Spam.
- [ ] Domain `markentrix.de`: SPF, DKIM, DMARC beim Mail-Anbieter eingerichtet (Mail-Tester oder Gmail „Originalnachricht anzeigen“: SPF/DKIM/DMARC = PASS).
- [ ] Mail an eine nicht existierende Adresse senden: Rückläufer erscheint im Portal (Zeitleiste „Mail nicht zugestellt“).
- [ ] Mail-Freigabe: eine Mahnung vormerken lassen, freigeben, Mail kommt an, Mahnstufe der Rechnung steigt.
- [ ] Kalendereinladung (termin.ics) in Gmail, Outlook und iPhone-Kalender öffnen; Absage über den Link: Eintrag wird als abgesagt angezeigt.

## 2. Push (iOS/Android)
- [ ] App auf dem iPhone zum Home-Bildschirm hinzufügen, Push erlauben, „Test-Push“ senden. Kommt an (Sperrbildschirm und App offen).
- [ ] Gleiches mit Android (Chrome).
- [ ] Push bei App geschlossen und Handy gesperrt (nach 5 Minuten wiederholen).
- [ ] „In 1 Stunde erinnern“ wählen: Erinnerung kommt nach etwa einer Stunde.

## 3. Zahlung (PayPal/Webhooks)
- [ ] Sandbox-Konto: Testbestellung im Shop mit PayPal.Me-Link; Bestellung erscheint im Portal, Status „bezahlt“ setzt der Betrieb von Hand.
- [ ] Gleiche Bestellung zweimal absenden (Doppelklick): nur eine Bestellung.
- [ ] Gutschein einlösen, Teilbetrag und voller Betrag.
- [ ] Bankimport (CSV) zweimal hintereinander mit derselben Datei: zweiter Lauf bucht nichts mehr („bereits gebucht“).

## 4. Termine extern
- [ ] Öffentliche Buchung: Termin buchen, verschieben (Link aus der Mail), absagen. Je Schritt Mail an Kunde und Closer.
- [ ] Angebotsseite: Terminvorschlag wählen, Closer bekommt Push und Mail.

## 5. Backup und Wiederherstellung
- [ ] `sudo mkctl restore-test` meldet „ok“ (Docker-Lauf, wurde hier nicht getestet).
- [ ] `sudo mkctl selbsttest` meldet „alles in Ordnung“.

Bei Fehlern: Zeitpunkt, betroffene Adresse oder Bestellnummer und die letzten Zeilen von `docker logs mk-portal --tail 100` notieren (keine Passwörter einfügen).
