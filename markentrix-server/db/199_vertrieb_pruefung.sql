-- Einarbeitungs-Prüfung für Vertriebler: Wissenstest und Probeanruf mit Abnahme durch das Team (Funktion standardmäßig aus)
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS wissenstest_bestanden_am timestamptz;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS wissenstest_versuche int NOT NULL DEFAULT 0;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS wissenstest_beste_prozent int;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS probeanruf_abgenommen_am timestamptz;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS probeanruf_abgenommen_von text;
