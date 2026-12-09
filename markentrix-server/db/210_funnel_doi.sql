-- Double-Opt-In für Funnel-Mails: Ergebnis-Mail mit PDF und Nachfass-Mails gehen erst nach Klick auf den Bestätigungslink raus.
ALTER TABLE leads ADD COLUMN IF NOT EXISTS doi_token text;
ALTER TABLE leads ADD COLUMN IF NOT EXISTS doi_gesendet_am timestamptz;
ALTER TABLE leads ADD COLUMN IF NOT EXISTS doi_bestaetigt_am timestamptz;
ALTER TABLE leads ADD COLUMN IF NOT EXISTS doi_nachweis text;
CREATE INDEX IF NOT EXISTS leads_doi_token ON leads (doi_token) WHERE doi_token IS NOT NULL;
