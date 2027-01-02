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
- **B11** Alles bleibt sichtbar: Auftragsakte, Umfang und Änderungen zeigen Preisvermerke auch Admins ohne Bereich „finanzen“ (keine serverseitige Filterung). Geschützt bleiben Aktionen und Listen des Bereichs „finanzen“ (Belege, Rechnung, Zahlung). Offene Frage dazu: Der Datenexport eines Kunden (`export.zip`, enthält Beleg-PDFs) ist für Admins mit Bereich „kunden“ abrufbar. **Entschieden 01.01.2027:** Der Admin-Export enthält Angebote, Rechnungen, Belege-PDFs und Shop-Bestellungen nur mit Bereich „finanzen“ (sonst Hinweis `belege/HINWEIS.txt`); Volladmins unverändert (`t325`).
- **B13/B14** Eine alte Freigabe oder Qualitätsprüfung wird ungültig, wenn sich der freigegebene Stand (inkl. Demo-Dateien) ändert. Veröffentlichung ist bis zur neuen Freigabe und Prüfung gesperrt (auch mit „trotzdem“). Freigaben ohne festgehaltenen Stand oder ohne Demo-Bindung gelten nicht mehr als Nachweis („Klärung erforderlich“, Blockade `freigabe_klaerung`); die Historie bleibt unverändert, eine neue Freigabe ist nötig oder eine begründete Einzelausnahme. Der Rückweg auf einen freigegebenen Stand läuft über `/api/admin/websites/zurueck`.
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

## Einsatzbereitschaft E01–E13 und Leistungsabläufe (Migration 240)

Grundlage: „Markentrix_Einsatzbereitschaft_2027-01-01.md“. Stand Commits auf Branch `korrektur-agentursystem`. Zustände: **V** = implementiert und durch eigenen Test verifiziert (Testumgebung, keine Produktion) · **O** = implementiert, Prüfung noch offen · **F** = fachliche Entscheidung erforderlich.

