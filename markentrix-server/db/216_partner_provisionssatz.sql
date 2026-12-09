-- Persönlicher Provisionssatz je Vertriebler (leer = Standardregel). Gilt für den Vertriebler am Kunden, nur für künftige Berechnungen.
BEGIN;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS provision_j1 numeric(5,2) CHECK (provision_j1 IS NULL OR (provision_j1 >= 0 AND provision_j1 <= 100));
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS provision_j2 numeric(5,2) CHECK (provision_j2 IS NULL OR (provision_j2 >= 0 AND provision_j2 <= 100));
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS provision_notiz text;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS provision_geaendert_am timestamptz;
COMMIT;
