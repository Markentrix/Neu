-- Reaktionszeiten: Alarm nur einmal je Ticket
BEGIN;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS sla_gemeldet_am timestamptz;
COMMIT;
