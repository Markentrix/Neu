-- 173 Neue Preisliste (Paketdefinition Fassung 5, Stand 30.11.2026): drei Stufen Auftritt, Anfragen-System, Immer erreichbar.
-- Die alte Preisliste (Stand September 2026) wird ausgeblendet, nicht gelöscht: bestehende Kunden, Buchungen und Belege verweisen darauf,
-- und Preise bleiben als Nachweis erhalten. Ausgeblendete Pakete erscheinen weder im Katalog noch im Angebot noch beim Vertrieb.
BEGIN;

UPDATE produkte SET aktiv = false
 WHERE code NOT IN ('STUFE_AUFTRITT','STUFE_ANFRAGEN','STUFE_ERREICHBAR','ZUSATZ_SEITEN','LOCAL_VISIBILITY');

INSERT INTO produkte (code, kategorie, name, beschreibung, abrechnung, laufzeit_monate, inklusive_minuten, inklusive_nachrichten, mehrminutenpreis_cent, nur_auf_anfrage, einzeln_buchbar, aktiv, sortierung, eigen, leistungen) VALUES
 ('STUFE_AUFTRITT', 'kombi', 'Auftritt', 'Stufe 1 · Gefunden werden und gut aussehen. Für Betriebe, die eine neue Website brauchen und Anfragen vorerst selbst beantworten.',
  'projekt_pflege', 12, NULL, NULL, NULL, false, true, true, 1, true,
  '["Website bis zu sieben Seiten, Deutsch und Englisch, Texte und Bildauswahl von Markentrix, für Handy und Computer","Rechtsseiten: Impressum mit den Angaben des Kunden, Datenschutzhinweise von Markentrix","Anfrageweg: Kontaktformular und Rückrufwunsch, jede Anfrage landet im Kundenportal","Auffindbarkeit: Grundlagen für Google und KI-Antworten (Seitentitel, Beschreibungen, strukturierte Daten, Sitemap)","Google-Profil einmalig überarbeitet","Bewertungsanfragen per E-Mail mit Erinnerung nach 3 und 7 Tagen","Kundenportal mit Einweisung als PDF, auf Wunsch per Videogespräch","Monatlich: Hosting in Deutschland, Sicherung und Updates, bis zu zwei kleine Inhaltsänderungen, fester Ansprechpartner (Antwort an Werktagen innerhalb von 24 Stunden)"]'::jsonb),
 ('STUFE_ANFRAGEN', 'kombi', 'Anfragen-System', 'Stufe 2 · Standardempfehlung · Jede Anfrage wird beantwortet. Für Betriebe, bei denen schriftliche Anfragen liegen bleiben und Termine per Hand vergeben werden.',
  'projekt_pflege', 12, NULL, 1500, NULL, false, true, true, 2, true,
  '["Alles aus der Stufe Auftritt","Online-Terminbuchung mit Anbindung an das Kalendersystem des Betriebs, sonst Google Calendar; Bestätigung und Erinnerung per E-Mail 24 Stunden, 6 Stunden und 1 Stunde vorher","Agent für WhatsApp oder E-Mail (ein Kanal nach Wahl): Gesprächsleitfaden, Wissensbasis, Übergaberegeln, Testbetrieb, Datenschutzdokumentation; weist auf den Einsatz eines KI-Systems hin","Bis zu 1.500 Nachrichten des Agenten im Monat, Gebühren von WhatsApp enthalten","Kundenportal zusätzlich mit Anfragen des Agenten, Terminen und Bewertungen"]'::jsonb),
 ('STUFE_ERREICHBAR', 'kombi', 'Immer erreichbar', 'Stufe 3 · Kein Anruf geht mehr verloren. Für Betriebe, in denen das Telefon klingelt, während alle arbeiten.',
  'projekt_pflege', 12, 600, 3000, 55, false, true, true, 3, true,
  '["Alles aus der Stufe Anfragen-System","Agent am Telefon auf einer Rufnummer oder Weiterleitung des Betriebs: Gesprächsleitfaden, Wissensbasis, Übergaberegeln, Kalenderanbindung für die Terminvergabe, Testbetrieb, Datenschutzdokumentation","Bis zu 600 Telefonminuten im Monat, weitere Minuten 0,55 € je Minute nur nach vorheriger Zustimmung","Agent für WhatsApp mit gemeinsamer Wissensbasis, bis zu 3.000 Nachrichten des Agenten im Monat, Gebühren von WhatsApp enthalten","Kundenportal zusätzlich mit Anrufen, Anliegen und Ergebnis"]'::jsonb),
 ('ZUSATZ_SEITEN', 'kombi', 'Weitere Seiten und Anfragestrecke', 'Zusatzoption zur Stufe Auftritt: Erweiterung bis zu zwölf Seiten mit Anfragestrecke.',
  'projekt_pflege', 12, NULL, NULL, NULL, false, true, true, 10, true,
  '["Erweiterung der Website bis zu zwölf Seiten","Anfragestrecke"]'::jsonb)
ON CONFLICT (code) DO UPDATE SET aktiv = true, name = EXCLUDED.name, beschreibung = EXCLUDED.beschreibung, abrechnung = EXCLUDED.abrechnung, laufzeit_monate = EXCLUDED.laufzeit_monate,
  inklusive_minuten = EXCLUDED.inklusive_minuten, inklusive_nachrichten = EXCLUDED.inklusive_nachrichten, mehrminutenpreis_cent = EXCLUDED.mehrminutenpreis_cent,
  sortierung = EXCLUDED.sortierung, leistungen = EXCLUDED.leistungen;

