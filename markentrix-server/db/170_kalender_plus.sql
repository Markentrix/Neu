-- 170 Kalender: wiederkehrende Termine, Ort, Verknüpfung mit Kunde/Lead, Einladung per Mail (.ics) und Erinnerung vor dem Termin.
BEGIN;
ALTER TABLE kalender_eintraege ADD COLUMN IF NOT EXISTS wiederholung text CHECK (wiederholung IN ('taeglich','woechentlich','monatlich','jaehrlich'));
ALTER TABLE kalender_eintraege ADD COLUMN IF NOT EXISTS wiederholung_bis date;
ALTER TABLE kalender_eintraege ADD COLUMN IF NOT EXISTS ort text;
ALTER TABLE kalender_eintraege ADD COLUMN IF NOT EXISTS kunden_id uuid REFERENCES kunden(id) ON DELETE CASCADE;
ALTER TABLE kalender_eintraege ADD COLUMN IF NOT EXISTS lead_id uuid REFERENCES leads(id) ON DELETE CASCADE;
ALTER TABLE kalender_eintraege ADD COLUMN IF NOT EXISTS teilnehmer_email text;
ALTER TABLE kalender_eintraege ADD COLUMN IF NOT EXISTS einladung_gesendet_am timestamptz;
ALTER TABLE kalender_eintraege ADD COLUMN IF NOT EXISTS sequenz integer NOT NULL DEFAULT 0;
ALTER TABLE kalender_eintraege ADD COLUMN IF NOT EXISTS erinnerung_min integer CHECK (erinnerung_min BETWEEN 5 AND 10080);
CREATE INDEX IF NOT EXISTS kalender_eintraege_serie_ix ON kalender_eintraege (start) WHERE wiederholung IS NOT NULL;
CREATE INDEX IF NOT EXISTS kalender_eintraege_kunde_ix ON kalender_eintraege (kunden_id) WHERE kunden_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS kalender_eintraege_lead_ix ON kalender_eintraege (lead_id) WHERE lead_id IS NOT NULL;
COMMIT;
