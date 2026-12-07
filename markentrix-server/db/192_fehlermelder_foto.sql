-- Fehlermelder: optionales Foto/Screenshot zur Meldung (JPEG, wird beim Erledigen gelöscht)
ALTER TABLE hilfe_rueckmeldungen ADD COLUMN IF NOT EXISTS foto bytea;
