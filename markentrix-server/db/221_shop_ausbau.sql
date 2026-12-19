-- Online-Shop Ausbau: Varianten (eigener Preis und Bestand), Aktionspreis mit Enddatum, Auto-Storno unbezahlter Bestellungen,
-- Bestandswarnung, Rechnung durch den Betrieb. Alles standardmäßig aus bzw. leer.
CREATE TABLE IF NOT EXISTS shop_varianten (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  produkt_id uuid NOT NULL REFERENCES shop_produkte(id) ON DELETE CASCADE,
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 60),
  preis_cent integer CHECK (preis_cent IS NULL OR preis_cent BETWEEN 0 AND 10000000),     -- NULL = Preis des Artikels
  bestand integer CHECK (bestand IS NULL OR bestand BETWEEN 0 AND 1000000),               -- NULL = unbegrenzt
  sort integer NOT NULL DEFAULT 100,
  UNIQUE (produkt_id, name)
);
CREATE INDEX IF NOT EXISTS shop_varianten_idx ON shop_varianten (produkt_id, sort);
SELECT rls_kunde('shop_varianten', true);

ALTER TABLE shop_produkte ADD COLUMN IF NOT EXISTS aktion_preis_cent integer CHECK (aktion_preis_cent IS NULL OR aktion_preis_cent BETWEEN 0 AND 10000000);
ALTER TABLE shop_produkte ADD COLUMN IF NOT EXISTS aktion_vorher_cent integer CHECK (aktion_vorher_cent IS NULL OR aktion_vorher_cent BETWEEN 0 AND 10000000);  -- niedrigster Preis der letzten 30 Tage (vom Betrieb eingetragen)
ALTER TABLE shop_produkte ADD COLUMN IF NOT EXISTS aktion_bis date;

ALTER TABLE shop_positionen ADD COLUMN IF NOT EXISTS variante_id uuid;
ALTER TABLE shop_positionen ADD COLUMN IF NOT EXISTS variante_name text;

ALTER TABLE shop_einstellungen ADD COLUMN IF NOT EXISTS autostorno_tage integer CHECK (autostorno_tage IS NULL OR autostorno_tage BETWEEN 1 AND 60);   -- NULL = aus
ALTER TABLE shop_einstellungen ADD COLUMN IF NOT EXISTS bestand_warnung integer CHECK (bestand_warnung IS NULL OR bestand_warnung BETWEEN 0 AND 1000);   -- NULL = aus
ALTER TABLE shop_einstellungen ADD COLUMN IF NOT EXISTS re_aktiv boolean NOT NULL DEFAULT false;
ALTER TABLE shop_einstellungen ADD COLUMN IF NOT EXISTS re_praefix text NOT NULL DEFAULT 'RE' CHECK (re_praefix ~ '^[A-Z0-9]{1,6}$');
ALTER TABLE shop_einstellungen ADD COLUMN IF NOT EXISTS re_steuernr text NOT NULL DEFAULT '' CHECK (length(re_steuernr) <= 40);
ALTER TABLE shop_einstellungen ADD COLUMN IF NOT EXISTS re_ustid text NOT NULL DEFAULT '' CHECK (length(re_ustid) <= 20);
ALTER TABLE shop_einstellungen ADD COLUMN IF NOT EXISTS re_kleinunternehmer boolean NOT NULL DEFAULT true;
ALTER TABLE shop_einstellungen ADD COLUMN IF NOT EXISTS re_mwst integer NOT NULL DEFAULT 19 CHECK (re_mwst IN (0, 7, 19));
ALTER TABLE shop_einstellungen ADD COLUMN IF NOT EXISTS re_zahlungsziel_tage integer NOT NULL DEFAULT 14 CHECK (re_zahlungsziel_tage BETWEEN 0 AND 90);
ALTER TABLE shop_einstellungen ADD COLUMN IF NOT EXISTS re_bank text NOT NULL DEFAULT '' CHECK (length(re_bank) <= 300);
ALTER TABLE shop_einstellungen ADD COLUMN IF NOT EXISTS re_fusszeile text NOT NULL DEFAULT '' CHECK (length(re_fusszeile) <= 400);

ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS rechnung_nr integer;
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS rechnung_nummer text;
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS rechnung_am date;
CREATE UNIQUE INDEX IF NOT EXISTS shop_bestellungen_rechnung ON shop_bestellungen (kunden_id, rechnung_nummer) WHERE rechnung_nummer IS NOT NULL;
