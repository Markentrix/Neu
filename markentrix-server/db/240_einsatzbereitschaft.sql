-- 240 Einsatzbereitschaft (E01–E13): Bindung von Freigaben an die konkrete Leistung (E03).
ALTER TABLE kundenfreigaben ADD COLUMN IF NOT EXISTS buchung_id uuid REFERENCES buchungen(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS kundenfreigaben_buchung ON kundenfreigaben (buchung_id) WHERE buchung_id IS NOT NULL;

-- E02/E10: Vorgangskennungen gegen Doppelverarbeitung bei Wiederholung (verlorene Antwort, erneutes Senden aus der Warteschlange).
CREATE TABLE IF NOT EXISTS vorgangskennungen (
  kennung     text NOT NULL,
  benutzer_id uuid NOT NULL,
  pfad        text NOT NULL,
  antwort     jsonb,
  erstellt_am timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (benutzer_id, kennung)
);
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename = 'vorgangskennungen' AND policyname = 'intern') THEN PERFORM rls_intern('vorgangskennungen'); END IF;
END $$;   -- erneuter Lauf ohne Fehler

-- E07: Rechnungsinhalt als Stand sichern (Betriebsangaben und Rechnungseinstellungen zum Ausstellungszeitpunkt).
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS rechnung_stand jsonb;
-- E10: Wiederholungskennung der Bestellannahme (von der Website mitgeschickt).
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS vorgang text;
CREATE UNIQUE INDEX IF NOT EXISTS shop_bestellungen_vorgang ON shop_bestellungen (kunden_id, vorgang) WHERE vorgang IS NOT NULL;

-- E11: Veröffentlichungszustand einer Website getrennt von „live“: beauftragt → erfolgreich | fehlgeschlagen (Rückmeldung des Server-Dienstes).
ALTER TABLE websites ADD COLUMN IF NOT EXISTS veroeffentlichung_status text CHECK (veroeffentlichung_status IN ('beauftragt','erfolgreich','fehlgeschlagen'));
ALTER TABLE websites ADD COLUMN IF NOT EXISTS veroeffentlichung_upload text;
ALTER TABLE websites ADD COLUMN IF NOT EXISTS veroeffentlichung_am timestamptz;   -- Zeitpunkt der bestätigten Veröffentlichung durch den Server-Dienst
ALTER TABLE websites ADD COLUMN IF NOT EXISTS veroeffentlichung_text text;

-- E05/E06/E13: Zustand je Empfänger einer Preisänderung (eigener Stichtag bei später zugestellter Ankündigung, Klärung, begründete Ausnahme).
ALTER TABLE preisaenderung_kunden ADD COLUMN IF NOT EXISTS wirksam_ab date;          -- gesetzt, wenn die Ankündigung erst nach dem allgemeinen Stichtag-Vorlauf zugestellt wurde
ALTER TABLE preisaenderung_kunden ADD COLUMN IF NOT EXISTS klaerung text;            -- Grund, warum die Anwendung für diesen Kunden angehalten ist
ALTER TABLE preisaenderung_kunden ADD COLUMN IF NOT EXISTS ausgenommen_am timestamptz;
ALTER TABLE preisaenderung_kunden ADD COLUMN IF NOT EXISTS ausgenommen_von text;
ALTER TABLE preisaenderung_kunden ADD COLUMN IF NOT EXISTS ausnahme_grund text;

