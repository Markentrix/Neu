-- 227 Freigegebene Provisionsabrechnung = unveränderlicher Stand (Audit F11): Positionen werden bei der Freigabe festgehalten.
ALTER TABLE abrechnung_freigaben ADD COLUMN IF NOT EXISTS stand jsonb;
ALTER TABLE abrechnung_freigaben ADD COLUMN IF NOT EXISTS version integer NOT NULL DEFAULT 1;
