-- Vertriebler tragen ihre Bankverbindung für die Provision selbst im Portal ein (IBAN verschlüsselt) und können den Handelsvertretervertrag anfordern.
BEGIN;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS iban_enc text;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS iban_ende text;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS kontoinhaber text;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS iban_am timestamptz;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS vertrag_angefordert_am timestamptz;
COMMIT;
