-- Welcher Hintergrundjob hat die Mail von allein verschickt? (leer = von Hand ausgelöst). Grundlage für „Automatisch verschickt“ im Admin.
ALTER TABLE mail_verlauf ADD COLUMN IF NOT EXISTS quelle text;
CREATE INDEX IF NOT EXISTS mail_verlauf_quelle_idx ON mail_verlauf (zeit DESC) WHERE quelle IS NOT NULL;
