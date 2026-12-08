-- Datenpannen-Register (Art. 33 Abs. 5 DSGVO: jede Verletzung dokumentieren). Einträge werden nie gelöscht und nach dem Abschluss nicht mehr geändert.
BEGIN;
CREATE TABLE IF NOT EXISTS datenpannen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  bezeichnung text NOT NULL CHECK (length(bezeichnung) BETWEEN 3 AND 200),
  beschreibung text NOT NULL DEFAULT '',
  bekannt_seit timestamptz NOT NULL,
  rolle text NOT NULL DEFAULT 'auftragsverarbeiter' CHECK (rolle IN ('auftragsverarbeiter','verantwortlicher')),
  daten_arten text NOT NULL DEFAULT '',
  kunden jsonb NOT NULL DEFAULT '[]'::jsonb,
  personen_ca int CHECK (personen_ca IS NULL OR personen_ca >= 0),
  risiko text CHECK (risiko IS NULL OR risiko IN ('gering','mittel','hoch')),
  massnahmen text NOT NULL DEFAULT '',
  behoerde_gemeldet_am timestamptz,
  kunden_informiert_am timestamptz,
  keine_meldung_begruendung text,
  abgeschlossen_am timestamptz,
  bald_gemeldet_am timestamptz,
  ueberfaellig_gemeldet_am timestamptz,
  erstellt_von uuid REFERENCES benutzer(id) ON DELETE SET NULL,
  erstellt_am timestamptz NOT NULL DEFAULT now(),
  geaendert_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS datenpannen_offen_idx ON datenpannen (bekannt_seit) WHERE abgeschlossen_am IS NULL;
SELECT rls_intern('datenpannen');
COMMIT;
