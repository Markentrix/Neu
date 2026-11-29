-- 169 Digitale Unterschrift per Link: einfache elektronische Signatur mit Einmalcode, Nachweis und optionaler Gegenzeichnung.
BEGIN;
CREATE TABLE IF NOT EXISTS signaturen (
  id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  art                text NOT NULL CHECK (art IN ('avv','handelsvertreter')),
  ref_id             uuid NOT NULL,                      -- avv.id bzw. vertragsdokumente.id
  kunden_id          uuid REFERENCES kunden(id) ON DELETE CASCADE,
  partner_id         uuid REFERENCES vertriebspartner(id) ON DELETE CASCADE,
  token_hash         text NOT NULL UNIQUE,
  empfaenger_name    text,
  empfaenger_email   text NOT NULL,
  dokument           bytea NOT NULL,                     -- so versendet
  dokument_hash      text NOT NULL,
  status             text NOT NULL DEFAULT 'gesendet' CHECK (status IN ('gesendet','geoeffnet','unterschrieben','abgeschlossen','abgelaufen','widerrufen')),
  gegenzeichnung     boolean NOT NULL DEFAULT false,     -- Admin muss nach der Unterschrift noch gegenzeichnen
  gesendet_am        timestamptz NOT NULL DEFAULT now(),
  gesendet_von       text,
  laeuft_ab_am       timestamptz NOT NULL,
  geoeffnet_am       timestamptz,
  code_hash          text,
  code_gueltig_bis   timestamptz,
  code_versuche      integer NOT NULL DEFAULT 0,
  code_anforderungen integer NOT NULL DEFAULT 0,
  code_geprueft_am   timestamptz,
  unterschrieben_am  timestamptz,
  unterschrift_name  text,
  unterschrift_ort   text,
  unterschrift_bild  bytea,
  ip                 text,
  geraet             text,
  gegengezeichnet_am timestamptz,
  gegengezeichnet_von text,
  fertig             bytea,
  fertig_hash        text,
  erinnerungen       integer NOT NULL DEFAULT 0,
  erinnert_am        timestamptz
);
CREATE INDEX IF NOT EXISTS signaturen_kunde_idx ON signaturen (kunden_id, gesendet_am DESC) WHERE kunden_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS signaturen_partner_idx ON signaturen (partner_id, gesendet_am DESC) WHERE partner_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS signaturen_offen_idx ON signaturen (laeuft_ab_am) WHERE status IN ('gesendet','geoeffnet');
SELECT rls_intern('signaturen');
COMMIT;