-- Leistungsabläufe: Vorlagen können auf ein einzelnes Produkt beschränkt sein (Google Ads, Social Media); ohne Angabe gelten sie für die ganze Kategorie.
ALTER TABLE leistung_vorlagen ADD COLUMN IF NOT EXISTS produkt_code text;
INSERT INTO leistung_vorlagen (kategorie, schluessel, produkt_code, titel, tage, verantwortlich, art, voraussetzung, vorgaenger, braucht, freigabe, abschluss, sortierung) VALUES
 ('lead','ads_zugaenge','GOOGLE_ADS_AGENT','Konto- und Tracking-Zugänge klären',5,'Projektverantwortlicher','einmalig','Auftrag ist bestätigt',NULL,NULL,false,'Zugänge (Google-Ads-Konto, Zahlungsart beim Kunden, Tracking) sind dokumentiert',10),
 ('lead','ads_ziel','GOOGLE_ADS_AGENT','Zielsetzung und vereinbartes Werbebudget festhalten',7,'Projektverantwortlicher','einmalig','Zugänge liegen vor','ads_zugaenge',NULL,false,'Ziel und das vom Kunden bestätigte Werbebudget stehen im Auftrag (Werbebudget gehört dem Kunden und wird nicht von Markentrix gezahlt)',20),
 ('lead','ads_einrichtung','GOOGLE_ADS_AGENT','Kampagne einrichten (pausiert)',12,'Projektverantwortlicher','einmalig','Ziel und Budget liegen vor','ads_ziel',NULL,false,'Kampagne ist angelegt und pausiert',30),
 ('lead','ads_freigabe','GOOGLE_ADS_AGENT','Anzeigentexte und Motive vom Kunden freigeben lassen',14,'Projektverantwortlicher','einmalig','Kampagne ist eingerichtet','ads_einrichtung','freigabe',true,'Freigabe des zuletzt vorgelegten Stands dieser Leistung liegt vor',40),
 ('lead','ads_start','GOOGLE_ADS_AGENT','Kampagne starten',15,'Projektverantwortlicher','einmalig','Freigabe liegt vor','ads_freigabe',NULL,false,'Kampagne läuft, Startzeitpunkt und Budget sind dokumentiert',50),
 ('lead','ads_ueberwachung','GOOGLE_ADS_AGENT','Kampagne überwachen (Budget, Leistung, Fehler)',30,'Projektverantwortlicher','laufend','Kampagne läuft','ads_start',NULL,false,'Monatliche Kontrolle dokumentiert',60),
 ('lead','ads_bericht','GOOGLE_ADS_AGENT','Ergebnisbericht an den Kunden',30,'Projektverantwortlicher','laufend','Kampagne läuft','ads_start',NULL,false,'Bericht ist beim Kunden',70),
 ('sichtbarkeit','social_plan','SOCIAL_MEDIA','Redaktionsplan erstellen',5,'Projektverantwortlicher','laufend','Auftrag ist bestätigt',NULL,NULL,false,'Redaktionsplan für den Zeitraum liegt vor',110),
 ('sichtbarkeit','social_inhalte','SOCIAL_MEDIA','Beiträge erstellen',10,'Projektverantwortlicher','laufend','Redaktionsplan liegt vor','social_plan',NULL,false,'Beiträge sind fertig zur Freigabe',120),
 ('sichtbarkeit','social_freigabe','SOCIAL_MEDIA','Beiträge vom Kunden freigeben lassen',14,'Projektverantwortlicher','laufend','Beiträge liegen vor','social_inhalte','freigabe',true,'Freigabe des zuletzt vorgelegten Stands dieser Leistung liegt vor',130),
 ('sichtbarkeit','social_veroeffentlichung','SOCIAL_MEDIA','Beiträge veröffentlichen und Fehler behandeln',21,'Projektverantwortlicher','laufend','Freigabe liegt vor','social_freigabe',NULL,false,'Beiträge sind veröffentlicht; fehlgeschlagene sind erneut angestoßen oder mit Grund dokumentiert',140),
 ('sichtbarkeit','social_auswertung','SOCIAL_MEDIA','Monatliche Auswertung',30,'Projektverantwortlicher','laufend','Beiträge sind veröffentlicht','social_veroeffentlichung',NULL,false,'Auswertung liegt vor und ist dem Kunden gegeben',150)
ON CONFLICT (kategorie, schluessel) DO NOTHING;
