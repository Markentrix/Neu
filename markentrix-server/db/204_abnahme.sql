-- Go-live-Checkliste und Abnahmeprotokoll: Das Team hakt Punkte ab, der Kunde bestätigt die Abnahme im Portal (mit Name, Zeit und IP).
BEGIN;
CREATE TABLE IF NOT EXISTS abnahmen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  beleg_id uuid REFERENCES belege(id) ON DELETE SET NULL,           -- das angenommene Angebot, falls bekannt
  titel text NOT NULL CHECK (length(titel) BETWEEN 1 AND 200),
  projektart text NOT NULL DEFAULT 'sonstiges' CHECK (projektart IN ('website','ki','sonstiges')),
  punkte jsonb NOT NULL DEFAULT '[]'::jsonb,                          -- [{text, status: offen|erledigt|entfaellt, notiz}]
  status text NOT NULL DEFAULT 'entwurf' CHECK (status IN ('entwurf','zur_abnahme','abgenommen','mit_maengeln')),
  zur_abnahme_am timestamptz,
  abgenommen_am timestamptz,
  abgenommen_von text,
  abgenommen_ip text,
  maengel text,
  erstellt_von text,
  erstellt_am timestamptz NOT NULL DEFAULT now(),
  geaendert_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS abnahmen_kunde_idx ON abnahmen (kunden_id, erstellt_am DESC);
SELECT rls_kunde('abnahmen', false);
COMMIT;