| Nr. | Befund | Umsetzung | Test | Zustand |
|---|---|---|---|---|
| E01 | Offline-Speicher/Warteschlange nicht an Benutzer gebunden | Besitzerkennung `mk-owner` (aus `/api/me`); Zwischenspeicher und Einträge tragen den Besitzer; Einträge anderer Konten werden nie gesendet und nicht angezeigt; Wechsel löscht den Zwischenspeicher; Abmelden löscht Warteschlange nicht mehr (kein stiller Verlust) | t328 (Browser: A legt Eintrag an, Sitzung abgelaufen, B meldet sich an, A meldet sich wieder an) | V (Chromium-Emulation, keine echten Geräte) |
| E02 | Einträge gingen nach jeder Antwort ≠ 401 verloren | 5xx/429/408 bleiben wartend und werden wiederholt; dauerhafte Ablehnung (4xx) kommt in die sichtbare Klärliste (Leiste „Anzeigen“, „Verwerfen“); feste Vorgangskennung je Eintrag (`X-MK-Vorgang`), serverseitig `vorgangskennungen` für Lead-Kontakt/Notiz (Vertrieb und Admin) | t328 (503, 422, verlorene Antwort ohne Dublette; Serverprüfung gleiche/fremde/ungültige Kennung) | V für die vier Lead-Routen; andere Routen nutzen die Warteschlange nicht |
| E03 | Freigabe/Prüfung galt kundenweit | `kundenfreigaben.buchung_id`; Voraussetzung „Freigabe“ und „Prüfung“ gelten je Leistung; Freigaben gelten nur für die Buchung, Periode und Aufgabe, auf die sie ausgestellt sind (Nachprüfung 2: der frühere Rückfall auf die einzige laufende Leistung der Kategorie entfällt); Qualitätsprüfung mit Freigabe einer anderen Leistung wird abgewiesen | t327, t332 | V |
| E04 | Fehlender Vorgänger blockierte nicht | fehlende/abgebrochene Vorgängeraufgabe = Voraussetzung nicht erfüllt; begründete Ausnahme (mind. 10 Zeichen) bleibt möglich und wird protokolliert | t327 | V |
| E05 | Ankündigung ≠ Anwendung bei festem Rabatt | Entscheidung des Inhabers: Prozent auf den tatsächlich gezahlten Betrag (Listenpreis − Rabatt); Rabatt bleibt, Listenpreis steigt; neuer Betrag = genau der angekündigte (Rundungsrest auf letzte Buchung); haben sich die Beträge seit der Ankündigung geändert, wird nicht angewendet, sondern eine Klärung gesetzt. Entscheidung Inhaber 01.01.2027 (Migration 241): feste Positionen aktiver Wartungspläne (`abrechnungsplaene`, nicht aus Buchungen) stehen alt/neu in Ankündigungsmail und Kundenseite, werden je Kunde als `plan_stand` festgehalten und nur angewendet, wenn sie seit der Ankündigung unverändert sind (sonst Klärung) | t331, t61 | V |
| E06 | Nicht erreichte Kunden wurden nicht offen gehalten | Entscheidung des Inhabers: offen bleiben, bis zugestellt. Änderung bleibt „angekündigt“, solange ein aktiver Empfänger weder angewendet noch widersprochen noch begründet ausgenommen ist; spätere Zustellung bekommt eigenen Stichtag (mind. 30 Tage); Klärliste im Admin; Ausnahme nur mit Begründung (`…/kunden/{id}/ausnehmen`, protokolliert) | t331 | V |
| E07 | Shop-Rechnung wurde bei Abruf neu erzeugt | Rechnungsstand (Betriebsangaben, Steuer-/Bankangaben) wird bei der Ausstellung gesichert; Abruf nutzt den Stand; ausgestellte Rechnung einer stornierten Bestellung bleibt abrufbar, Versand wird gesperrt. **Offen F:** Stornorechnung/Gutschrift bei Storno nach Rechnung (Steuerberater) | t329, t125 | V (Stand); Storno-Beleg: F |
| E08 | Quittung ohne Zahlungseingang | Quittung nur mit vermerktem Zahlungseingang, vollständiger Gutscheindeckung oder „abgeholt“ bei Zahlung bei Abholung | t329 | V |
| E09 | Storno und Rückabwicklung in getrennten Transaktionen | Statuswechsel und Rückbuchung (Bestand, Gutschein, Rabattcode) in einer Transaktion, ebenso im Autostorno | t329, t125 | V |
| E10 | Keine Wiederholungskennung bei Bestellannahme | optionales Feld `vorgang` in `POST /api/anfrage` (typ=bestellung), eindeutig je Kunde; Wiederholung liefert dieselbe Bestellnummer; **die Kundenwebsite muss `vorgang` mitsenden** (siehe `docs/WEBSITE-API.md`); ohne Kennung kein Schutz | t329 | V serverseitig; Websites senden das Feld noch nicht: O |
| E11 | Website „live“ vor Rückmeldung des Server-Dienstes | `websites.veroeffentlichung_status` beauftragt → erfolgreich/fehlgeschlagen (mit Text und Bestätigungszeitpunkt) aus der Rückmeldung des Workers, im Admin sichtbar. Der bisherige Status `live` und `letzte_veroeffentlichung` bleiben als „Beauftragt“-Zeitpunkt bestehen, weil Überwachungen darauf aufbauen. Ein eigener Zustand „läuft“ ist nicht möglich, der Worker meldet keinen Start | t330, t73, t48 | V (beauftragt/erfolgreich/fehlgeschlagen); „läuft“: O |
| E12 | Preise in Umfangsliste/Auftragsakte für eingeschränkte Admins | Entscheidung B11 des Inhabers: alles sichtbar lassen; dokumentiert, nicht geändert | t315 | F entschieden (Widerspruch zur Datei bleibt dokumentiert) |
| E13 | Parallele Preisanpassung ohne Zeilensperre | je Kunde eigene Transaktion mit Zeilensperre (`FOR UPDATE`) auf Empfängerzeile und Buchungen; `planvertrag.preis_freigeben` sperrte bereits; `preis_anwenden` rechnet nur aus, ohne zu speichern | t331 (sechs parallele Läufe; Mutationsprobe ohne Sperren wurde rot) | V |

