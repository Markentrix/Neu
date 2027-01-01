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
SELECT rls_intern('vorgangskennungen');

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
