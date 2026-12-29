# Gestaltungsschicht „Editorial“ (Masterclass V5) im Quellcode · 29.12.2026

Ausgangspunkt war das hochgeladene Paket `Markentrix-Masterclass-V5-2026-12-29.zip`. Es enthielt nur das fertige `dist/` (kein `src`). Die Gestaltung wurde in den Quellcode übernommen, damit `python3 tools/build.py` sie erzeugt und nicht überschreibt.

## Wo was liegt
| Teil | Ort |
|---|---|
| Gestaltungs-CSS (heller Kopf, Raster, Startseite, Preise, Kontakt, Footer, Druck, hoher Kontrast) | `static/assets/mx-premium.css` (lädt nach `mx.css`; enthält am Anfang den Block „editorial conversion design“, der im ZIP an `mx.css` angehängt war; `mx.css` selbst ist unverändert) |
| Einbindung und Cache-Kennung | `src/layout.html`, `src/layout-lp.html` (`?v={{build}}`, dieselbe Kennung wie `mx.css`) |
| Gestaltungsgruppe je Seite (`body[data-mx-design]`) | `tools/build.py`: `DESIGN_SEITEN`, `design_for()`; Überschreiben je Seite mit Front-Matter `design: <Gruppe>` |
| Footer in sechs Spalten | `src/layout.html` (Ratgeber und Branchen jetzt eigene Spalten) |
| Startseite, Preise, Kontakt | `src/pages/index.html`, `preise.html`, `kontakt.html` |

Gruppen: home, contact, legal, pricing, portfolio, people, industry, tool, hub, detail, resource, article, landing. Eine neue Seite bekommt ihre Gruppe automatisch aus dem Pfad (`/leistungen/x` = hub, `/leistungen/x/y` = detail, `/blog/…` = article, `/lp/…` = landing, sonst resource).

## Abweichungen vom ZIP (bewusst)
1. **Startseiten-H1:** `Webdesign in Celle für inhabergeführte Unternehmen` (50 Zeichen, Suchbegriff zuerst, Regel in `QUALITAETSREGELN.md`). Sie ist optisch die kleine Zeile über der großen Aussage; „Mehr Anfragen. Weniger Aufwand.“ steht als eigener Absatz (`.mx-home-claim`) in der bisherigen Größe. Im ZIP war es umgekehrt.
2. **Einleitungstext:** nennt Celle und „inhabergeführte Unternehmen“ (verlangt `tools/keyword_check.py`); „KI“ durch „Agent“ ersetzt (Wortwahl der übrigen Seiten).
3. **Referenzkarten:** nur die Überschrift ist ein Link (Regel „Karten verlinken nur die Überschrift“).
4. **Kopfzeile bei 320 px:** Logo und Abstand etwas kleiner, weil das Menü-Symbol sonst 3 px über den Rand ragte (bestand schon vor der Übernahme).
5. **Neue Gate-Prüfung 4g** in `tools/qa.py`: Kennung von `mx-premium.css` gleich `mx.css`, gültige Gestaltungsgruppe, ausgewogene Blockelemente (div, section, ul, details …) auf jeder Seite.

## Inhaltlich unverändert gegenüber dem ZIP, aber zur Kenntnis
- Die drei Stichpunkte im Hero („Festpreis und ein Ansprechpartner“ usw.) sind entfallen; die Aussagen stehen weiter in der Vertrauensleiste und im Preisblock. Mikrotext: „30 Minuten · kostenlos und unverbindlich“ (vorher „persönlich und unverbindlich“); „kostenlos“ entspricht der Kontaktseite.
- Referenzkarten der Startseite: im ZIP war zusätzlich das Bild ein Link. Jetzt verlinkt nur die Überschrift (Klasse `card-link`, ganze Karte klickbar wie auf den übrigen Seiten); Aussehen und Maße gleich.

## Geprüft
Gate `tools/qa.py` 0 Fehler (94 Seiten), `keyword_check`, axe auf 91 Seiten bei 390 und 1440 px (0 auffällig), axe mit aktivem Hochkontrast und zweimal „A+“ auf sechs Seiten (0), Überlauf auf allen Seiten bei 320, 360 und 414 px (0), Formular-, Einwilligungs-, Tracking-, Website-Check-Tests, Masterclass-Tests, PHP-Backend-Test. Seitenvergleich Pixel für Pixel mit dem ZIP auf Preise, Kontakt, AGB, Leistungsseite, Blogbeitrag und Landingpage bei 1440 und 390 px: identisch (Referenzen nur wegen der laufenden Kartenanimation).

## NICHT geprüft
Safari, Firefox, echte Geräte, der vom Portal geladene Terminkalender im Live-Betrieb, Core Web Vitals (zusätzliche CSS-Datei: 33 KB, rund 7 KB komprimiert, blockierend), Wirkung der neuen H1 auf das Ranking.
