-- Mittelstand-Merkmale je Lead (alle optional, leer = nicht bekannt). Bestehende Leads bleiben unverändert.
ALTER TABLE leads ADD COLUMN IF NOT EXISTS rechtsform text;
ALTER TABLE leads ADD COLUMN IF NOT EXISTS standorte int CHECK (standorte IS NULL OR standorte >= 0);
ALTER TABLE leads ADD COLUMN IF NOT EXISTS mitarbeiter int CHECK (mitarbeiter IS NULL OR mitarbeiter >= 0);
ALTER TABLE leads ADD COLUMN IF NOT EXISTS stellenanzeigen boolean;
ALTER TABLE leads ADD COLUMN IF NOT EXISTS groessenwert int CHECK (groessenwert IS NULL OR groessenwert BETWEEN 0 AND 14);
ALTER TABLE leads ADD COLUMN IF NOT EXISTS groessenklasse text;
ALTER TABLE leads ADD COLUMN IF NOT EXISTS google_bewertungen int CHECK (google_bewertungen IS NULL OR google_bewertungen >= 0);
CREATE INDEX IF NOT EXISTS leads_groessenklasse_idx ON leads (groessenklasse) WHERE groessenklasse IS NOT NULL;
