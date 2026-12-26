# Markentrix · Masterclass-Überarbeitung · 26.12.2026
**Freigabestatus: BLOCKIERT für Produktion, bis Browser- und Server-Gates bestanden sind.**
Keine Übertragung nach GitHub oder Hetzner erfolgt. Keine echten Testanfragen oder Buchungen ausgelöst.

## Grundlage und Anwendung
Repository Markentrix/Neu, Branch claude/hopeful-bell-fov3tm,
Basiscommit 1117f4acb9b6943205e13863bede77e882931f72.
Lokale Arbeitskopie: 411 Quelldateien und Ressourcen, Git-Blob-SHA vor Änderungen abgeglichen.
Die Integration hat Branch-Erstellung mit HTTP 403 abgelehnt. Die ZIP ist ein Snapshot der relevanten
Webquellen, kein Ersatz für das vollständige Repository samt Konfigurationen und Historie.
Den Patch im bestehenden Repository auf einem neuen Branch prüfen und anwenden:
```bash
git status --short
git rev-parse HEAD
git switch -c masterclass/2026-12-26 1117f4acb9b6943205e13863bede77e882931f72
git apply --check /pfad/markentrix-masterclass.patch
git apply /pfad/markentrix-masterclass.patch
python3 tools/qa.py
node tools/tests/masterclass-logic.mjs
python3 tools/tests/masterclass-static.py
git diff --check
```
Bei abweichender Basis zuerst den Diff prüfen und Konflikte fachlich lösen. Nicht blind überschreiben.
Generiertes dist/ nach Projektkonvention mit aufnehmen. Keine Server-Konfiguration aus diesem Paket ersetzen.
Originale Preise, URLs, Titel und Canonicals blieben erhalten. Die drei bestehenden Paketstufen sind
unverändert. Kein ungeprüftes Leistungsversprechen, keine künstlichen Testimonials.

## Abnahmeprotokoll
| Gegenstand | Status | Nachweis |
|---|---|---|
| Quellstand | PASS | 411 originalgetreue Dateien/Ressourcen |
| Build, Regression, statische SEO-, Crawl-, Keyword-QA | PASS | 94 Seiten, 0 Fehler, 4 Hinweise (vorher 31); alle vier Hinweise zu legitimen dekorativen Bildern mit leerem alt |
| Existierende HTML-Pfade, Titel, Canonicals, Sitemap | PASS | 94 HTML-Pfade und 88 Sitemap-URLs unverändert, sämtliche Titel/Canonicals identisch |
| Lokale Assets, Alt-Attribute, Formular-Labels, IDs und JSON-LD Syntax | PASS | 94 HTML-Dateien, 0 Fehler (tools/tests/masterclass-static.py) |
| JavaScript-Syntax | PASS | node --check aller static-JS und neuer Testdateien |
| Lead-Annahme, Einwilligung, Herkunft, Fehler, Timeout und Kalenderstatus | PASS (isoliert) | VM-Test mit tatsächlicher Produktions-JS und simuliertem DOM/HTTP |
| Visuelle Prüfung (Desktop/Mobil), 188 Seiten-/Viewportkombinationen | MANUAL | Playwright-Skript mit lokalem Routing vorhanden; Chromium-Programm fehlte in Arbeitsumgebung |
| Tastatur, Screenreader, axe, Kontrast, reale Web Vitals | MANUAL | echte Browser- und Geräteprüfung fehlt; keine WCAG-Zertifizierung |
| PHP, SMTP, CRM/Portal, externe Kalender-API, tatsächliche Zustellung | MANUAL | unveränderte Backend-Dienste, PHP-Runtime fehlt lokal; auf Staging durchführen |
| Datenschutz und Inhalte (verbindliche rechtliche Bewertung) | MANUAL | keine externen rechtlichen Prüfungen; bestehende Rechtstexte nicht umgeschrieben |
| Search Console / GA4 / Deploy / Ergebnis | MANUAL | Produktionszugriff und echte Messung fehlen; keine Ranking-/Lead-Garantie |
| Live-Produktion | BLOCKIERT | GitHub 403, keine Freigabe und kein Deployment |

