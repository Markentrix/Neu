-- Fehlermelder: Meldungen aus dem Portal (art 'fehler') mit den letzten Browser-Fehlern
ALTER TABLE hilfe_rueckmeldungen ADD COLUMN IF NOT EXISTS art text NOT NULL DEFAULT 'hilfe';
ALTER TABLE hilfe_rueckmeldungen ADD COLUMN IF NOT EXISTS fehler text;
