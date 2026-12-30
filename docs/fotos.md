# Fotos auf der Website

Stand 23.11.2026. Quelle: Google-Drive-Ordner von ElbDetail (37 verschiedene Fotos, 34 verwendet).

## Wo welche Fotos stehen

| Ort | Fotos | Datei/Feld |
|---|---|---|
| Startbild | Audi S6 unter dem Wabenlicht (Halle) | `content/site.json → heroImage` |
| Keramik-Abschnitt Startseite | BMW Cabrio mit C²Coating-Flasche | `site.json → spotlightImage` |
| Vorher/Nachher (Regler) | Bremssattel BMW M, BMW X3, Mercedes C, VW Tiguan | `content/gallery.json` |
| „Frisch aus der Halle“ | 12 Fotos, am Desktop 8 + Knopf | `site.json → workshopPhotos` |
| Leistungsseiten | Titelbild `image`, weitere Fotos `photos` | `content/services/*.json` |
| Über uns | 3 Fotos | `site.json → about.photos` |
| Ratgeber | je ein Bild, auch auf den Karten | `content/ratgeber/*.md → image` |
| Teilen-Vorschau (WhatsApp, Facebook) | `static/og-image.jpg`, Vorlage `docs/vorlagen/og-image.html` | |

Jedes Foto lässt sich antippen und im Vollbild ansehen (Wischen, Pfeiltasten, Esc).

## Bearbeitung

- Verkleinert auf höchstens 2000 px, **ohne EXIF/GPS** (Standortdaten der iPhone-Fotos entfernt).
- Einheitliche, dezente Korrektur: Weißabgleich zur Hälfte Richtung neutral, Tonwerte leicht gespreizt, leicht geschärft. Keine Retusche am Fahrzeug.
- Zuschnitte: Tesla ohne Werkzeugwagen (Energydrink-Dose) und Fremdfahrzeug, Peugeot ohne Werbe-Kühlschrank, Audi Q3 ohne angeschnittene Person, Audi S6 Heck ohne Kühlschrank.
- Zertifikat im Mercedes: Unterschriften unkenntlich gemacht.
- Kennzeichen: bereits geschwärzt oder abgenommen.

## Ergänzt am 09.12.2026 (Lederreparatur)

- Lederseite: Vorher/Nachher einer Lederreparatur (weißer, perforierter Sitz) als Bildpaar nebeneinander. Die beiden Handy-Screenshots lassen sich wegen des gleichförmigen Rautenmusters nicht deckungsgleich für einen Regler ausrichten.
- Zertifikat als Scan (PDF vom 11.12.2026, `zertifikat-koch-chemie-lederseminar.jpg`), Unterschrift der Seminarleitung unkenntlich: auf Zertifikate, Über uns und als Hauptbild der Lederseite (ganz gezeigt, nicht zugeschnitten). Das Gruppenfoto vom Seminar wird nicht verwendet. Das Original-PDF mit lesbarer Unterschrift liegt nicht im Repository.

## Ergänzt am 22.12.2026

- Bremssattel BMW M (IMG_0607/0608): als Regler auf der Startseite (erste Kachel) und auf der Seite Felgenversiegelung. Nachher-Foto am Sattel ausgerichtet (gleicher Ausschnitt).
- Lackkratzer hintere Tür (IMG_0594/0595): als Regler auf der Startseite (zweite Kachel) und auf der Seite Lackpolitur. Das Nachher-Foto ist perspektivisch an Türkante, Radlauf und Zierleiste ausgerichtet (anderer Aufnahmewinkel).
- Entfernt: Scheinwerfer Ford Ka (Vorher/Nachher).
- Alle vier ohne EXIF/GPS (die Originale enthielten Standortdaten).

## Ergänzt am 30.12.2026 (neue Fotos vom Inhaber)

- **Altes Porträt entfernt** (René im karierten Hemd, `rene-triechelt.jpg`): nicht mehr auf der Website und nicht mehr im Projekt.
- **Neues Inhaberfoto** („Über uns Foto.HEIC“: René trägt C²Coating-Keramik auf den Applikator auf): großes Bild auf Über uns (`site.json → about.photo`, `rene-triechelt-c2coating.jpg`). Für den runden Kasten mit Zitat auf der Startseite gibt es einen Ausschnitt nur mit dem Gesicht (`about.avatar`, `rene-triechelt-portrait.jpg`).
- **Felge Mercedes** („Felgen seite.HEIC“): René reinigt eine Felge. Auf Felgenversiegelung (`photos`) und auf Über uns, dort statt der Hand mit C²-Flasche vor dem BMW (das neue Hauptfoto zeigt schon die Keramik).
- **Innenraum Mercedes** (IMG_0387): René saugt den Fußraum. Erstes Foto auf Innenaufbereitung.
- **Toyota Aygo** („Keramik auch für kleiner autos.HEIC“): auf Keramikversiegelung, Bildunterschrift „Keramik lohnt sich auch für kleine Autos“.
- Nicht verwendet: IMG_0443 (fast gleich wie das neue Hauptfoto), IMG_0609 (Motorraum BMW X3; Motorraumreinigung steht nicht mehr in der Preisliste 2027).
- Alle ohne EXIF/GPS (IMG_0609 und der Toyota enthielten Standortdaten), gleiche dezente Korrektur wie die übrigen Fotos.

## Favicon (30.12.2026)

- Das alte Favicon war ein selbst gezeichnetes Platzhalter-Auto, nicht das Logo. Neu: „ED“ und der Auto-Schwung aus dem ElbDetail-Logo, weiß auf #1e2229 (`static/favicon.svg`, `favicon.ico`, `apple-touch-icon.png`, `icon-192.png`, `icon-512.png`). Die Links tragen eine Versionsnummer (`?v=…`), damit Browser das neue Symbol laden.

## Nicht verwendet

- Mazda (Vorher/Nachher): Fußraum auf dem Nachher-Foto nicht überzeugend sauber.
- VW Tiguan Rückbank (zweites Vorher-Foto, doppelt zum Tierhaar-Foto).

## Neue Fotos aufnehmen (für noch bessere Vorher/Nachher-Regler)

1. Handy auf eine Halterung oder immer an dieselbe Stelle (z. B. Markierung am Boden).
2. Gleicher Winkel, gleiche Brennweite (1×), gleiches Licht, Tür gleich weit offen.
3. Hochformat, Fahrzeug füllt das Bild. Kennzeichen abdecken oder später unkenntlich machen.
4. Einverständnis der Kundin oder des Kunden für die Veröffentlichung einholen.
