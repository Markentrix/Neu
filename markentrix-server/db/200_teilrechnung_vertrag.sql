-- Anzahlungs-/Teil-/Schlussrechnung, Teilzahlungen, Vertragslaufzeit und Preisänderung am Wartungsplan. Alles ohne Wirkung, solange nichts angelegt wird.
BEGIN;
ALTER TABLE belege ADD COLUMN IF NOT EXISTS rechnungsart text NOT NULL DEFAULT 'rechnung';
ALTER TABLE belege DROP CONSTRAINT IF EXISTS belege_rechnungsart_check;
ALTER TABLE belege ADD CONSTRAINT belege_rechnungsart_check CHECK (rechnungsart IN ('rechnung','anzahlung','teil','schluss'));
CREATE INDEX IF NOT EXISTS belege_angebot_idx ON belege (angebot_id) WHERE angebot_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS beleg_zahlungen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  beleg_id uuid NOT NULL REFERENCES belege(id) ON DELETE CASCADE,
  kunden_id uuid REFERENCES kunden(id),
  betrag_cent bigint NOT NULL CHECK (betrag_cent > 0),
  datum date NOT NULL DEFAULT current_date,
  quelle text NOT NULL DEFAULT 'manuell',
  notiz text NOT NULL DEFAULT '',
  erstellt_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS beleg_zahlungen_beleg_idx ON beleg_zahlungen (beleg_id, datum);
SELECT rls_intern('beleg_zahlungen');

ALTER TABLE abrechnungsplaene ADD COLUMN IF NOT EXISTS vertrag_beginn date;
ALTER TABLE abrechnungsplaene ADD COLUMN IF NOT EXISTS laufzeit_monate int CHECK (laufzeit_monate BETWEEN 1 AND 60);
ALTER TABLE abrechnungsplaene ADD COLUMN IF NOT EXISTS verlaengerung boolean NOT NULL DEFAULT false;
ALTER TABLE abrechnungsplaene ADD COLUMN IF NOT EXISTS ende_erinnert_am date;
ALTER TABLE abrechnungsplaene ADD COLUMN IF NOT EXISTS preis_ab date;
ALTER TABLE abrechnungsplaene ADD COLUMN IF NOT EXISTS preis_prozent numeric(5,2) CHECK (preis_prozent BETWEEN -50 AND 50);
ALTER TABLE abrechnungsplaene ADD COLUMN IF NOT EXISTS preis_freigegeben_am timestamptz;
ALTER TABLE abrechnungsplaene ADD COLUMN IF NOT EXISTS preis_freigegeben_von text;
COMMIT;
