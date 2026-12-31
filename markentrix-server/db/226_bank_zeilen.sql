-- Bereits verbuchte Kontoauszugszeilen: ein erneuter Import derselben Datei bucht keine Teilzahlung doppelt.
-- schluessel = Prüfsumme aus Datum, Betrag, Text plus laufender Nummer gleicher Zeilen innerhalb einer Datei (zwei echte gleiche Zahlungen bleiben unterscheidbar).
CREATE TABLE IF NOT EXISTS bank_zeilen (
  schluessel text PRIMARY KEY,
  beleg_id uuid REFERENCES belege(id) ON DELETE SET NULL,
  betrag_cent bigint NOT NULL,
  gebucht_am timestamptz NOT NULL DEFAULT now()
);
SELECT rls_intern('bank_zeilen');