### Leistungsabläufe (Grundlage: aktueller Katalog)
Im Katalog gibt es: KI (ONE/BUSINESS/KOMPLETT/ENTERPRISE), Websites (LANDING START/LANDING/BUSINESS WEB/WEB + FUNNEL), CI, Sichtbarkeit (Social Media, Local Visibility, Bewertungsanfragen, Newsletter, Google-Business-Postings), Personal Branding, Lead (Lead-Agent, Google Ads Agent). **Meta Ads und Druckwerbung** wurden am 01.01.2027 auf Entscheidung des Inhabers als Katalogprodukte aufgenommen (Migration 242): `META_ADS` (Kategorie lead) und `DRUCKWERBUNG` (Kategorie ci), beide nur auf Anfrage, nicht einzeln buchbar, ohne Preis und ohne Mindestlaufzeit, weil markentrix.de dazu keine Preise nennt; Preise und Umfang setzt der Inhaber. Aufgabenketten nur für das jeweilige Produkt (t333).

| Leistung | Ablauf vorhanden | Nachweis | Zustand |
|---|---|---|---|
| Websites | Unterlagen → Entwurf → versionsgebundene Freigabe → Qualitätsprüfung → Veröffentlichung → Betreuung (Vorlagen 238/239; Bindung an die Leistung E03; Veröffentlichung erst nach Server-Rückmeldung E11) | t312, t313, t319, t320, t327, t330 | V |
| Google Ads | neu (Vorlagen `ads_*` nur für GOOGLE_ADS_AGENT, Status „entwurf“ = ungeprüfte Vorlage): Zugänge → Ziel und vereinbartes Werbebudget → Einrichtung (pausiert) → Freigabe Texte/Motive je Leistung → Start → Überwachung → Bericht; Änderung/Beendigung über Änderungsanträge, Teilkündigung, Vertragsende und Zugangsübergabe (B04/B15/B16) | t332 | V für die Aufgabenkette und die Freigabe je Leistung. Keine Anbindung an Google Ads, keine Budget- oder Kostenverfolgung: F/O |
| Meta Ads | Vorlagen `meta_*` (wie Google Ads: Zugänge, Ziel/Budget, Einrichtung pausiert, Freigabe je Leistung, Start, Überwachung, Bericht) | t333 | V Aufgabenkette; Vorlagen „Entwurf“; Preis/Umfang: F |
| Social Media | neu (Vorlagen `social_*` nur für SOCIAL_MEDIA): Redaktionsplan → Beiträge → Freigabe je Leistung → Veröffentlichung (mit Fehlerbehandlung als Aufgabenziel) → Auswertung | t332 | V für Aufgabenkette; keine Anbindung an Netzwerke/Metricool, kein Redaktionskalender, Fehlerbehandlung nur als dokumentierte Aufgabe: O |
| KI-Automatisierung | Einrichtung/Zugänge → Umsetzung → Abnahme → Betreuung (Vorlagen 238); Funktionstest inkl. Fehlerfälle ist nur als Abschlusskriterium der Umsetzungsaufgabe formuliert | t325 (Gesamtablauf) | teilweise V; Testprotokoll-Vorlage: O |
| Druckwerbung | Vorlagen `druck_*`: Vorgaben → Entwurf → Druckfreigabe je Leistung → Produktion → Lieferung prüfen | t333 | V Aufgabenkette; Vorlagen „Entwurf“; Preis/Umfang: F |

Die neuen Vorlagen tragen den Status „entwurf“ (ungeprüft), bis ein Volladmin sie unter den Leistungsvorlagen bestätigt. Sie enthalten keine Preise, Fristen gegenüber Kunden oder Leistungsversprechen; die Tage sind interne Sollwerte.

### Nicht ausführbar / offen
- Echte Geräte (iPhone, Android), echte Integrationen (Google Ads, Metricool/Meta, PayPal, Mailzustellung), Wiederherstellungstest auf fremdem System und Lasttests wurden nicht ausgeführt. Browser-Nachweise sind Chromium-Emulation.
- Release-Stand/Rollenmatrix/Betriebszustandsseite/Wiederherstellung (betriebliche Ergänzungen der Datei) sind nicht neu gebaut; vorhandene Funktionen (Systemstatus, mkctl selbsttest/restore-test, Rollenprüfungen t325) wurden nicht dupliziert.
- Anwalt/Steuerberater: Stornobeleg nach Rechnung (E07), Aufbewahrung der Nachweise (B15), Preisänderungs-Regeln zur einseitigen Anpassung.

