-- 164 Ausgaben und Eingangsbelege: Lieferantenrechnungen erfassen (mit Beleg-Datei), Monatsergebnis, DATEV-Export.
BEGIN;
CREATE TABLE IF NOT EXISTS ausgaben (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  datum        date NOT NULL,
  lieferant    text NOT NULL CHECK (length(lieferant) BETWEEN 1 AND 200),
  bezeichnung  text,
  kategorie    text NOT NULL DEFAULT 'sonstiges' CHECK (kategorie IN ('software','hosting','werbung','material','fahrzeug','buero','beratung','telefon','sonstiges')),
  belegnummer  text,
  netto_cent   bigint NOT NULL CHECK (netto_cent >= 0),
  ust_satz     numeric(5,2) NOT NULL DEFAULT 19,
  ust_cent     bigint NOT NULL DEFAULT 0 CHECK (ust_cent >= 0),
  brutto_cent  bigint NOT NULL CHECK (brutto_cent >= 0),
  bezahlt_am   date,
  kunden_id    uuid REFERENCES kunden(id) ON DELETE SET NULL,   -- z. B. Werbebudget, das für einen Kunden ausgelegt wurde
  erfasst_von  text,
  erfasst_am   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ausgaben_datum_idx ON ausgaben (datum DESC);
CREATE INDEX IF NOT EXISTS ausgaben_kunde_idx ON ausgaben (kunden_id) WHERE kunden_id IS NOT NULL;
SELECT rls_intern('ausgaben');

CREATE TABLE IF NOT EXISTS ausgaben_dateien (
  ausgabe_id uuid PRIMARY KEY REFERENCES ausgaben(id) ON DELETE CASCADE,
  typ        text NOT NULL CHECK (typ IN ('image/jpeg','image/png','image/webp','application/pdf')),
  daten      bytea NOT NULL
);
SELECT rls_intern('ausgaben_dateien');
COMMIT;
