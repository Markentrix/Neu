-- 178 Zusammenfassung Erstgespräch: Entwurf und gesendete Fassungen je Lead (mit PDF-Kopie des Versands).
CREATE TABLE IF NOT EXISTS lead_zusammenfassungen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  lead_id uuid NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
  status text NOT NULL DEFAULT 'entwurf' CHECK (status IN ('entwurf','gesendet')),
  inhalt jsonb NOT NULL DEFAULT '{}'::jsonb,
  pdf bytea,
  erstellt_am timestamptz NOT NULL DEFAULT now(),
  geaendert_am timestamptz NOT NULL DEFAULT now(),
  gesendet_am timestamptz,
  gesendet_an text,
  gesendet_von text
);
CREATE UNIQUE INDEX IF NOT EXISTS lead_zusammenfassungen_entwurf_uq ON lead_zusammenfassungen (lead_id) WHERE status = 'entwurf';
CREATE INDEX IF NOT EXISTS lead_zusammenfassungen_lead_idx ON lead_zusammenfassungen (lead_id, erstellt_am DESC);
SELECT rls_intern('lead_zusammenfassungen');