### Social Start und Social Plus (Migration 243, 02.01.2027)
Entscheidung Inhaber: Die Preise der Website gelten. `SOCIAL_START` 399 € und `SOCIAL_PLUS` 599 € netto monatlich (markentrix.de/preise, abgerufen 02.01.2027; Umfang wie dort beschrieben), gültig ab 01.01.2027, ohne hinterlegte Mindestlaufzeit (die Website nennt keine, sie steht im schriftlichen Angebot). `SOCIAL_MEDIA` (749 €, Preisliste September 2026) bleibt für bestehende Buchungen unverändert. Ablaufvorlagen je Produkt (`socialstart_*`, `socialplus_*`), Tests t333 (Aufgabenketten getrennt) und Katalog-Tests t4, t89, t125, t126, t146, t174, t238, t239, t305, t316, t329 grün. KI-Agenten und Stufenpreise der Website stimmen mit dem Katalog überein (ONE 1.490/349 €, BUSINESS 2.490/699 €, KOMPLETT 3.490/1.190 €); die Stufen „Auftritt/Anfragen-System/Immer erreichbar“ wurden nicht mit Paketen abgeglichen. Offen: Ob `SOCIAL_MEDIA` für Neukunden ausgeblendet werden soll (Inhaber).


### Nachprüfung 2 (02.01.2027, Branch `nachpruefung-2`)
| Punkt | Befund | Umsetzung | Test |
|---|---|---|---|
| 1 | Wiederkehrende Aufgaben suchten die älteste Vorgängeraufgabe statt der der eigenen Periode | `aufgaben.periode` (Migration 244, Rückfüllung aus dem Schlüssel); Vorgänger je Buchung und Periode; Klärung bei unbestimmbarer Periode | t334 |
| 2 | Freigabe nicht eindeutig zugeordnet (Einzelbuchungs-Rückfall) | `kundenfreigaben.periode`, `aufgabe_id`; serverseitige Prüfung Kunde/Buchung/Aufgabe; kein Rückfall | t334, t319, t332 |
| 3 | Altfreigaben ohne Stand galten | `freigabestand.gueltig()` verneint; Blockade `freigabe_klaerung`; Historie bleibt | t334 |
| 4 | Shop: `vorgang` nur mit Mail-Vergleich | Inhalts-Fingerabdruck (Migration 245), 409 bei verändertem Inhalt, Parallelität über Sperre + Unique-Index; Website-Clients sind außerhalb dieses Repos (Abhängigkeit, siehe WEBSITE-API.md) | t335 |
| 5 | Rechnung ohne vollständigen Stand | Stand Version 2 (Bestellung, Positionen, Betrieb, Einstellungen), Altbestand gekennzeichnet (nicht nachrekonstruiert), Stornobeleg mit eigener Nummer (Migration 246); steuerliche Behandlung offen (Steuerberatung) | t336 |
| 6 | t220/t283 instabil | feste Wartezeiten durch Zustandswartezeiten ersetzt | t220, t283 (unter Last) |
| 7 | Tabs/Kontowechsel | Warteschlange mit Web Locks, Entfernen per Kennung; Abläufe A–J siehe Abschlussbericht | t338 |
| 8 | Mobil/Desktop | Shop-Belege in 7 Ansichten (Emulation) | t339 |
| 9 | Migrationen | Migration 240 erneut lauffähig; Re-Run-Test 240–246 | t337 |

### Ergänzung Q1–Q9 (02.01.2027)
Siehe `docs/ABNAHMEBERICHT-NACHPRUEFUNG-2.md` (Tabelle Q1–Q9). Kurz: Shop-Belege bleiben beim Offboarding (Migration 247, Frist offen); Zugänge ungeklärt/ohne Eigentümer sperren die Kundenlöschung, begründete Ausnahme nur Volladmin; Abrechnung nach Leistungsmonaten (Beginn/Ende) und vergangene Zeiträume nur nach Klärung (Migration 248, `/api/admin/abrechnung-klaerungen`); Festpläne bei Leistungsende gesperrt bis Entscheidung; Aufgaben beendeter Leistungen „abgebrochen“ und Leistungslücken zur Klärung (Migration 249, `/api/admin/leistungsluecken`); Zusatzangebote → Übernahmeschritt (Migration 250, `/api/admin/angebot-uebernahmen`); Leistung ↔ Auftrag nur ausdrücklich oder bei eindeutigem Bestand. Tests t340–t344.
