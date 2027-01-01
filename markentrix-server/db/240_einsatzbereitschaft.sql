-- 240 Einsatzbereitschaft (E01–E13): Bindung von Freigaben an die konkrete Leistung (E03).
ALTER TABLE kundenfreigaben ADD COLUMN IF NOT EXISTS buchung_id uuid REFERENCES buchungen(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS kundenfreigaben_buchung ON kundenfreigaben (buchung_id) WHERE buchung_id IS NOT NULL;

-- E02/E10: Vorgangskennungen gegen Doppelverarbeitung bei Wiederholung (verlorene Antwort, erneutes Senden aus der Warteschlange).
CREATE TABLE IF NOT EXISTS vorgangskennungen (
  kennung     text NOT NULL,
  benutzer_id uuid NOT NULL,
  pfad        text NOT NULL,
  antwort     jsonb,
  erstellt_am timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (benutzer_id, kennung)
);
SELECT rls_intern('vorgangskennungen');
