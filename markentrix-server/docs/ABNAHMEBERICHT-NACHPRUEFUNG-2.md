# Abnahmebericht Nachprüfung 2 (02.01.2027)

Geprüft: Ausgangsstand `server-paket` @ 4561d83. Abschließender Stand: Branch `nachpruefung-2` (letzter Commit siehe unten, Endstand des Gesamtlaufs im Abschnitt „Tests“). Nicht in `server-paket` gemergt, nicht deployt.

Zustände: implementiert (I), isoliert getestet (T), Integration getestet (IT), im Browser geprüft (B, Emulation in Chromium), auf echtem Gerät geprüft (G), produktiv nachgewiesen (P), offen (O).

## Befunde

| # | Befund | Ergebnis | Korrektur (Dateien) | Zustand |
|---|---|---|---|---|
| 1 | Wiederkehrende Aufgaben suchten die älteste Vorgängeraufgabe | bestätigt | Migration 244 (`aufgaben.periode`), `abhaengigkeiten.py`, `auftragsumfang.py` | I, T, IT (t334) |
| 2 | Freigabe nicht eindeutig (Rückfall auf einzige Website-Buchung) | bestätigt | Migration 244 (`kundenfreigaben.periode`, `aufgabe_id`), `freigabestand.py`, `routes_zusammenarbeit.py` | I, T, IT (t334, t319, t332) |
| 3 | Altfreigaben ohne Stand galten als Nachweis | bestätigt | `freigabestand.gueltig()`, Blockade `freigabe_klaerung` in `auftragsakte.py`; Historie unverändert; Ausnahme nur über das bestehende Ausnahmeverfahren (Begründung, Audit) | I, T, IT (t334, t66) |
| 4 | Shop-Doppelbestellung: `vorgang` nur mit Mail-Vergleich | teilweise bereits behoben (E10); Lücke: gleicher Vorgang mit anderem Inhalt blieb still „wiederholt“ | Migration 245 (Inhalts-Fingerabdruck), `routes_shop.py`, `docs/WEBSITE-API.md` | I, T, IT (t335: 5 parallele Anfragen, Neuladen, veränderter Inhalt, Bestand/Rabatt nur einmal) |
| 5 | Shop-Rechnung ohne vollständigen Ausstellungsstand, kein Stornobeleg | bestätigt | Migration 246, `routes_shoprechnung.py`, `routes_shop.py`, `shoprechnung.js` | I, T, IT, B (t336, t339) |
| 6 | Instabile Tests t220/t283 | Ursache: feste Wartezeiten und Messung während Übergängen (Testproblem, kein Produktfehler erkannt) | Zustandswartezeiten in beiden Tests, keine Assertion abgeschwächt | 3 Läufe unter 2-Kern-Volllast grün; Gesamtlauf siehe unten |
| 7 | Abläufe A–J | siehe Tabelle unten | Warteschlange mit Web Locks (`common.js`) | siehe Tabelle |
| 8 | Mobil/Desktop | neue Shop-Belegansichten in 7 Ansichten geprüft | – | B (t339) |
| 9 | Konfiguration/Migrationen | Migration 240 war nicht erneut lauffähig → behoben; 240–246 erneut ohne Fehler, ändern keine Preise/Buchungen | `db/240_…`, t337 | T, IT |

## Abläufe A–J

| Ablauf | Abdeckung (Tests) | Lücke |
|---|---|---|
| A Setter→Closer→Angebot→Buchung→Übergabe | t294, t295, t298, t299, t304, t314 und ältere Vertriebstests | keine neue Lücke gefunden |
| B Erstlogin→Onboarding→Zugänge→Auftrag | t300, t312, t322 | – |
| C Aufgaben→Freigabe→Prüfung→Auslieferung | t319, t327, t332, t334 | behoben: Perioden, Zuordnung |
| D Website „Live“ erst nach Rückmeldung | t330, t66 | – |
| E Monatsleistung über ≥2 Perioden | t334 (Social Start, zwei Perioden) | – |
| F Preisänderung Rabatt/Wartungsplan | t331 | – |
| G Bestellung→Zahlung→Quittung/Rechnung→Storno | t329, t335, t336 | behoben: Doppelbestellung, Rechnungsstand, Stornobeleg |
| H Kündigung/Offboarding | t296, t316, t323, t325 | – |
| I Offline-Notiz→Fehler→Wiederholung | t328 | – |
| J Kontowechsel/mehrere Tabs | t328, neu t338 | behoben: zwei Tabs sendeten dieselben Einträge parallel (Server-Schutz fing es ab, jetzt zusätzlich Tab-Sperre) |

