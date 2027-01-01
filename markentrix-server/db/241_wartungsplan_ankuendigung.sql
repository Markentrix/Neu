-- E05: feste Positionen in Abrechnungsplänen werden in der Preisankündigung je Kunde festgehalten
ALTER TABLE preisaenderung_kunden ADD COLUMN IF NOT EXISTS plan_stand jsonb;