-- Zusatzoption „Laufende Pflege des Google-Profils und lokale Suche“ (449 € im Monat) ist das bestehende Paket LOCAL VISIBILITY und bleibt sichtbar.
UPDATE produkte SET sortierung = 11, name = 'LOCAL VISIBILITY (Google-Profil und lokale Suche)' WHERE code = 'LOCAL_VISIBILITY';

INSERT INTO produkt_preise (produkt_code, gueltig_ab, einrichtung_cent, monatlich_cent, projekt_cent, ab_preis, quelle) VALUES
 ('STUFE_AUFTRITT',   '2026-11-30', NULL, 8900,  449000, false, 'Paketdefinition Fassung 5, Stand 30.11.2026'),
 ('STUFE_ANFRAGEN',   '2026-11-30', NULL, 54900, 549000, false, 'Paketdefinition Fassung 5, Stand 30.11.2026'),
 ('STUFE_ERREICHBAR', '2026-11-30', NULL, 89900, 648000, false, 'Paketdefinition Fassung 5, Stand 30.11.2026'),
 ('ZUSATZ_SEITEN',    '2026-11-30', NULL, 4000,  250000, false, 'Paketdefinition Fassung 5, Stand 30.11.2026')
ON CONFLICT (produkt_code, gueltig_ab) DO UPDATE SET einrichtung_cent = EXCLUDED.einrichtung_cent, monatlich_cent = EXCLUDED.monatlich_cent, projekt_cent = EXCLUDED.projekt_cent, quelle = EXCLUDED.quelle;

-- Module, die ein neuer Kunde mit dem Paket automatisch bekommt
INSERT INTO produkt_module (produkt_code, modul_code)
SELECT p.code, m.code FROM (VALUES ('STUFE_AUFTRITT'),('STUFE_ANFRAGEN'),('STUFE_ERREICHBAR'),('ZUSATZ_SEITEN')) p(code)
CROSS JOIN (VALUES ('einstellungen'),('kontakte_angebote_vertraege'),('website'),('anfragen_termine')) m(code) ON CONFLICT DO NOTHING;
INSERT INTO produkt_module (produkt_code, modul_code)
SELECT p.code, m.code FROM (VALUES ('STUFE_ANFRAGEN'),('STUFE_ERREICHBAR')) p(code)
CROSS JOIN (VALUES ('ki_chat'),('automationen'),('kalender')) m(code) ON CONFLICT DO NOTHING;

-- Konditionen: Stand, Differenzpreise beim Stufenwechsel, Mehrverbrauch. Kombi-Nachlässe der alten Preisliste entfallen.
INSERT INTO konditionen (schluessel, wert_text, wert_zahl, beschreibung) VALUES
 ('preisstand', 'Stand 30. November 2026 (Paketdefinition Fassung 5)', NULL, 'Alle Preise netto zuzüglich 19 % Umsatzsteuer, Angebot nur für Unternehmer (§ 14 BGB)'),
 ('minutenpreis_extra_cent', NULL, 55, 'Telefonminuten über dem Kontingent (Immer erreichbar), je Minute, nur nach vorheriger Zustimmung des Kunden'),
 ('nachrichten_extra_cent', NULL, 4900, 'Nachrichten über dem Kontingent, je 500 Nachrichten, nur nach vorheriger Zustimmung des Kunden'),
 ('kanalwechsel_cent', NULL, 4900, 'Anfragen-System: Wechsel des Kanals zwischen WhatsApp und E-Mail, höchstens einmal im Monat'),
 ('wechsel_auftritt_anfragen_einmalig_cent', NULL, 100000, 'Stufenwechsel Auftritt zu Anfragen-System, einmalig (Differenz)'),
 ('wechsel_auftritt_anfragen_monat_cent', NULL, 46000, 'Stufenwechsel Auftritt zu Anfragen-System, mehr im Monat'),
 ('wechsel_auftritt_erreichbar_einmalig_cent', NULL, 199000, 'Stufenwechsel Auftritt zu Immer erreichbar, einmalig (Differenz)'),
 ('wechsel_auftritt_erreichbar_monat_cent', NULL, 81000, 'Stufenwechsel Auftritt zu Immer erreichbar, mehr im Monat'),
 ('wechsel_anfragen_erreichbar_einmalig_cent', NULL, 99000, 'Stufenwechsel Anfragen-System zu Immer erreichbar, einmalig (Differenz)'),
 ('wechsel_anfragen_erreichbar_monat_cent', NULL, 35000, 'Stufenwechsel Anfragen-System zu Immer erreichbar, mehr im Monat'),
 ('livegang_werktage', NULL, 15, 'Ziel für den Livegang (Website und Agent), sobald Logo, Fotos und Antworten aus dem Erstgespräch vorliegen'),
 ('inhaltsaenderungen_monat', NULL, 2, 'Kleine Inhaltsänderungen im Monat, in der Monatsrate enthalten'),
 ('korrekturrunden', NULL, 2, 'Enthaltene Korrekturrunden')
ON CONFLICT (schluessel) DO UPDATE SET wert_text = EXCLUDED.wert_text, wert_zahl = EXCLUDED.wert_zahl, beschreibung = EXCLUDED.beschreibung, geaendert_am = now();
UPDATE konditionen SET wert_zahl = 0, geaendert_am = now() WHERE schluessel IN ('kombi_web_ki_cent', 'kombi_ci_web_cent');
COMMIT;
