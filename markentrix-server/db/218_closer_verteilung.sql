-- 218 Closer-Neuverteilung: Abwesenheit, Wechsel-Protokoll (wer hat abgelehnt oder nicht reagiert), Meldung 10 Minuten vor dem Gespräch.
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS abwesend_von date;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS abwesend_bis date;
ALTER TABLE gespraechstermine ADD COLUMN IF NOT EXISTS erinnert_10 boolean NOT NULL DEFAULT false;
UPDATE gespraechstermine SET erinnert_10 = true WHERE start < now() + interval '1 hour';
CREATE TABLE IF NOT EXISTS closer_wechsel (
  id bigserial PRIMARY KEY,
  lead_id uuid NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
  von_closer uuid REFERENCES vertriebspartner(id) ON DELETE SET NULL,
  art text NOT NULL CHECK (art IN ('abgelehnt','keine_reaktion','abwesend')),
  grund text,
  erstellt_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS closer_wechsel_lead_idx ON closer_wechsel (lead_id);
SELECT rls_intern('closer_wechsel');
