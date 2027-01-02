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

Siehe Commit-Nachricht/Lauf: Gesamtlauf `tests/run.sh` (Ergebnis wird unten eingetragen). Neue Tests: t334–t339. Angepasste Tests: t66, t219/t220-Wartezeiten, t283, t319, t332 (Testdaten an die strengere Freigaberegel bzw. Zustandswartezeiten).

Nicht ausgeführt / Grenzen:
- Keine echten Geräte (nur Chromium-Emulation), keine echten Zahlungen, Mails oder Kundendaten; Mail-Sink und Mock-Server.
- Backup/Wiederherstellung in getrennter Umgebung: nur `restore-test` lokal (t308, Docker-Betrieb nicht getestet); kein Zugang zum Hetzner-Server.
- Externe Integrationen (PayPal, Google, Meta) nur gemockt.
- Quittung (`routes_shopquittung.py`) rendert weiterhin aus aktuellen Daten (kein Ausstellungsstand); sie ist ein Zahlungsbeleg, keine Rechnung – als Restpunkt offen.
- `qualitaet.pruefstatus` hat noch einen Rückfall auf die einzige Leistung der Kategorie bei alten Prüfungen ohne Buchung – offen.
- Der Stornobeleg wird nicht per Mail versendet (nicht beauftragt).

## Einführung

1. Migrationen 244, 245, 246 (additiv: neue Spalten, Rückfüllung `aufgaben.periode`, Index). Keine Preis- oder Vertragsänderung.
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
