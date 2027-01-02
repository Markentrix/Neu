-- Q3/Q4: Abrechnungsfälle, die eine nachvollziehbare Entscheidung brauchen, bevor eine Rechnung ausgestellt wird.
--  nachberechnung: Leistungszeitraum liegt schon in der Vergangenheit; ein historischer Vertragsstand ist nicht gespeichert.
--  planende:       Leistung endet, der Plan hat feste Positionen und wird nicht automatisch angepasst.
CREATE TABLE IF NOT EXISTS abrechnung_klaerungen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  plan_id uuid NOT NULL REFERENCES abrechnungsplaene(id) ON DELETE CASCADE,
  art text NOT NULL CHECK (art IN ('nachberechnung','planende')),
  periode_start date,
  buchung_id uuid REFERENCES buchungen(id) ON DELETE SET NULL,
  wirksam_ab date,
  grund text NOT NULL,
  zustaendig text,
  frist date,
  plan_stand text,
  status text NOT NULL DEFAULT 'offen' CHECK (status IN ('offen','geklaert')),
  entscheidung text CHECK (entscheidung IN ('nachberechnet','uebersprungen','angepasst','beendet','unveraendert')),
  begruendung text,
  geklaert_von text, geklaert_am timestamptz,
  erstellt_am timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS abrechnung_klaerungen_eindeutig ON abrechnung_klaerungen
  (plan_id, art, coalesce(periode_start, '0001-01-01'::date), coalesce(buchung_id, '00000000-0000-0000-0000-000000000000'::uuid));
CREATE INDEX IF NOT EXISTS abrechnung_klaerungen_kunde ON abrechnung_klaerungen (kunden_id, status);
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename = 'abrechnung_klaerungen' AND policyname = 'intern') THEN PERFORM rls_intern('abrechnung_klaerungen'); END IF;
END $$;
