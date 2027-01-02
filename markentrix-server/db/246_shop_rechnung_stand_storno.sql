-- Nachprüfung 2, Befund 5: Shop-Rechnung: vollständiger Ausstellungsstand (Version 2) und Stornobeleg.
-- Die Rechnung selbst wird nie überschrieben; der Stornobeleg ist ein eigener Beleg mit eigener Nummer zur Rechnung.
-- Bestehende Rechnungen ohne Version-2-Stand bleiben unverändert und werden als "Altbestand" gekennzeichnet (kein Nachrekonstruieren).
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS storno_nr integer;
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS storno_nummer text;
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS storno_am date;
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS storno_stand jsonb;
CREATE UNIQUE INDEX IF NOT EXISTS shop_bestellungen_storno ON shop_bestellungen (kunden_id, storno_nummer) WHERE storno_nummer IS NOT NULL;
