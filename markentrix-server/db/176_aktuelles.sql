-- 176 Baustein „Aktuelles“: Kunden pflegen Meldungen mit Start- und Enddatum, die Website liest sie über /api/aktuelles.
INSERT INTO module (code,name,beschreibung,sortierung) VALUES
 ('aktuelles','Aktuelles','Neuigkeiten für die Website selbst pflegen, mit Start- und Enddatum',10)
ON CONFLICT (code) DO NOTHING;

CREATE TABLE IF NOT EXISTS aktuelles (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  titel text NOT NULL CHECK (length(titel) BETWEEN 1 AND 60),
  text text NOT NULL CHECK (length(text) BETWEEN 1 AND 220),
  thema text NOT NULL DEFAULT 'Aktuell' CHECK (length(thema) BETWEEN 1 AND 40),
  ab date,
  bis date,
  dauerhaft boolean NOT NULL DEFAULT false,
  datum date,
  link text CHECK (link IS NULL OR length(link) <= 300),
  linktext text CHECK (linktext IS NULL OR length(linktext) <= 40),
  erstellt_am timestamptz NOT NULL DEFAULT now(),
  geaendert_am timestamptz NOT NULL DEFAULT now(),
  CHECK (ab IS NULL OR bis IS NULL OR ab <= bis)
);
CREATE INDEX IF NOT EXISTS aktuelles_idx ON aktuelles (kunden_id, bis, ab);
SELECT rls_kunde('aktuelles', true);
CREATE TRIGGER aktuelles_geaendert BEFORE UPDATE ON aktuelles FOR EACH ROW EXECUTE FUNCTION set_geaendert();
