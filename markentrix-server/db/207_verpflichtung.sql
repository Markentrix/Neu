-- Verpflichtung auf Vertraulichkeit und Datenschutz für Vertriebler: Nachweis je Person und Textfassung (Name, Zeit, IP, Prüfsumme des Textes).
BEGIN;
CREATE TABLE IF NOT EXISTS vertrieb_verpflichtungen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  partner_id uuid NOT NULL,
  partner_name text NOT NULL DEFAULT '',
  version int NOT NULL,
  text_sha256 text NOT NULL,
  name text NOT NULL,
  bestaetigt_am timestamptz NOT NULL DEFAULT now(),
  ip text NOT NULL DEFAULT '',
  UNIQUE (partner_id, version)
);
SELECT rls_intern('vertrieb_verpflichtungen');
COMMIT;
