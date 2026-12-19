-- Online-Shop: Bestand und eigene Lieferzeit je Artikel.
-- bestand NULL = unbegrenzt (wie bisher); 0 = ausverkauft; Bestellungen zählen herunter, Storno bucht zurück.
ALTER TABLE shop_produkte ADD COLUMN IF NOT EXISTS bestand integer CHECK (bestand IS NULL OR bestand BETWEEN 0 AND 1000000);
ALTER TABLE shop_produkte ADD COLUMN IF NOT EXISTS lieferzeit text NOT NULL DEFAULT '' CHECK (length(lieferzeit) <= 120);
