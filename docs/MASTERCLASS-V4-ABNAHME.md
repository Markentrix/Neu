# Markentrix · Masterclass V4 — Abschlussprüfung und Übergabe
**26.12.2026 · Vorläufige lokale Release-Abnahme · Produktion weiterhin BLOCKED.**

Grundlage: Repository Markentrix/Neu, Branch claude/hopeful-bell-fov3tm, Basiscommit 1117f4acb9b6943205e13863bede77e882931f72. Diese Ergänzung aktualisiert die vorherigen V3-Freigabegates; der vollständige V3-Seitenbericht bleibt als Nachweis Bestandteil des Pakets. Keine Änderung wurde veröffentlicht. Zweiter Versuch, einen unabhängigen GitHub-Branch anzulegen: HTTP 403 „Resource not accessible by integration“. Kein Hetzner-Deployment. Keine echte Kundenanfrage, Mail oder Buchung ausgelöst.

## 1. Was in V4 nochmals umgesetzt wurde
- Startseite: Einstieg und Nutzentext geschärft, Desktop-Hero von ca. 924 auf 647 CSS-Pixel reduziert (Browserfenster 1363 × 936). Die Vertrauensleiste beginnt nun bei ca. y=720 statt außerhalb des ersten Viewports. Echte Projekt-Screens und direkte Handlungsaufforderung bleiben sichtbar. Name des Inhabers und hervorgehobene Namen auf dunklem Hintergrund korrigiert (Kontrast vorher 1:1, jetzt weiß auf #0C2128).
- Kontakt: kürzere H1, zwei direkt sichtbare Wege (Termin und Nachricht), kleinere, klar unterscheidbare Abschnittsüberschriften, präzise Rückmeldefrist. Formular mit optionalen Angaben und bestehender B2B-/Datenschutz-Bestätigung bleibt erhalten.
- Preisübersicht: auf schmalen Viewports sechs sichtbare Sprungmarken in zwei Spalten, Mindesthöhe 44 CSS-Pixel statt versteckter horizontaler Navigation.
- Website-Check: präziser Suchintention-Einstieg ohne Behauptung, automatisch Anfrageverluste oder Umsatz zu messen. Im kontaktfreien Ergebnis direkter Beratungsweg zusätzlich zum ausführlichen Bericht. Anliegen „Website-Check besprechen“ wird sicher aus einer festen URL-Kennung übernommen. Keine zusätzliche Pflichtangabe.
- Statistik: neue consentgebundene Diagnose-Ereignisse mx_cta_click (feste Zielklasse, Platzierung, Seitenpfad), mx_check_entry und mx_form_start (eindeutig von nativen GA4-Events unterscheidbar). Kein übermittelter Linktext, keine Kontaktdaten oder geprüfte URL in diesen Ereignissen. Website-Check-Bericht, PDF, Bewerbung, Kontakt/Rückruf und bestätigte Buchung bleiben getrennt. Erfolg verhindert erneutes Absenden desselben Formulars vor Weiterleitung bzw. Erfolgsanzeige.
- Datenschutz: Startseiten-Check übergibt die Website-Adresse im Fragment an die Prüfübersicht. Consent-Skript entfernt es vor Initialisierung der Statistik aus der URL und füllt das Eingabefeld aus. Auch ältere ?url=-Links bleiben nutzbar; UTM-Parameter bleiben erhalten. Die geprüfte Adresse geht weiterhin bestimmungsgemäß an den eigenen Check-Endpunkt, nicht als URL-Parameter der anschließenden Seite an Analytics. Bei deaktiviertem JS bleibt der bestehende HTML-Fallback erhalten.
- Kartenalternative: H1 wird für assistive Technik bereitgestellt, obwohl der alte Karten-Header absichtlich verborgen ist. Die Liste der vorhandenen Betriebe funktioniert in isolierter Vorschau auch ohne externe Anbindung; vorhandene Freigaben zur Darstellung der Betriebe vor Produktion bestätigen.

## 2. Ergebnis der Abnahmerunden
| Umfang | Ergebnis |
|---|---|
| Build | 93 Quellen + Kundenkarte = 94 HTML-Seiten, 88 Sitemap-URLs, 17 Blogartikel |
| Vollständige statische QA nach V4 | 94 Seiten, 0 Fehler, 3 Hinweise zu beabsichtigten dekorativen Alt-Texten |
| Struktur-/Release-Tests | 94 HTML-Seiten, 72 FAQPage-Objekte, 352 FAQ-Fragen, 17 Artikel, 40 optionale Rückrufstrecken, 0 Fehler |
| Browser Desktop | In isolierter tatsächlicher Chromium-Vorschau alle 88 in der Seitenübersicht verlinkten Seiten auf H1, horizontale Ausdehnung und sichtbare fertig geladene Bilder geprüft: keine Fehler. Zusätzlich alle 94 Seiten in der Kontrast-Stichprobe besucht. |
| Browser Mobil/Tablet | 94 Seiten bei 390 und 768 CSS-Pixeln (188 Kombinationen); 93 Seiten pro Breite ohne festgestellten horizontalen Dokumentüberlauf oder defekte fertig geladene sichtbare Bilder. Sonderseite Kundenkarte separat nachgeprüft: richtige Überschrift, 768/768 Breite, Liste bedienbar; Kartenrendering mit live externem Dienst nicht verifiziert. |
| Browser Kontrast | Heuristische Prüfung sichtbarer Textknoten mit eindeutigem solidem Hintergrund auf allen 94 Seiten. Zwei Fehler in der Startseite identifiziert und korrigiert; gezielter Wiederholungstest 0 Kandidaten. Verläufe, Transparenz, Fokus, Bilder und sämtliche Zustände nicht vollständig erfasst. Kein WCAG-Zertifikat. |
| Browser Interaktion | Mobile Navigation geöffnet/mit Escape geschlossen, Terminmodal geöffnet/Fallback sichtbar/mit Escape geschlossen, Preis-Sprungmarken 44 px hoch und sichtbar, Kundenkarte Liste sichtbar. |
| Browser Check → Kontakt | Isolierter Test mit example.org und simuliertem Check-JSON: Vorbefüllung korrekt, URL bereinigt, Ergebnis/Kurzfassung sichtbar, Beratungslink übernimmt „Website-Check besprechen“. |
| Browser Kontakt | B2B-Pflichtbestätigung bei Fehlversuch markiert; simulierter HTTP-500 zeigt Fehler, keine Bestätigung. Simulierter HTTP-200 + ok:true zeigt Erfolg; Formular ausgeblendet. Stufen 2 und 3 korrekt übernommen. |
| Isolierte JS-Regressionsprüfungen | Consent, Kampagnenübergabe, 5 HTTP-/JSON-Szenarien, Timeout, Widget-Retry, spätere Widget-Bereitschaft, CTA-Klassifizierung, Check-URL-Redaktion: PASS. |
| Produktion | BLOCKED: GitHub 403. Reale PHP-, Mail-, CRM-, Termin- und GA4-Integration nicht getestet; kein Deployment. |

Die Browser-Vorschau war ausschließlich eine separate statische Kopie. PHP-Dateien wurden ausgeschlossen, robots/noindex gesetzt, externe Verbindungen per CSP unterbunden. Die Test-API lieferte kontrollierte fiktive Rückgaben ausschließlich in dieser Kopie; der Mock und die restriktive Vorschau-CSP sind **nicht** Bestandteil der Produktionsdateien. Browserprüfung ist keine Messung realer Mobilgeräte, Screenreader, Performance oder Backend-Sicherheit. Geprüfte Breiten sind CSS-Viewports im Browser, nicht echte Geräte. Sichtbare Bilder wurden beim Seitenaufruf geprüft, die strukturelle QA erfasst alle lokalen Direkt-Assets. Keine quantifizierte Steigerung des Umsatzes, der Leads oder Rankings behauptet.

## 3. SEO- und GEO-Prioritäten (echte Exportdaten vom 25.12.)
Zeitraum: Export „Letzte 6 Monate“, vorliegende Tageswerte ab 14.10.2026. **65 Klicks, 12.816 Impressionen, 0,51 % CTR**. Geräte: Mobil 45 Klicks / 3.155 Impressionen (1,43 % CTR), Computer 20 / 9.232 (0,22 %), Tablet 0 / 429. Mobil erbringt rund 69 % der organischen Klicks. Die getrennten Query- und URL-Tabellen erlauben keine direkte Zuordnung einzelner Suchanfragen zu konkreten Seiten.

| Suchintention (Query-Export) | Impressionen | Klicks | Ø Position | Maßnahme/Ziel |
|---|---:|---:|---:|---|
| webdesign celle | 656 | 1 | 30,90 | Kaufnahe Nachfrage: Webdesign-Celle-Seite, regionale Referenz, Preise und Kontakt; Hauptseite klar abgrenzen. |
| webagentur celle | 182 | 0 | 32,16 | Bestehende regionale Webagentur-Zielseite ausbauen, keine zusätzliche fast identische URL. |
| webdesign agentur celle | 183 | 0 | 44,35 | Bestehende Leistung und echte Fälle, Angebots-/Prozessverlinkung, passende regionale Belege. |
| seo agentur celle | 220 | 0 | 29,15 | Ehrlich abgrenzen: technische SEO-/GEO-Grundlagen, keine laufende SEO-Agentur-Betreuung. |
| seo braunschweig | 484 | 0 | 58,27 | Lokaler Leistungsumfang und echter Sitz; keine künstliche Ortsvervielfachung. |
| website check | 235 | 0 | 76,95 | Kostenlose Check-Übersicht als klare Suchantwort; Ergebnis zur persönlichen Beratung überführen, ohne Zwang. |
| webseite testen | 295 | 0 | 93,85 | Informativ: Testumfang, Grenzen, Ratgeber und Check. |
| geo marketing | 478 | 4 | 55,02 | GEO/KI-Suchoptimierung konkret definieren und vom geografischen Marketing abgrenzen. |

Priorität nach Seitentabelle: /website-check (3.313 Impressionen, 14 Klicks), /seo-braunschweig (1.333, 0), /ki-marketing-braunschweig (1.042, 0), Webdesign Celle (582, 0), GEO Marketing (564, 6). Diese URLs erhalten zunächst den Nutzen der überarbeiteten Einstiege und CTA-Diagnose. Gezielte Rank-/CTR-Experimente erst nach erneuten Suchdaten; kein massenhaftes Umbenennen. Organische Nachfrage und Kaufabsicht getrennt beurteilen.

**Live-Daten:** Windsor listet die drei verbundenen Markentrix-Konten für Search Console, GA4 und Google-Unternehmensprofil. Datenzugriff ist wegen Überschreitung des Free-Plan-Limits (1 statt 3 Konten) gesperrt; keine Zahlen aus der Quotenfehlermeldung übernommen. Eine Query-URL-Matrix, aktuelle Indexierungsdaten und aktuelle GA4-Zahlen fehlen deshalb. Weiterhin GSC-Export und bisheriges Nutzerfeedback („ein paar Website-Checks, keine echten Anfragen“) als Grundlage, ohne neue Livezahlen zu erfinden.

**URL-Schutz:** /website-arztpraxis (264 Impressionen, Ø Pos. 13,83) und /website-gastronomie (191 Impressionen) fehlen im aktuellen Quellstand. Öffentliche Recherche konnte Produktionsantworten nicht verifizieren. Vor Release den Status und Google-selected Canonical prüfen. Nur wenn Angebote weiterhin passen: ursprüngliche Seite mit tatsächlich geeigneten Inhalten wiederherstellen oder echte 301/308 auf inhaltlich gleichwertige Seiten setzen, nicht pauschal auf die Startseite. www/http-Varianten auf kanonische https://markentrix.de/ prüfen. Grundlage Google Search Central: https://developers.google.com/search/docs/crawling-indexing/301-redirects.

## 4. Geschäftlicher Engpass, der nicht mit mehr Design verschwindet
Markentrix verbindet Website, Sichtbarkeit und Anfrageweiterleitung ins Kundenportal mit optionalen KI-Agenten. Das ist eine klare Differenzierung, keine nachgewiesene exklusive Marktstellung. Echte B2B-Fallstudien (Ausgangslage, belegte Ergebnisse, freigegebene Fotos/Feedback, konkrete Aufgabenverteilung) sind die nächste redaktionelle Priorität. Keine erfundenen Referenzen, Prüfzeichen oder Leistungsversprechen. Der aktuelle Search-Console-Export zeigt zu wenig organische Klicks, um aus null echten Anfragen eine belastbare Conversionrate abzuleiten.

## 5. Freigabespielplan (P0 – nicht überspringen)
1. Patch gegen den angegebenen Originalcommit auf einem neuen Branch prüfen; weder Produktionskonfiguration noch Kundendaten überschreiben. Nach erfolgreicher Abnahme Pull Request und anschließend kontrollierter Livegang mit Rollback.
2. **Live Gate Backend:** PHP-Lint aller API-Skripte, Konfiguration & Statuscodes prüfen, nur auf Staging mit gekennzeichneten Testdaten. Kontakt, Rückruf, Bericht, Termin: jeweils API-Antwort, interne E-Mail, Bestätigung, ggf. Anhang, CRM-Datensatz und Mitarbeiterzuständigkeit verifizieren. Keine realen Kundentermine blockieren. Bestehende Backend-Schnittstelle schreibt nach aktuellem Code nur Website-Check-Berichtsanfragen direkt ins Portal-CRM (bei Ads-Kampagne ggf. andere Funnel-Kennung); allgemeine Formulare werden per Mail und optionalem Webhook versendet. **Vor Umstellung allgemeiner Anfragen auf CRM müssen Portal-Kampagne, Datenvertrag, Zuständigkeit und deduplizierter Test bestätigt werden.** V4 erfindet keine neue Portal-Route.
3. **Live Gate Datenschutz/Tracking:** GA4 DebugView bei Ablehnung und Zustimmung, Netzwerkanfragen, Query-Redaktion, Enhanced Measurement und bestehende Tags prüfen. Statistikereignisse wie mx_cta_click, mx_form_start, website_check_start, website_check, mx_form_accepted, mx_form_error segmentieren; generate_lead nur bei bestätigter vertrieblicher Annahme/Buchung als Schlüsselereignis, Report/PDF/Bewerbung nicht. Akzeptiertes Formular ist noch kein qualifizierter Lead. Prüfen, ob die Analytics-/Portal-/Mail-Verarbeitung und bestehende Rechtstexte aktuell und konsistent sind; keine Rechtszertifizierung.
4. **Live Gate UX/Technik:** echte Geräte inkl. 320/360/390/768/1440/1920, Tastatur, 200 % Zoom, Screenreader, axe, Lighthouse/PageSpeed und Core Web Vitals (Feld-/Labordaten getrennt); reale 301/404, CSP, HSTS, Security-Header, PHP/SMTP, Rate-Limits, Caddy-Routing, Backup und Rollback prüfen. Vor Go-live keine Produktivberechtigung vortäuschen.
5. Beim ersten Go-live: alle bestehenden 88 Canonical-/Sitemap-Pfade erhalten, GSC-Sitemap und URL-Inspektion stichprobenartig, Tracking-/CRM-Smoke-Test. Nach 7/30/60/90 Tagen datenbasiert auswerten. Funnel: Impressionen -> Klicks -> Sitzungen mit Einwilligung -> CTA-Klicks -> Formularstart -> angenommene Anfragen/Termine -> im CRM qualifizierte Leads -> Angebot -> Abschluss. No-Consent-Besuche und Offline-Leads nicht mit GA4-Werten gleichsetzen. Qualifizierter Lead: echtes Unternehmen, reales Vorhaben, Zuständigkeit/zu erwartender Umfang, gültiger Kontakt, kein Spam. Frühestens bei ausreichender Fallzahl Varianten vergleichen.
6. Für starke Erfolgsbelege mindestens eine freigegebene Mittelstand-Fallstudie mit echten Vorher-/Nachher-Messwerten sammeln. Keine Google-Rank-1-Garantie; Ergebnis hängt von Nachfrage, Wettbewerb, Autorität, Suchintention und tatsächlicher Nutzbarkeit ab.

## 6. Übergabe an Claude Code
Im vollständigen bestehenden Repository anwenden (ZIP ist ein Quell- und dist-Snapshot, nicht vollständige Server-/Githistorie):
```bash
git status --short
git switch -c masterclass/v4-20261226 1117f4acb9b6943205e13863bede77e882931f72
git apply --check /pfad/Markentrix_Masterclass_V4.patch
git apply /pfad/Markentrix_Masterclass_V4.patch
python3 tools/build.py
python3 tools/qa.py
python3 tools/tests/masterclass-static.py
python3 tools/tests/masterclass-release.py
node tools/tests/masterclass-logic.mjs
git diff --check
```
Bei abweichender Basis den Patch nicht erzwingen. Deployment-Freigabe erst nach vollständiger Staging-/Live-Abnahme. Kein Test-Mock, keine lokalen QA-Harnesses in Produktionsquellen enthalten.
