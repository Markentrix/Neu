-- Gutscheine können jetzt auch von Hand im Portal angelegt werden (Kauf per Mail, Telefon, im Laden).
ALTER TABLE website_gutscheine ADD COLUMN IF NOT EXISTS herkunft text NOT NULL DEFAULT 'website' CHECK (herkunft IN ('website','manuell'));
