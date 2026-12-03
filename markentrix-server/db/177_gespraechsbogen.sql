-- 177 Gesprächsbogen: sechs feste Fragen je Lead (Antworten, Nachfragen, Zahlen A/q/W/r, Kanal) für das Erst- und Zweitgespräch.
CREATE TABLE IF NOT EXISTS lead_gespraechsbogen (
  lead_id uuid PRIMARY KEY REFERENCES leads(id) ON DELETE CASCADE,
  antworten jsonb NOT NULL DEFAULT '{}'::jsonb,
  geaendert_am timestamptz NOT NULL DEFAULT now(),
  geaendert_von text
);
SELECT rls_intern('lead_gespraechsbogen');
