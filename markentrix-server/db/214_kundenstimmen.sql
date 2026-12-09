-- Kundenstimmen: gute Umfrage-Rückmeldungen, die der Kunde ausdrücklich zur Veröffentlichung freigibt. Standard aus (Einstellung „kundenstimmen“, aktiv).
BEGIN;
CREATE TABLE IF NOT EXISTS kundenstimmen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  umfrage_id uuid REFERENCES kunden_umfragen(id) ON DELETE SET NULL,
  text text,
  anzeige text NOT NULL DEFAULT 'firma' CHECK (anzeige IN ('name_firma','firma','anonym')),
  status text NOT NULL DEFAULT 'zugestimmt' CHECK (status IN ('zugestimmt','veroeffentlicht','abgelehnt','widerrufen')),
  einwilligung_am timestamptz NOT NULL DEFAULT now(),
  einwilligung_text text NOT NULL,
  einwilligung_ip text,
  einwilligung_von text,
  entschieden_am timestamptz,
  entschieden_von text,
  widerrufen_am timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS kundenstimmen_umfrage_uni ON kundenstimmen (umfrage_id) WHERE umfrage_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS kundenstimmen_kunde_idx ON kundenstimmen (kunden_id, einwilligung_am DESC);
SELECT rls_intern('kundenstimmen');
COMMIT;
