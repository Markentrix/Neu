-- 240 Einsatzbereitschaft (E01–E13): Bindung von Freigaben an die konkrete Leistung (E03).
ALTER TABLE kundenfreigaben ADD COLUMN IF NOT EXISTS buchung_id uuid REFERENCES buchungen(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS kundenfreigaben_buchung ON kundenfreigaben (buchung_id) WHERE buchung_id IS NOT NULL;
