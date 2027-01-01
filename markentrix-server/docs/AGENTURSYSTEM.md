# Agentursystem A01–A10: Überblick, Einführung, Grenzen

Stand: Branch `agentursystem`, Migration `238_agentursystem.sql`. Alles baut auf vorhandenen Tabellen auf; es gibt keine zweite Kundenakte, keine zweite Aufgabenverwaltung und keine neue Statuswelt.

## Was es gibt
| A | Funktion | Endpunkte (Admin, `/api/admin/…`) | Tabellen |
|---|---|---|---|
| A01 | Auftragsakte als Sicht auf vorhandene Daten mit Quellenkarte und Hinweisen auf fehlende/widersprüchliche Verknüpfungen | `GET kunden/{id}/auftragsakte` | keine eigene (liest kunden, leads, belege, buchungen, aufgaben, kundenfreigaben …) |
| A02 | Verbindlicher Leistungsumfang je Buchung, Änderungsprozess (Zusatz, Änderung, Beendigung) mit Auswirkung, Kundenbestätigung oder schriftlichem Nachweis, Versionen | `…/umfang`, `…/buchungen/{b}/umfang/*`, `…/aenderungen/*` | `buchung_umfang`, `buchung_umfang_staende`, `buchung_aenderungen` |
| A03 | Aufgabenvorlagen je Leistungsart, einmal je Vorgang, Vorlagen ohne Prüfung als „Entwurf“ gekennzeichnet | `…/buchungen/{b}/aufgaben-erzeugen`, `GET/PUT leistungsvorlagen` | `leistung_vorlagen`, `aufgaben` (+`buchung_id`, `vorlage_status`) |
| A04 | Umsetzungsübergabe Vertrieb → Umsetzung, Projektverantwortlicher, Übernahme/Vertretung, Rückfragen mit sichtbarem Empfänger | `…/umsetzung/*`, Vertrieb: `/api/vertrieb/rueckfragen` | `umsetzungsuebergaben`, `umsetzung_rueckfragen` |
| A05 | Blockaden als Live-Abfrage (Zuständiger, nächste Aktion, Dringlichkeit) | `GET blockaden` | keine (Live-Abfrage, keine Aufgabenflut) |
| A06 | Kundenfreigaben an Version und Inhaltsstand gebunden (`stand_hash`, 409 bei Abweichung) | bestehende Freigabe-Endpunkte (Feld `stand_hash`) | `kundenfreigaben` (+`stand_hash`, `freigegebener_stand`) |
| A07 | Qualitätsprüfung je Leistungsart: automatische Hinweise und menschliche Kontrolle, Ausnahme nur voller Admin mit Begründung | `…/qualitaet*` | `qualitaetspruefungen` |
| A08 | Geldarten getrennt (Rechnungsbetrag, Zahlungseingang, offene Forderung, Kosten für Kunden, eigene Kosten, Provisionen) | `GET geldarten` (Recht „Finanzen“) | keine |
| A09 | Zugänge/Domains/Konten: Eigentümer, Berechtigung, Kostenträger, Vorgehen bei Vertragsende; nur Metadaten und Verweis auf sichere Ablage | `…/zugaenge*` | `kunden_zugaenge` |
| A10 | Vertragsende je Leistung oder ganz: Prüfung, nur betroffene Abläufe stoppen, Nachweise bleiben | `…/vertragsende-pruefung`, `…/buchungen/{b}/beenden` | `buchungen` (+`beendet_grund`, `beendet_am`) |

