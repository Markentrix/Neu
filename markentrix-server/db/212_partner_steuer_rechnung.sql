-- Vertriebler als selbständige Handelsvertreter: Steuer-/Gewerbedaten und eingereichte Rechnungen zu den freigegebenen Provisionsabrechnungen.
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS anschrift text CHECK (anschrift IS NULL OR length(anschrift) <= 300);
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS steuer_nr text CHECK (steuer_nr IS NULL OR length(steuer_nr) <= 40);
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS ust_id text CHECK (ust_id IS NULL OR length(ust_id) <= 20);
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS kleinunternehmer boolean;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS gewerbe_angemeldet boolean;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS steuerdaten_am timestamptz;

CREATE TABLE IF NOT EXISTS partner_rechnungen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  vertriebspartner_id uuid NOT NULL REFERENCES vertriebspartner(id) ON DELETE CASCADE,
  monat date NOT NULL,
  nummer text NOT NULL CHECK (length(nummer) BETWEEN 1 AND 60),
  betrag_cent bigint NOT NULL CHECK (betrag_cent >= 0),
  datei bytea NOT NULL,
  datei_name text NOT NULL,
  status text NOT NULL DEFAULT 'eingereicht' CHECK (status IN ('eingereicht','geprueft','abgelehnt','bezahlt')),
  grund text CHECK (grund IS NULL OR length(grund) <= 500),
  eingereicht_am timestamptz NOT NULL DEFAULT now(),
  geprueft_am timestamptz,
  bezahlt_am timestamptz,
  UNIQUE (vertriebspartner_id, monat, nummer)
);
CREATE INDEX IF NOT EXISTS partner_rechnungen_idx ON partner_rechnungen (vertriebspartner_id, monat DESC);
SELECT rls_intern('partner_rechnungen');