## Tests

Siehe Commit-Nachricht/Lauf: Gesamtlauf `tests/run.sh` (Ergebnis wird unten eingetragen). Neue Tests: t334–t344. Angepasste Tests: t66, t219/t220-Wartezeiten, t283, t319, t332 (Testdaten an die strengere Freigaberegel bzw. Zustandswartezeiten).

Nicht ausgeführt / Grenzen:
- Keine echten Geräte (nur Chromium-Emulation), keine echten Zahlungen, Mails oder Kundendaten; Mail-Sink und Mock-Server.
- Backup/Wiederherstellung in getrennter Umgebung: nur `restore-test` lokal (t308, Docker-Betrieb nicht getestet); kein Zugang zum Hetzner-Server.
- Externe Integrationen (PayPal, Google, Meta) nur gemockt.
- Quittung (`routes_shopquittung.py`) rendert weiterhin aus aktuellen Daten (kein Ausstellungsstand); sie ist ein Zahlungsbeleg, keine Rechnung – als Restpunkt offen.
- `qualitaet.pruefstatus` hat noch einen Rückfall auf die einzige Leistung der Kategorie bei alten Prüfungen ohne Buchung – offen.
- Der Stornobeleg wird nicht per Mail versendet (nicht beauftragt).

## Ergänzung Q1–Q9 (02.01.2027, Abrechnung, Leistungsende, Offboarding)

Zustände: **I** implementiert · **T** isoliert getestet · **G** Integration getestet (echtes PostgreSQL, Aufruf der Fachlogik/Routen-Funktionen) · **O** Oberfläche geprüft · **P** produktiv nachgewiesen · **off** offen. „P“ gilt für keinen Punkt (kein Zugang zum Produktivsystem, kein Deploy).

