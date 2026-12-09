-- Rabattcodes im Online-Shop: Aktionscodes, die der Betrieb selbst anlegt (Prozent oder fester Betrag auf den Warenwert).
CREATE TABLE IF NOT EXISTS shop_rabattcodes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  code text NOT NULL CHECK (code ~ '^[A-Za-z0-9ÄÖÜäöüß][A-Za-z0-9ÄÖÜäöüß _.\-/]{2,39}$'),
  art text NOT NULL CHECK (art IN ('prozent','betrag')),
  wert integer NOT NULL CHECK (wert >= 1),                                   -- Prozent (1 bis 100) oder Cent
  gueltig_von date,
  gueltig_bis date,
  mindest_cent integer NOT NULL DEFAULT 0 CHECK (mindest_cent BETWEEN 0 AND 10000000),
  max_einloesungen integer CHECK (max_einloesungen IS NULL OR max_einloesungen >= 1),
  eingeloest integer NOT NULL DEFAULT 0 CHECK (eingeloest >= 0),
  aktiv boolean NOT NULL DEFAULT true,
  notiz text NOT NULL DEFAULT '' CHECK (length(notiz) <= 200),
  erstellt_am timestamptz NOT NULL DEFAULT now(),
  CHECK (art <> 'prozent' OR wert <= 100),
  CHECK (gueltig_von IS NULL OR gueltig_bis IS NULL OR gueltig_von <= gueltig_bis)
);
CREATE UNIQUE INDEX IF NOT EXISTS shop_rabattcodes_code ON shop_rabattcodes (kunden_id, lower(code));
SELECT rls_kunde('shop_rabattcodes', true);

ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS rabatt_id uuid REFERENCES shop_rabattcodes(id) ON DELETE SET NULL;
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS rabatt_code text;
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS rabatt_cent integer NOT NULL DEFAULT 0 CHECK (rabatt_cent >= 0);
