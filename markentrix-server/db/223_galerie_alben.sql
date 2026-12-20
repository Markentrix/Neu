-- Galerie: feste Albumliste je Kunde (anlegen, umbenennen, ordnen, löschen). Einträge verweisen weiter per Namen auf ihr Album.
CREATE TABLE IF NOT EXISTS galerie_alben (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 60),
  sort integer NOT NULL DEFAULT 100,
  erstellt_am timestamptz NOT NULL DEFAULT now(),
  UNIQUE (kunden_id, name)
);
SELECT rls_kunde('galerie_alben', true);
-- bereits vergebene Albumnamen übernehmen
INSERT INTO galerie_alben (kunden_id, name, sort)
SELECT kunden_id, album, (row_number() OVER (PARTITION BY kunden_id ORDER BY min(erstellt_am))) * 10
FROM galerie_eintraege WHERE album <> '' GROUP BY kunden_id, album
ON CONFLICT DO NOTHING;