## Bewusste Grenzen (nichts erfunden)
- Preise, Provisionen und Vertragsbedingungen werden von keinem dieser Module geändert. Änderungen erfassen Preise nur als Vermerk.
- Bestandskunden: fehlender Umfang erscheint als „fehlt/prüfbedürftig“ und wird nie automatisch „bestätigt“. Eigentum/Berechtigung/Kosten bleiben „unbekannt“.
- Aufgabenvorlagen sind Entwürfe und erzeugen Aufgaben mit Vermerk „Vorlage ungeprüft“, bis ein Verantwortlicher die Vorlage bestätigt. Für Personal Branding und Lead-Leistungen gibt es keine Vorlage, weil dafür keine belegte Grundlage im Katalog steht.
- Qualitätsprüfung ist keine rechtliche oder fachliche Zertifizierung. Einwilligung/Tracking prüft der Anwalt.
- Abwesenheit ist nur für Closer/Setter (`vertriebspartner.abwesend_*`) modelliert. Vertretung bei Admins läuft über „Umsetzung übernehmen/zuweisen“.
- Geldarten: Honorar/Werbebudget/Fremdkosten nur dort, wo eine Rechnungsposition das Feld `geldart` trägt; der Rest ist „nicht zuordenbar“. Keine Liquiditätsprognose.
- Zugänge: Eingaben, die nach Passwort/Token aussehen, werden abgewiesen; Kunden sehen diese Daten nie.

## Einführung
1. `git pull origin agentursystem` (nach Freigabe in `server-paket` mergen), dann wie üblich `sudo bash install.sh`, `sudo mkctl selbsttest`. Die Migration 238 läuft mit `mkctl migrate`/`install.sh`; sie ändert keine vorhandenen Daten.
2. Aufgabenvorlagen unter Einstellungen prüfen und bestätigen (`PUT /api/admin/leistungsvorlagen/{kategorie}/{schluessel}`), sonst bleiben erzeugte Aufgaben als „Vorlage ungeprüft“ markiert.
3. Für Bestandskunden: in der Kundenakte pro Leistung „Umfang“ öffnen → „Aus Angebot/Katalog vorschlagen“ → prüfen → bestätigen.
4. Der Tagesjob `auftragsumfang.lauf` erzeugt Leistungsaufgaben für aktive Leistungen (idempotent). Seit den Korrekturen läuft er als eigener Job (`leistungsaufgaben`) und unabhängig von SMTP und Umfragejob; Stapel je Lauf begrenzt.

## Prüfungen vor/nach dem Deployment (nur Lesen)
```
select count(*) from buchung_umfang where bestaetigt_am is null;      -- unbestätigte Umfänge
select count(*) from buchungen b where b.status in ('beauftragt','in_einrichtung','aktiv') and not exists (select 1 from buchung_umfang u where u.buchung_id=b.id);
select count(*) from aufgaben where vorlage_status='entwurf' and status='offen';
select count(*) from kunden_zugaenge where bei_vertragsende='unklar';
```
Tests: `t312` (Hauptablauf), `t313` (Freigabestand, Rechte, Parallelität mit echter PostgreSQL), `t314` (Unterbrechung, Vertretung, Lead→Kunde, Bestandsschutz), `t315` (Browser-Emulation 320–1440 px, Volladmin und eingeschränkter Admin).


# Korrekturen B01–B17 (Branch `korrektur-agentursystem`)
Migration `239_korrektur_agentursystem.sql` (additiv, ohne Datenänderung außer Rückfüllung: vorhandene Umsetzungsübergabe wird „Auftrag 1“, vorhandene Aufgaben bekommen `vorlage_schluessel`). Einführung wie oben: `git pull`, `sudo bash install.sh`, `sudo mkctl selbsttest`.

