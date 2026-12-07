-- Fragebogen Version 2: Neigung (Entweder-oder), Wunsch, Sicherheit und Begründung des Vorschlags. Alte Ergebnisse bleiben Version 1.
ALTER TABLE vertrieb_eignung ADD COLUMN IF NOT EXISTS version int NOT NULL DEFAULT 1;
ALTER TABLE vertrieb_eignung ADD COLUMN IF NOT EXISTS neigung_setter int;
ALTER TABLE vertrieb_eignung ADD COLUMN IF NOT EXISTS neigung_closer int;
ALTER TABLE vertrieb_eignung ADD COLUMN IF NOT EXISTS wunsch text;
ALTER TABLE vertrieb_eignung ADD COLUMN IF NOT EXISTS sicherheit text;
ALTER TABLE vertrieb_eignung ADD COLUMN IF NOT EXISTS begruendung text;
