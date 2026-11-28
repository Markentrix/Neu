-- 165 Zeiterfassung je Kunde (für Aufwand und Rentabilität).
BEGIN;
CREATE TABLE IF NOT EXISTS zeiteintraege (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id   uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  datum       date NOT NULL,
  minuten     int NOT NULL CHECK (minuten BETWEEN 1 AND 1440),
  taetigkeit  text,
  art         text NOT NULL DEFAULT 'sonstiges' CHECK (art IN ('beratung','einrichtung','support','website','marketing','verwaltung','sonstiges')),
  von         text,
  erstellt_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS zeit_kunde_idx ON zeiteintraege (kunden_id, datum DESC);
SELECT rls_intern('zeiteintraege');
COMMIT;
