-- 167 Provisionsabrechnungen: der Vertriebler sieht die PDF erst, wenn der Admin den Monat freigegeben hat.
BEGIN;
CREATE TABLE IF NOT EXISTS abrechnung_freigaben (
  id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  vertriebspartner_id uuid NOT NULL REFERENCES vertriebspartner(id) ON DELETE CASCADE,
  monat              date NOT NULL,
  summe_cent         integer NOT NULL,
  freigegeben_am     timestamptz NOT NULL DEFAULT now(),
  freigegeben_von    text,
  UNIQUE (vertriebspartner_id, monat)
);
SELECT rls_intern('abrechnung_freigaben');
COMMIT;
