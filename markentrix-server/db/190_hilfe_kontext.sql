-- Hilfe-Rückmeldung mit Kontext: auf welcher Seite und mit welchem Gerät das Problem auftrat
ALTER TABLE hilfe_rueckmeldungen ADD COLUMN IF NOT EXISTS seite text;
ALTER TABLE hilfe_rueckmeldungen ADD COLUMN IF NOT EXISTS geraet text;
