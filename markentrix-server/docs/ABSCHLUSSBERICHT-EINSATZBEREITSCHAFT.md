# Abschlussbericht Korrektur Agentursystem und Einsatzbereitschaft

Stand 2027-01-01, Branch `korrektur-agentursystem` (Ausgang `agentursystem` 0bb8fee, 24 Commits). Nicht deployt, nicht gemergt.

## Zustände
V = implementiert und im Test verifiziert (Testumgebung) · O = implementiert, Prüfung offen · F = fachliche Entscheidung erforderlich

## Korrektur B01–B17
Umsetzung in Migration 239, Nutzerentscheidungen: B07 blockieren, Ausnahme mit Begründung; B09 eine Umsetzung je Auftrag; B10 nur Volladmins Projektverantwortliche; B11 alles sichtbar; B13/B14 alte Freigabe/Prüfung ungültig; B15 Vereinbartes an Kunden, Internes intern. Entscheidungen, Bestandsaufnahme der acht Bereiche und Tests (t314–t326): `docs/AGENTURSYSTEM.md`, Abschnitt „Korrekturen B01–B17“. Zustand: V. B11 entschieden: Der Admin-Export enthält Belege/Angebote/Shop-Bestellungen nur mit Bereich „finanzen“ (t325).

## Einsatzbereitschaft E01–E13 (Migration 240)
Tabelle mit Umsetzung, Test und Zustand je Befund: `docs/AGENTURSYSTEM.md`, Abschnitt „Einsatzbereitschaft E01–E13“. Neue Tests: t327–t332.
Verifiziert: E01–E04, E05 (Buchungen), E06–E11, E13 und die Ablaufketten Google Ads/Social Media.

## Tests
Volllauf: alles grün außer t220 und t283 (Browser, unter Last); beide einzeln grün. pyflakes, ESLint, Typprüfung, Strukturtest ok (269 Module).
Mutationsprobe E13: ohne Sperren rot.
Mobil/Desktop: nur Chromium-Emulation (390 px / 1280 px), keine echten Geräte.

## Einführung
1. Branch prüfen und mergen (Entscheidung Christian).
2. Server: `cd /root/Neu`, `git pull`, `cd markentrix-server`, `sudo bash install.sh` (Migrationen 239 bis 242 laufen mit), `sudo mkctl selbsttest`.
3. Neue Ads-/Social-Vorlagen (Status „Entwurf“) als Volladmin prüfen und bestätigen.
4. Kundenwebsites mit Shop: Feld `vorgang` in der Bestellung mitsenden (`docs/WEBSITE-API.md`), sonst kein Schutz vor Doppelbestellung.

## Offen
- Entschieden am 01.01.2027 und umgesetzt: Wartungsplan-Positionen in Ankündigung und Anwendung (Migration 241, t331); Export nur mit „finanzen“ (t325); Meta Ads und Druckwerbung im Katalog (Migration 242, t333) ohne Preis, nur auf Anfrage.
- F: Preise, Laufzeit und Leistungsumfang für META_ADS und DRUCKWERBUNG (Inhaber, Admin → Preise/Pakete); Stornobeleg nach Rechnung (E07, Steuerberater); E12 Widerspruch zur Datei (B11 gilt).
- O: Zustand „läuft“ bei Veröffentlichung (E11); Websites senden `vorgang` noch nicht (E10); KI-Testprotokoll-Vorlage.
- Nicht ausführbar: echte Geräte, echte Integrationen (Google Ads, Meta, PayPal, Mailzustellung), Wiederherstellung auf fremdem System, Last.
- Aus früheren Aufträgen weiter offen: Abnahmebericht `responsive-ui`, Rückmeldung zum Deploy von `server-paket`, A01–A10-Gesamtbericht.
