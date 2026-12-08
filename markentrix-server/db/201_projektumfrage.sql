-- Zufriedenheitsumfrage nach dem Projektabschluss (Schlussrechnung). Standardmäßig aus (Einstellung „umfrage“, projekt_aktiv).
BEGIN;
ALTER TABLE kunden_umfragen DROP CONSTRAINT IF EXISTS kunden_umfragen_art_check;
ALTER TABLE kunden_umfragen ADD CONSTRAINT kunden_umfragen_art_check CHECK (art IN ('start','quartal','projekt'));
ALTER TABLE kunden_umfragen ADD COLUMN IF NOT EXISTS beleg_id uuid REFERENCES belege(id) ON DELETE SET NULL;
CREATE UNIQUE INDEX IF NOT EXISTS kunden_umfragen_beleg_uni ON kunden_umfragen (beleg_id) WHERE beleg_id IS NOT NULL;
COMMIT;
