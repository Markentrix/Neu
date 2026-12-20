-- Galerie für Kunden-Websites: Fotos und Videos, die der Inhaber im Portal hochlädt und die auf einer Extra-Seite der Website erscheinen.
INSERT INTO module (code,name,beschreibung,sortierung) VALUES
 ('galerie','Galerie','Fotos und Videos für die Galerie-Seite der Website hochladen und ordnen',10)
ON CONFLICT (code) DO NOTHING;

CREATE TABLE IF NOT EXISTS galerie_einstellungen (
  kunden_id uuid PRIMARY KEY REFERENCES kunden(id) ON DELETE CASCADE,
  aktiv boolean NOT NULL DEFAULT false,                    -- erst wenn der Inhaber die Galerie einschaltet, liefert die Schnittstelle Inhalte aus
  titel text NOT NULL DEFAULT 'Galerie' CHECK (length(titel) <= 80),
  intro text NOT NULL DEFAULT '' CHECK (length(intro) <= 500),
  geaendert_am timestamptz NOT NULL DEFAULT now()
);
SELECT rls_kunde('galerie_einstellungen', true);

CREATE TABLE IF NOT EXISTS galerie_eintraege (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  art text NOT NULL CHECK (art IN ('foto','video')),
  mime text NOT NULL CHECK (mime IN ('image/webp','video/mp4','video/webm')),
  titel text NOT NULL DEFAULT '' CHECK (length(titel) <= 120),
  beschreibung text NOT NULL DEFAULT '' CHECK (length(beschreibung) <= 300),
  album text NOT NULL DEFAULT '' CHECK (length(album) <= 60),
  daten bytea NOT NULL,                                     -- Foto (WebP) oder Video (MP4/WebM)
  groesse integer NOT NULL,
  poster bytea,                                             -- Vorschaubild: Foto-Miniatur bzw. Standbild des Videos (WebP)
  poster_groesse integer NOT NULL DEFAULT 0,
  w integer NOT NULL DEFAULT 0, h integer NOT NULL DEFAULT 0,
  dauer_s integer CHECK (dauer_s IS NULL OR dauer_s BETWEEN 0 AND 36000),
  aktiv boolean NOT NULL DEFAULT true,
  sort integer NOT NULL DEFAULT 100,
  erstellt_am timestamptz NOT NULL DEFAULT now(),
  geaendert_am timestamptz NOT NULL DEFAULT now()
);
-- große Dateien nicht komprimieren: Teilabschnitte (Range-Anfragen für Videos) lassen sich dann direkt aus der Datenbank lesen
ALTER TABLE galerie_eintraege ALTER COLUMN daten SET STORAGE EXTERNAL;
ALTER TABLE galerie_eintraege ALTER COLUMN poster SET STORAGE EXTERNAL;
CREATE INDEX IF NOT EXISTS galerie_eintraege_idx ON galerie_eintraege (kunden_id, sort, erstellt_am);
CREATE TRIGGER galerie_eintraege_geaendert BEFORE UPDATE ON galerie_eintraege FOR EACH ROW EXECUTE FUNCTION set_geaendert();
SELECT rls_kunde('galerie_eintraege', true);