| Punkt | Befund am aktuellen Stand | Änderung | Dateien / Migrationen | ausgeführte Tests | Zustand | verbleibende Entscheidung / Blockade |
|---|---|---|---|---|---|---|
| Q1 Offboarding vs. Shop-Belege | `shop_bestellungen`/`shop_positionen` standen in LOESCH_TABELLEN: Rechnung, Stornobeleg und Ausstellungsstand wären bei der Kundenlöschung verloren gegangen | Bestellungen mit Rechnung, Stornobeleg oder Zahlungsnachweis bleiben (AUFBEWAHREN); übrige Bestellungen samt Positionen werden gelöscht; bei behaltenen entfallen Telefon, Anmerkung, interne Notiz, Sendungsnummer, Abholtermin. Zugriff nur mit Bereich „finanzen“ (Liste, Export). Spätere Löschung nur nach eingetragener Aufbewahrungsfrist (Volladmin, Begründung, Kundennummer-Bestätigung, Audit); ohne Frist nie | `offboarding.py`, `routes_offboarding.py`, `db/247_…sql` | t340 (19), t105, t296, t323, t305, t325 | I T G | **Aufbewahrungsfrist nicht festgelegt** (Steuerberatung/Anwalt); bis dahin bleiben Belege unbegrenzt. Keine Oberfläche für die neuen Endpunkte (nur API) |
| Q2 Abrechnung und Leistungszeitraum | `_positionen()` nahm alle aktiven Buchungen voll mit, unabhängig von Beginn/Ende; beendete Leistungen fielen ganz heraus | Je Abrechnungsmonat des Zeitraums zählt eine Leistung nur, wenn sie in diesem Monat läuft (Beginn, Ende, geplantes Ende); Teilzeiträume stehen im Positionstext; liegt der Leistungsbeginn nach dem Zeitraum, rückt der Plan ohne Rechnung weiter. Bestehende Regel beibehalten: voller Monatspreis je angefangenem Leistungsmonat | `abo.py` | t341 (28), t57, t146, t218, t219, t222, t223, t303, t316, t321, t325, t331, t61 | I T G | **Tagesgenaue anteilige Berechnung ist nicht festgelegt** (es gibt keine bestehende Regel) – Inhaber entscheidet |
| Q3 Nachberechnung braucht historischen Stand | Rückstände wurden bis zu 3 Zeiträume automatisch mit dem heutigen Vertragsstand nachgeholt; Preis-/Rabatt-/Staffelhistorie je Buchung existiert nicht | Zeiträume, die schon vorbei sind, werden nie automatisch abgerechnet: Klärung mit Grund, Zuständigem; Entscheidung „nachberechnet“ (Person bestätigt den damaligen Stand) oder „übersprungen“ (begründet); wiederholt/parallel doppelt-sicher (Unique, Zeitraumprüfung); ausgestellte Rechnungen bleiben unberührt | `abrechnungsklaerung.py`, `routes_abrechnungsklaerung.py`, `abo.py`, `db/248_…sql` | t341, t57 (angepasst) | I T G | Historie nicht rekonstruierbar: **die Person muss den damaligen Stand selbst prüfen**; keine Oberfläche (API `/api/admin/abrechnung-klaerungen`) |
| Q4 Feste Rechnungspläne bei Leistungsende | Nur allgemeine Aufgabe „Rechnungsplan prüfen“; Abhaken gab nichts frei, der Plan lief weiter | Je Festplan eine Klärung (Verantwortlicher, Frist = Leistungsende). Ab dem Leistungsende wird dieser Plan nicht automatisch/manuell ausgestellt, bis „angepasst“ (Plan nachweislich verändert), „beendet“ (Plan beendet/Enddatum) oder „unverändert“ (Begründung) entschieden ist; andere Pläne laufen weiter; `abrechnung_status` zählt die Klärung, nicht die Aufgabe | `abrechnungsklaerung.py`, `auftragsumfang.py`, `abo.py` | t341, t316, t344 | I T G | Altfälle ohne Klärung (vor diesem Stand gemeldet) bleiben bei der Aufgabe; keine Oberfläche |
| Q5 Zusatzangebote Bestandskunden | Annahme per Kundenportal und Team setzte nur den Belegstatus; kein Schritt in die Umsetzung | Gemeinsame Logik für Kundenportal, Angebotslink, Teamerfassung: ein Übernahmeschritt je Angebot (idempotent) mit Zuständigem, Frist (3 Tage, intern), Kanal, Zeitpunkt, Angebotsstand; Abschluss: bestehender/neuer Auftrag mit ausdrücklich gewählten Leistungen oder „keine Umsetzung“ mit Begründung; Blockade sichtbar | `angebotsuebernahme.py`, `routes_angebotsuebernahme.py`, `angebotsfluss.py`, `routes_belege.py`, `db/250_…sql` | t343 (20) | I T G | Aus Angebotspositionen lassen sich keine Leistungen ableiten (kein Produktcode): **Auswahl der Leistungen bleibt Handarbeit**; der Online-Annahme-Endpunkt wurde über die gemeinsame Funktion getestet, nicht per HTTP |
| Q6 Keine Ersatzzuordnung zum Auftrag | `fuer_buchung()` fiel auf den „aktuellen“ (jüngsten offenen) Auftrag zurück | Nur ausdrückliche Zuordnung (im Kundenbereich) oder eindeutiger Bestand (genau ein Auftrag); sonst `None` + Blockade „Leistung ohne Auftrag“; Datenbank-Trigger gegen fremde Aufträge | `umsetzung.py`, `auftragsakte.py`, `db/250_…sql` | t343 | I T G | Bestandsfälle mit mehreren Aufträgen müssen manuell zugeordnet werden (Umsetzung → Leistung zuordnen) |
| Q7 Zugänge vor Löschung | Nur offene Übergabe/Entzug sperrte; „unklar“ oder Eigentümer unbekannt nicht | Sperre auch bei ungeklärtem Vorgehen/Eigentum; Erledigung mit Nachweis (bestehender Ablauf); begründete Ausnahme nur Volladmin, Audit, ohne Zugangsdaten im Freitext; keine automatische Sperre externer Konten | `offboarding.py`, `routes_offboarding.py`, `zugaenge.py`, `db/247_…sql` | t340, t344 | I T G | Keine Oberfläche für die Ausnahme (API) |
| Q8 Abgebrochene Arbeit | Leistungsende setzte offene Aufgaben auf „erledigt“ (erledigt_von „System“) | Neuer Status „abgebrochen“ mit Grund, Zeitpunkt, Auslöser; erledigte unverändert; abgebrochene zählen nicht als erbracht (Fortschritt, Vorgänger), sind nicht nachträglich „erledigbar“; Aufgabenliste mit Reiter „Abgebrochen“; Altbestand nur anhand des Merkmals „System (Leistung beendet)“ berichtigt | `auftragsumfang.py`, `routes_aufgaben.py`, `start.js`, `db/249_…sql` | t342 (22), t316, t312, t313, t325 | I T G | Der neue Reiter „Abgebrochen“ in der Aufgabenliste ist nicht gezielt sichtgeprüft (nur die Admin-Browsertests laufen mit der geänderten Seite); Benachrichtigungen unverändert (keine gefunden, die „erledigt“ melden) |
| Q9 Fehlende Leistungsperioden | Ausgefallener Lauf erzeugte verpasste Monatsaufgaben nie | Lücken je Leistung/Vorlage/Periode werden erkannt (Untergrenze: erste Aufgabe/Beginn, Obergrenze: Vormonat/Ende) und zur Klärung gestellt; „nachholen“ (Aufgabe mit Hinweis auf heutigen Vorlagenstand), „pause“ oder „ausgefallen“ nur mit Begründung; Blockade sichtbar | `auftragsumfang.py`, `auftragsakte.py`, `db/249_…sql` | t342, t344 | I T G | Ob Ausfall oder Pause vorlag, ist nicht ableitbar (entscheidet die Person); historischer Vorlagenstand ist nicht gespeichert; keine Oberfläche |

