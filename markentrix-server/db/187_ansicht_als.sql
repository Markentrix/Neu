-- „Ansicht als“: Admin sieht das Portal wie ein Kunde oder Vertriebler (nur lesen, 30 Minuten). Die Sitzung merkt sich den Admin.
ALTER TABLE sitzungen ADD COLUMN IF NOT EXISTS ansicht_von uuid REFERENCES benutzer(id) ON DELETE CASCADE;
