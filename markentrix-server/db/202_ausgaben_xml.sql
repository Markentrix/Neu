-- Eingangsrechnungen als XML (XRechnung) aufbewahren
BEGIN;
ALTER TABLE ausgaben_dateien DROP CONSTRAINT IF EXISTS ausgaben_dateien_typ_check;
ALTER TABLE ausgaben_dateien ADD CONSTRAINT ausgaben_dateien_typ_check CHECK (typ IN ('image/jpeg','image/png','image/webp','application/pdf','application/xml'));
COMMIT;
