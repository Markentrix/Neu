-- 172 Mail-Freigabe: Mails, die das Portal von allein an Kunden oder Leads schicken würde (Erinnerungen, Nachfassen, Mahnungen, Berichte),
-- warten hier auf deine Freigabe. Volle Automatik ist eine Einstellung und ab Werk aus.
BEGIN;
CREATE TABLE IF NOT EXISTS mail_ausgang (
  id            bigserial PRIMARY KEY,
  erstellt_am   timestamptz NOT NULL DEFAULT now(),
  status        text NOT NULL DEFAULT 'wartet' CHECK (status IN ('wartet','gesendet','verworfen')),
  an            text NOT NULL,
  betreff       text NOT NULL,
  text          text NOT NULL,
  anhang_name   text,
  anhang_typ    text,
  anhang        bytea,
  html          text,
  logo          bytea,
  vorlage       jsonb,
  reply_to      text,
  von_name      text,
  art           text NOT NULL DEFAULT 'system',
  quelle        text,
  kunden_id     uuid REFERENCES kunden(id) ON DELETE CASCADE,
  lead_id       uuid REFERENCES leads(id) ON DELETE CASCADE,
  entschieden_am  timestamptz,
  entschieden_von text,
  fehler        text
);
CREATE INDEX IF NOT EXISTS mail_ausgang_status_idx ON mail_ausgang (status, erstellt_am DESC);
CREATE INDEX IF NOT EXISTS mail_ausgang_kunde_idx ON mail_ausgang (kunden_id, erstellt_am DESC) WHERE kunden_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS mail_ausgang_lead_idx ON mail_ausgang (lead_id, erstellt_am DESC) WHERE lead_id IS NOT NULL;
SELECT rls_intern('mail_ausgang');
COMMIT;
