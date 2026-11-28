-- 166 Kontakte außerhalb des Portals festhalten (Telefon, WhatsApp, persönlich ...), damit die Kundenakte vollständig ist.
BEGIN;
CREATE TABLE IF NOT EXISTS kunden_kontakte (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id   uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  zeit        timestamptz NOT NULL DEFAULT now(),
  kanal       text NOT NULL CHECK (kanal IN ('telefon','whatsapp','sms','persoenlich','mail_extern','sonstiges')),
  richtung    text NOT NULL DEFAULT 'ausgehend' CHECK (richtung IN ('eingehend','ausgehend')),
  notiz       text NOT NULL CHECK (length(notiz) BETWEEN 1 AND 2000),
  von         text,
  aufgabe_id  uuid REFERENCES aufgaben(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS kontakte_kunde_idx ON kunden_kontakte (kunden_id, zeit DESC);
SELECT rls_intern('kunden_kontakte');
COMMIT;
