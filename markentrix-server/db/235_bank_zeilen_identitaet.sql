-- 235 N09: Bankzeilen mit belastbarer Identität. bank_id = Transaktions-/Buchungsreferenz der Bank (wenn die CSV sie enthält), gegenkonto = IBAN/Konto der Gegenseite,
-- datei_hash = Fingerabdruck der importierten Datei (gleiche Datei erneut = „bereits gebucht“, andere Datei mit gleicher Zeile = „zu klären“).
ALTER TABLE bank_zeilen ADD COLUMN IF NOT EXISTS bank_id text;
ALTER TABLE bank_zeilen ADD COLUMN IF NOT EXISTS gegenkonto text;
ALTER TABLE bank_zeilen ADD COLUMN IF NOT EXISTS datei_hash text;
ALTER TABLE bank_zeilen ADD COLUMN IF NOT EXISTS datum date;
ALTER TABLE bank_zeilen ADD COLUMN IF NOT EXISTS text_auszug text;
CREATE UNIQUE INDEX IF NOT EXISTS bank_zeilen_bank_id ON bank_zeilen (bank_id) WHERE bank_id IS NOT NULL;
