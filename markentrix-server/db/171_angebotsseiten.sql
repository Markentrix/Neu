-- Angebote nach Muster (drei Seiten): strukturierte Inhalte je Angebot, AGB-Stand zum Versandzeitpunkt.
BEGIN;
ALTER TABLE belege ADD COLUMN IF NOT EXISTS angebot_inhalt jsonb;
ALTER TABLE belege ADD COLUMN IF NOT EXISTS agb_version text;
ALTER TABLE belege ADD COLUMN IF NOT EXISTS agb_sha256 text;
COMMIT;