## Änderungen
- Editorialer, CI-konformer Einstieg; echte Projektbilder und Inhaberporträt statt Stock/AI.
- Direkte Navigation zu Kompetenzen; klarere Nutzenführung für mittelständische Unternehmen.
- Referenzen, Mittelstandsseite, Leistungsseiten, Preise und Kontaktstrecke überarbeitet.
- Kontaktfelder reduziert, optionale Qualifizierung zusammengefasst, Stufenübergabe synchronisiert.
- Statusmeldung neben Kalender statt Überschreiben des Widgets, Wiederholung bei Ladefehler,
  Wartezeit und Fallback bei verzögerter Einbettung.
- Formular bestätigt nur HTTP-Erfolg mit explizitem JSON ok:true, verhindert doppelte
  parallele Versuche, vermeidet falsche Erfolgsmeldungen und behandelt Timeout separat.
- Statistik nur mit Einwilligung. Versuche, Annahmen und Fehler getrennt; generate_lead
  nur bei akzeptierten vertrieblichen Anfragen oder vom Portal bestätigter Buchung.
  Check-Report, PDF und Bewerbung sind eigene Ereignisse. Eine Annahme ist keine
  verifizierte Zustellung und kein qualifizierter Lead.
- Zugängliche Kartentitel und eindeutige CTA-Bezeichnungen. Bestehende URLs erhalten.

## Vor Veröffentlichung zwingend
1. Auf Staging vollständige QA, Playwright und existierende Browser-Tests ausführen.
   Playwright muss installiert sein, Chromium verfügbar. Beispiel:
   `PW_DIR=/pfad/zum/node-projekt CHROMIUM=/pfad/zu/chromium MX_SCREENSHOTS=/tmp/mx-shots node tools/browser_tests/masterclass.mjs`
   Ohne CHROMIUM nutzt Playwright den eigenen installierten Chromium-Browser.
   Screenshots prüfen (320/390/768/1440/1920), insbesondere Header, Startseite, Preise,
   Kontakt, Leistungsseiten, Modal, Unterseiten; Tastatur, Zoom, Kontrast und axe prüfen.
2. PHP-Lint, serverseitige Tests (tools/portal_lead_test.py nach dessen Anleitung),
   kontrollierte eindeutig gekennzeichnete Testanfrage auf Staging: API-Response,
   echte E-Mail-Zustellung und CRM-Eintrag prüfen. Webinar/Termin-Widget-Event und
   realen Kalender auf Staging bzw. mit einem Testslot prüfen; keine Kundentermine blockieren.
3. GA4 DebugView mit/ohne Consent durchtesten. generate_lead als vertriebliches
   Schlüsselereignis konfigurieren; form_start/form_submit, Website-Check und PDFs
   nicht als Leads auswerten. Enhanced Measurement auf Doppelzählungen prüfen.
4. Mobil und Desktop Lighthouse/Realgeräte mit Produktions-Headern prüfen.
   Core Web Vitals anhand realer Felddaten verfolgen; keine erfundenen Scores.
5. Rollback sichern; kontrolliertes Deployment erst nach PASS der kritischen Gates.
   Danach Live-Smoke-Test, GSC-Sitemap und URL-Inspektion; keine URLs unnötig ändern.
6. 30/60/90 Tage messen: organische Klicks/CTR je Suchintention, echte accepted leads,
   qualifizierte Leads im CRM, Buchungen und Abschlüsse; Trafficqualität und
   Conversion separat beurteilen, CTR-Tests anhand realer Suchanfragen priorisieren.
   Rank 1 ist kein garantierbares Lieferergebnis.

## Bewusste Grenzen
Angebot darf nicht erfunden werden: bestehende Leistungsbeschreibung "Corporate Identity"
bezieht sich auf die Umsetzung vorhandener Markenwelten; vorhandene SEO-Leistung ist keine
automatisch zugesagte dauerhafte Betreuung. Unternehmensangaben und Referenzen aus dem
vorliegenden Projekt wurden nicht extern erneut verifiziert. Bewertungen mit Datum versehen.
Die Offline-Startseitenvorschau enthält echte lokal eingebettete Assets, keine funktionierenden
Formulare, Links, Tracking oder Buchungen; sie ist keine Browser-Abnahme.