## Entscheidungen des Inhabers (01.01.2027)
- **B09** Eine Umsetzung je Auftrag (eigener Verantwortlicher, eigene Aufgaben und Abschluss); die Betreuung bleibt am Kunden.
- **B10** Nur Volladmins (`admin_rechte IS NULL`) können Projektverantwortliche sein. Wird ein Verantwortlicher eingeschränkt oder deaktiviert, erscheint die Blockade „verantwortlicher_verwaist“, bis ein Volladmin übernimmt.
- **B11** Alles bleibt sichtbar: Auftragsakte, Umfang und Änderungen zeigen Preisvermerke auch Admins ohne Bereich „finanzen“ (keine serverseitige Filterung). Geschützt bleiben Aktionen und Listen des Bereichs „finanzen“ (Belege, Rechnung, Zahlung). Offene Frage dazu: Der Datenexport eines Kunden (`export.zip`, enthält Beleg-PDFs) ist für Admins mit Bereich „kunden“ abrufbar. Ob das so bleiben soll, ist zu entscheiden; im Test als Ist-Zustand festgehalten (`t325`).
- **B13/B14** Eine alte Freigabe oder Qualitätsprüfung wird ungültig, wenn sich der freigegebene Stand (inkl. Demo-Dateien) ändert. Veröffentlichung ist bis zur neuen Freigabe und Prüfung gesperrt (auch mit „trotzdem“). Die Historie bleibt; der Rückweg auf einen freigegebenen Stand läuft über `/api/admin/websites/zurueck`.
- **B07** Eine Aufgabe mit offener Voraussetzung lässt sich nicht erledigen. Ausnahme nur mit Begründung (mind. 10 Zeichen), wird protokolliert (`aufgabe_ausnahme`) und ist sichtbar, wenn die Voraussetzung später entfällt.
- **B15** Der Kunden-Export enthält Vereinbartes (bestätigter Umfang, Umfangsstände, bestätigte/angewendete Änderungen mit Nachweis, Zugangsdokumentation ohne interne Notizen). Interne Prüfungen, Rückfragen, Übergaben und Notizen bleiben intern. `daten/AUFTRAGSDATEN_MANIFEST.json` nennt je Datei Export, Sichtbarkeit und Schicksal nach Vertragsende. Umfang, Änderungen und Prüfungen werden aufbewahrt (Frist legt der Anwalt fest, keine Frist hinterlegt). Die Zugangsdokumentation wird erst gelöscht, wenn Übergabe/Entzug erledigt ist; vorher verweigert die Löschung mit Nennung der Zugänge.

## Bestandsaufnahme der acht Bereiche (Quellcodesuche, keine Behauptung ohne Fundstelle)
| Bereich | Einstufung | Fundstelle / Begründung |
|---|---|---|
| Kapazität | teilweise | Closer-Gesprächskapazität vorhanden und in früheren Tests geprüft (`kapazitaet.py`). Keine Auslastung der Umsetzung je Mitarbeiter gefunden. Später, wenn konkret gebraucht. |
| Projektbudget/Nachkalkulation | teilweise | Zeiterfassung und Rentabilität je Kunde (`routes_zeit.py`, Tabelle `zeiteintraege`). Kein Soll-Budget je Auftrag; benötigt fachliche Vorgaben (Stundensatz/Budget). Später. |
| Kundenreporting | vorhanden (Bestand, in diesem Lauf nicht neu geprüft) | Monatsbericht mit PDF (`berichte.py`), Kennzahlen (`kennzahlen_extern`), Test t10. |
| Kampagnen-/Werbebudget | teilweise | Geldart „werbebudget“ je Rechnungsposition (B12) und Ausgabenkategorie „werbung“. Kein Werbebudgetkonto und keine Kampagnenverfolgung. Später. |
| Redaktionskalender | teilweise | Tabellen `content_plaene`/`content_beitraege`, Entwürfe aus Vorlagen (`routes_vorlagen.py`). Keine Planungsansicht gefunden. Später. |
| Betreuungsgespräche/Verlängerung | teilweise | Geplante Vertragsenden und Vertragsende-Prüfung vorhanden (B01, `auftragsakte.py`). Kein eigener Gesprächs-/Wiedervorlageprozess gefunden. Später. |
| Externe Dienstleister | teilweise | Ausgaben mit Lieferant und Kategorie (`routes_ausgaben.py`, Tabelle `ausgaben`). Keine Zuordnung Dienstleister ↔ Auftrag/AVV gefunden. Später. |
| Veröffentlichung/Rücksetzung | vorhanden und verifiziert | Freigabestand, Qualitätsgate, Vorversionen und `zurueck` (t320, t48). |
Keine dieser Lücken wurde ergänzt: für keine gab es einen bestätigten Befund, der einen Ablauf unterbricht. Sie sind Produktentscheidungen.

## Tests der Korrekturen
`t316` (B01/B02/B06/B08), `t317` (B03), `t318` (B09/B10), `t319` (B07), `t320` (B05/B13/B14), `t321` (B12), `t322` (B16), `t323` (B15), `t324` (B04, Browser), `t325` (Gesamtablauf, Rechte über direkte API), `t326` (Mobil/Desktop, Tastatur, 200 % Text). Zusätzlich: `t314`/`t315` ohne Scheinprüfungen.
