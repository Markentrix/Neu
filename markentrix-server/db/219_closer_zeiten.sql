-- Closer: eigene Sperrzeiten (z. B. Mittagspause, fester Wochentag) und Verschieben durch den Kunden
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS sperrzeiten jsonb NOT NULL DEFAULT '[]'::jsonb;
ALTER TABLE gespraechstermine ADD COLUMN IF NOT EXISTS verschoben_am timestamptz;