Abnahme-Szenarien A–E: A t343, B t341/t344, C t344/t342, D t344/t342, E t340/t344 – alle als Ablauf gegen PostgreSQL, ohne echte Mails/Zahlungen.

**Zusätzlich geschlossene Lücken:** Belegverlust beim Offboarding; Abrechnung vor Leistungsbeginn/nach Ende; automatische Nachberechnung mit heutigem Stand; Festpläne nach Leistungsende; Zusatzangebote ohne Übergabe; Fehlzuordnung zum neuesten Auftrag (auch per Datenbank-Trigger); „erledigt“ für abgebrochene Arbeit; unbemerkte Periodenlücken; ungeklärte Zugänge.
**Weiterhin bestehend:** keine Bedienoberfläche für die neuen Klärungs-/Übernahme-/Lücken-Endpunkte (nur API und Blockadenliste); Aufbewahrungsfristen und Anteilsberechnung offen (s. o.); Altfälle ohne Klärung; kein Produktivnachweis, kein Deploy; Migrationen 247–250 nicht auf Produktivdaten geprobt.

## Einführung

1. Migrationen 244–250 (additiv: neue Spalten, Rückfüllung `aufgaben.periode`, Index). Keine Preis- oder Vertragsänderung.
2. Nach dem Deploy erscheinen Altfreigaben ohne Stand unter „Blockaden“ (`freigabe_klaerung`); betroffene offene Vorgänge brauchen neue Freigabe oder begründete Einzelausnahme. Abgeschlossene Vorgänge bleiben unverändert.
3. Bestehende Shop-Rechnungen ohne Version-2-Stand sind als „Altbestand, Stand nicht nachweisbar“ gekennzeichnet.
4. **Externe Abhängigkeit (Rollout offen):** Kundenwebsites mit Shop (eigene Repositories/Uploads) müssen `vorgang` senden. Im Portal-Repository gibt es keinen Bestell-Client; ohne Anpassung bleibt der Schutz für diese Websites aus. Je Kundenwebsite prüfen und mit Testbestellung abnehmen.

## Offene fachliche Entscheidungen

- Steuerliche Behandlung des Stornobelegs (Umsatzsteuerberichtigung, Gutschrift statt Stornobeleg) – Steuerberatung.
- Aufbewahrung von Rechnungsdaten vs. Löschwünsche (Betroffenenrechte) – Anwalt.
- Meta-Anzeigen: Website markentrix.de schließt sie aus, Katalog führt sie auf Anfrage – Inhaber entscheidet Preise/Umfang.
- Ob `SOCIAL_MEDIA` (749 €) für Neukunden ausgeblendet werden soll.

## Aussage

Die Korrekturen zu Befund 1–9 sind im Code umgesetzt und per Tests belegt (Emulation, keine echten Geräte). **Einsatzbereit für einen Pilotbetrieb nach Deploy und Klärung der Altfreigaben; nicht als produktiv nachgewiesen.** Freigabeblocker: Rollout von `vorgang` auf den Kundenwebsites mit Shop, Klärung der Altfreigaben, Anwalts-/Steuerberaterfragen oben. Keine Aussage vollständiger Fehlerfreiheit.
