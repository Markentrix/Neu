-- Erinnerungs-Automatik für Vertriebler im Start: zuletzt erreichte Stufe (0 = keine, Länge+1 = Admin informiert)
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS erinnert_stufe int NOT NULL DEFAULT 0;
