# Rollenführung Setter und Closer (Stand 30.12.2026, Branch `ux-ueberarbeitung`)

## Wo was steht
- Inhalt (Aufgaben A–F, Grenzen, Kurzhilfen, Kennzahlen-Definitionen): `portal/app/rollenfuehrung.py`, Endpunkt `GET /api/vertrieb/rollenfuehrung`. Eine Quelle, kein Text doppelt gepflegt.
- Seite „Deine Rolle“ (Menü „Wissen & Konto“): `static/js/rolle.js`. Kurzhilfen (eingeklappt, nur der passende Schritt): Setter-Gesprächsbogen, Closer „Übergabe lesen“, Closer „Ergebnis“.
- Gesprächsbogen: siebte Frage „Rahmen“ (Anlass, Zeitpunkt, Budget, freiwillig); je Frage „Woher kommt das?“ (vom Interessenten bestätigt / Einschätzung des Setters / noch zu klären). Alte Bögen bleiben gültig.
- Übergabe (`uebergabe.uebersicht`): Kurzfassung in vier Sätzen, Bereiche A–G, Herkunft je Angabe, gesammelte offene Punkte, Status und „nächste Aktion liegt bei …“.
- Mindestangaben vor dem Übergeben (`uebergabe.pruefung`, serverseitig, 422 mit Liste): Unternehmen, erreichbarer Ansprechpartner, Bedarf/Anlass im Bogen, dokumentiertes Interesse (Antwort des Interessenten oder gebuchter Termin), bei Status „Termin“ der gebuchte Termin, Closer gewählt. Budget und Entscheidungsprozess lösen nur einen Hinweis aus.
- Closer: „Übergabe übernehmen“ oder „Mit Rückfrage zurückgeben“. Setter: Rückfrage beantworten und „Ergänzt, zurück an den Closer“. Migration `224_uebergabe_status.sql` (`uebergabe_status`, `uebergabe_rueckfrage`, `uebergabe_status_am`).
- Neue Kontakt-Ergebnisse: „Aktuell nicht passend“ (abgelegt wie „Kein Interesse“, aber ohne Eintrag auf der Sperrliste) und „Weitere Klärung erforderlich“ (offen, Wiedervorlage 2 Tage).

## Unverändert
Sichtbarkeit der Leads, Provisionen, Zuständigkeit (die Rückfrage ändert den Closer nicht), Schalter „Übergabe an Closer“ (Standard weiterhin AUS), Abschlussprozess („Kunde sagt Ja“, „Zum Kunden machen“, Kunden-Onboarding). Es gibt keine zweite Checkliste.

## Offene fachliche Fragen (bitte entscheiden, nichts davon ist erfunden oder festgelegt)
1. ~~Stattgefundenes Gespräch~~ **Entschieden 31.12.2026:** Wer das Gespräch führt, erfasst danach ein Ergebnis (mit Notiz bzw. Grund). Das gilt als Beleg. Die Kennzahl zählt gebuchte Gespräche mit einem solchen Ergebnis nach dem Termin.
2. **Rollen- und Provisionswirkung der Übernahme:** „Übernommen“ ist nur ein Arbeitsstatus. Provisionsaufteilung hängt weiter nur an der bestehenden Zuteilung. Soll sich daran etwas knüpfen (z. B. Aufteilung erst nach Übernahme)? Das wäre eine Geldentscheidung.
2. **Entschieden 31.12.2026:** Provisionswirkung der Übernahme bleibt unverändert (so lassen).
3. **Entschieden 31.12.2026:** Closer können Angebote laut Katalog selbst erstellen und senden (`routes_closerangebot.py`, Karte „Angebot aus dem Katalog“ im Schritt „Ergebnis“). Nur Pakete mit festem Preis, Preise nur vom Server, gesperrte Leads ausgeschlossen, alles protokolliert. Admin-Schalter „Closer erstellen Angebote selbst“ unter Einstellungen (Standard AUS, weil es Preise betrifft). Pakete mit „ab“-Preis oder „nur auf Anfrage“ laufen weiter über die Angebotsanfrage.
4. **Entschieden 31.12.2026:** Der Katalog ist die Preisliste im System (`v_preise_aktuell`). Angebote kommen nur daraus.
5. **Entschieden 31.12.2026 (wie am sinnvollsten):** Es bleibt bei der heutigen Regel. Zuvor die Frage: **Interesse „dokumentiert“:** Als Beleg gelten aktuell Status „Antwort“, „Termin“ oder „Angebot“ oder ein gebuchter Termin. Eine eigene Notiz „Interesse bestätigt“ gibt es nicht. Reicht das?
6. **Mündliche Zusagen / intern bestätigte Zusagen** bei der Übergabe an die Umsetzung: Es gibt dafür kein eigenes Feld, sie gehören in die Übergabe-Notizen bzw. die Kundenakte. Soll es ein Feld geben?
7. **Entschieden 31.12.2026 (wie am sinnvollsten):** Keine Änderung am Ablauf, die Prüfung bleibt beim Anwalt. **Rechtliches:** Die Ansprache-Regeln (Kontakt nur über freigegebene Kanäle) sind unverändert und gehören weiter in die Anwaltsprüfung (`docs/ANWALT-CHECKLISTE.md`).

## Geprüft (Testumgebung)
`t284` (59 Prüfungen) spielt einen fiktiven Ablauf durch: Erstkontakt → Übergabe abgelehnt (fehlende Mindestangaben) → Qualifizierung → Termin → Übergabe → Rückfrage → Ergänzung → Übernahme → Angebot → Abschluss melden, dazu Rollenseite, Kennzahlen und Oberfläche (390 und 1280 px). Der Schritt „Kunden-Onboarding“ selbst wird weiter von den bestehenden Tests abgedeckt.
