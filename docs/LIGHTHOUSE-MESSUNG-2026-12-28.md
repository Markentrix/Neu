# Optionale Ladezeit-Messung (Lighthouse) im Website-Check

Stand 28.12.2026. **Vorbereitet, aber ausgeschaltet**, bis auf dem Server ein Schlüssel gesetzt ist.

## Was es tut
Nach dem Check erscheint (nur wenn freigeschaltet) der Abschnitt „Ladezeit auf dem Smartphone messen (optional)“. Erst nach Klick ruft `api/messung.php` die PageSpeed-Insights-API von Google auf (Lighthouse, Smartphone-Profil). Angezeigt werden vier Werte (Geschwindigkeit, Zugänglichkeit, Bewährte Verfahren, Suchmaschinen-Grundlagen) und fünf Messgrößen (erster sichtbarer Inhalt, LCP, Blockierzeit, Layout-Verschiebung, Speed Index) mit Ampel, dazu echte Besucherdaten (LCP, CLS, INP), falls Google welche für die Adresse hat.

## Datenfluss (an Dritte, daher benannt)
- Gesendet wird nur die geprüfte Adresse, aus dem gespeicherten Ergebnis (nicht aus der Browser-Anfrage), mit unserem API-Schlüssel im Header. Keine Kontaktdaten, keine IP des Besuchers.
- Messwerte werden im Ergebnis im temporären Serverspeicher abgelegt (höchstens zwei Stunden), nicht in der internen Benachrichtigung und nicht in der Kurzfassung per E-Mail.
- Schutz: je IP 3 Messungen in 10 Minuten, insgesamt 60 pro Stunde, nur mit gültigem Ergebnis-Token, eine Messung je Ergebnis (zweiter Klick liefert das gespeicherte Ergebnis).

## Freischalten (Christian, nicht von mir erledigt)
1. Google-Cloud-Projekt: Dienst „PageSpeed Insights API“ aktivieren, API-Schlüssel erstellen, auf diese API beschränken. Das Kontingent hängt vom Google-Konto ab (vor dem Start in der Cloud Console nachsehen).
2. Auf dem Server die Umgebungsvariable `MX_PSI_KEY` mit dem Schlüssel setzen, so wie schon `MX_SMTP_*`. Schlüssel nie ins Repository. **Außerdem** in der Caddy-Datei der Seite `/api/messung.php` in beide Pfadlisten aufnehmen (Vorlage: `docs/server/markentrix-site.caddy`, Stand 30.12.2026). Bis dahin antwortet der Server auf `/api/messung.php` mit 404, die Schaltfläche würde ins Leere laufen.
3. Datenschutzerklärung (Abschnitt 5a, „Optionale Ladezeit-Messung“) und Nutzungsbedingungen von Google **vor** dem Einschalten juristisch prüfen lassen. Die Rechtsgrundlage (Einwilligung durch Klick) und die Angabe „Verarbeitung auch außerhalb der EU möglich“ sind meine Formulierung, nicht geprüft.
4. Testen: Check starten, Schaltfläche erscheint, Messung läuft durch. Ohne Schlüssel erscheint keine Schaltfläche; `messung.php` antwortet dann `off`.

## Geprüft (lokal)
`php -l`; echter Ablauf gegen eine **Attrappe** der Google-API (nicht gegen Google): Schlüssel im Header, Strategie „mobile“, Ergebnis, Zwischenspeicherung (genau ein Aufruf), falscher und abgelaufener Token, Fehlerfall, Ratenbegrenzung, Zustand ohne Schlüssel; Browsertests (Schaltfläche nur bei Freischaltung, kein Abruf ohne Klick, Fehlermeldung, Ergebnis als Text, 390 px ohne Überlauf); Screenshot.

## NICHT geprüft / OFFEN
- Echte Antwort der Google-API (Felder aus der Dokumentation übernommen, nicht gegen Google getestet), Dauer und Kontingent im Echtbetrieb.
- Ob Google Seiten mit Schutz gegen Testbrowser messen kann (dann Meldung „nicht möglich“).
- Aussage der Werte: eine Messung schwankt; Anzeige ist als Anhaltspunkt formuliert, kein Ranking-Versprechen.
- Alternative ohne Dritte: Lighthouse selbst auf einem Server mit Node und Chromium betreiben. Nicht umgesetzt, weil beim aktuellen PHP-Hosting nicht möglich.
