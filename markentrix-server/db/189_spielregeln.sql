-- Einarbeitung: Spielregeln gelesen, Übungsmodus gemacht
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS spielregeln_gelesen_am timestamptz;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS uebung_am timestamptz;
