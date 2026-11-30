# Search Console: Ausgangswerte und Auswertung (Export vom 30.11.2026)

Quellen: `markentrix.de-Performance-on-Search-2026-11-30.xlsx` (Suchtyp Web, letzte 3 Monate, 14.10. bis 28.11.2026) und `markentrix.de-Coverage-2026-11-30.xlsx`. Diese Werte sind der **Vergleichsstand vor dem Umbau vom 30.11.2026**. In vier Wochen denselben Export erneut ziehen und vergleichen.

## Ausgangswerte
| Kennzahl | Wert |
|---|---|
| Klicks | 52 |
| Impressionen | 6.511 |
| Klickrate | 0,8 % |
| Durchschnittliche Position | Mobil 64,2 · Computer 55,7 · Tablet 80,9 |
| Land | Deutschland 46 Klicks, 6.033 Impressionen |
| Verlauf | Impressionen wachsen von unter 10 pro Tag (Mitte Oktober) auf rund 150 bis 270 pro Tag (November); Klicks bleiben bei 0 bis 6 pro Tag |
| Indexiert | 72 Seiten, nicht indexiert 27 (Stand 27.11.) |

## Was der Export zeigt
1. **Sichtbarkeit ist da, Klicks fehlen.** Fast alle Impressionen liegen auf Position 40 bis 95 (Seite 4 bis 10). Das ist keine Seite-1-Sichtbarkeit. Die Seite wird gefunden, aber nur wenige sehen sie.
2. **Nächste Chancen (Position 11 bis 30):** webdesign celle (340 Impressionen, Position 19,4), seo agentur celle (125, Pos. 12,1), webdesigner celle (73, Pos. 12,0), website referenzen celle (45, Pos. 27,7), website redesign celle (27, Pos. 16,2), website erstellen lassen celle (23, Pos. 29,7), internetagentur celle (11, Pos. 17,6), persönlicher webdesigner celle (10, Pos. 20,5). Diese Begriffe sind in Reichweite von Seite 1 bis 2.
3. **Gute Treffer:** wordpress webdesign celle (Pos. 5,0), online marketing agentur celle (Pos. 2,9), webdesigner (Pos. 2,6, wenige Impressionen).
4. **Die wenigen Klicks kommen von drei Stellen:** `/website-check` (14 Klicks, Suchbegriffe wie „website check“, „site checker“), der Startseite (25 Klicks, davon 13 über die www-Adresse) und der GEO-Seite `/leistungen/seo-geo/geo-marketing` (5 Klicks bei „geo marketing“).
5. **Braunschweig, Hannover, Gifhorn:** zusammen rund 960 Impressionen, 0 Klicks, Positionen 55 bis 95. Diese Seiten bringen aktuell nichts. Bei „webdesign gifhorn“ (Pos. 45) und „webdesign braunschweig“ (Pos. 86) ist keine realistische Chance auf Seite 1 erkennbar.
6. **Die Marke fehlt in den Suchanfragen** (nur „christian wien“, 3 Impressionen). Eine eigene Markensuche gibt es praktisch noch nicht. Die 883 Impressionen auf `https://www.markentrix.de/` stehen bei Position 2,7 (vermutlich anonymisierte Markenanfragen).
7. **61 „Suchanfragen“ sind Zahlenfolgen** (zum Beispiel Telefonnummern) mit zusammen 137 Impressionen. Kein Bezug zu Ihrer Nummer erkennbar (in der Seite nicht enthalten). Ignorieren.

## Indexierung
| Meldung | Seiten | Einordnung |
|---|---|---|
| Durch „noindex“ ausgeschlossen | 5 | Gewollt (404, Danke, KI-Checkliste, Beispielseiten). Die Validierung „fehlgeschlagen“ ist hier kein Fehler: Die Seiten sollen noindex bleiben. |
| Seite mit Weiterleitung | 3 | Gewollt (zum Beispiel www auf die Hauptadresse, `.html` auf die Adresse ohne Endung). |
| Gefunden, zurzeit nicht indexiert | 18 | **Hier liegt der Hebel.** Google kennt die Adressen, hat sie aber noch nicht abgerufen. Meist ein Zeichen für wenig innere Verlinkung und viele ähnliche Seiten. Welche 18, zeigt Search Console unter „Seiten“ > „Gefunden – zurzeit nicht indexiert“. Bitte die Liste exportieren. |
| Gecrawlt, zurzeit nicht indexiert | 1 | Prüfen, welche Seite (Inhalt zu dünn oder zu ähnlich). |

## Was ich daraufhin geändert habe (30.11.2026)
- `/website-check`: Title wieder mit „Website-Check“ („Website-Check kostenlos: Website prüfen lassen | Markentrix“), weil diese Seite die meisten Klicks holt und der Suchbegriff im Title fehlte.
- `/ueber-uns`: Title „Christian Wien: Ihr Webdesigner in Celle | Markentrix“ und der Satz „Als Webdesigner in Celle“ im ersten Absatz (für „webdesigner celle“, „persönlicher webdesigner celle“).
- `/referenzen`: Title „Website-Referenzen aus Celle und der Region | Markentrix“ (für „website referenzen celle“).
- `/leistungen/webdesign`: „Responsive Website erstellen lassen?“ im ersten Absatz (172 Impressionen, Position 39,6).
- Suchbegriff-Prüfung um diese vier Seiten erweitert.

## Empfehlung für die nächsten vier Wochen
1. Neue Seite einspielen, danach in Search Console die Startseite, `/preise`, `/website-check`, `/ueber-uns`, `/referenzen` und `/leistungen/webdesign/webdesign-celle` zur Indexierung anfordern.
2. Die 18 nicht indexierten Seiten exportieren. Gehören sie zu den Regionen- und Branchenseiten, ist das der Hinweis, dass Google sie für nachrangig hält. Dann entscheiden: ausbauen oder per 301 auf die stärkere Seite zusammenlegen. Vorher nichts löschen.
3. Für „webdesign celle“ und „seo agentur celle“ (Position 12 bis 19) zählen jetzt Verlinkung und Bewertungen mehr als weitere Texte: Google-Profil vollständig, 11 Bewertungen auf 20 oder mehr ausbauen, Einträge mit identischen Namen, Adresse und Telefon, Verlinkung von Anadolu Market, ElbDetail und Pony Club Lila auf markentrix.de.
4. Braunschweig, Hannover, Gifhorn nur ausbauen, wenn Sie dort Kunden gewinnen wollen. Sonst später zusammenlegen.
5. In vier Wochen denselben Export noch einmal ziehen und mit dieser Tabelle vergleichen (Klicks, Impressionen, Position der acht Begriffe aus Abschnitt 2).
