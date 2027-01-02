-- Ergänzung P1/P7: Shop-Belege bleiben beim Offboarding erhalten; Löschausnahme für Zugänge.
-- Aufbewahrungsfrist: NICHT vorgegeben. Ein Volladmin trägt sie erst ein, wenn sie fachlich geklärt ist (Steuerberatung/Anwalt).
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS aufbewahrung_bis date;
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS aufbewahrung_grund text;
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS aufbewahrung_von text;
ALTER TABLE kunden_zugaenge ADD COLUMN IF NOT EXISTS loeschausnahme_grund text;
ALTER TABLE kunden_zugaenge ADD COLUMN IF NOT EXISTS loeschausnahme_von text;
ALTER TABLE kunden_zugaenge ADD COLUMN IF NOT EXISTS loeschausnahme_am timestamptz;
