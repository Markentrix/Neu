-- 168 Postfach-Anbindung (nur lesend): eingegangene Mails von Kunden/Leads in der Akte, Rückläufer automatisch markieren.
BEGIN;
CREATE TABLE IF NOT EXISTS postfach_eingang (
  id          bigserial PRIMARY KEY,
  zeit        timestamptz NOT NULL DEFAULT now(),
  message_id  text NOT NULL UNIQUE,
  absender    text NOT NULL,
  betreff     text,
  vorschau    text,
  art         text NOT NULL DEFAULT 'eingang' CHECK (art IN ('eingang','rueckblaeufer')),
  kunden_id   uuid REFERENCES kunden(id) ON DELETE CASCADE,
  lead_id     uuid REFERENCES leads(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS postfach_kunde_idx ON postfach_eingang (kunden_id, zeit DESC) WHERE kunden_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS postfach_lead_idx ON postfach_eingang (lead_id, zeit DESC) WHERE lead_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS postfach_offen_idx ON postfach_eingang (zeit DESC) WHERE kunden_id IS NULL AND lead_id IS NULL;
SELECT rls_intern('postfach_eingang');
COMMIT;
