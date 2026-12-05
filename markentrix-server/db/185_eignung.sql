-- Fragebogen für neue Vertriebler (zeigt, was jemand kann, nicht was er glaubt) und Abschluss der Einführung.
-- Gilt nur für Vertriebler, die ab jetzt angelegt werden; vorhandene bleiben unberührt.
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS eignung_erforderlich boolean NOT NULL DEFAULT false;
ALTER TABLE vertriebspartner ALTER COLUMN eignung_erforderlich SET DEFAULT true;
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS einfuehrung_am timestamptz;

CREATE TABLE IF NOT EXISTS vertrieb_eignung (
  partner_id uuid PRIMARY KEY REFERENCES vertriebspartner(id) ON DELETE CASCADE,
  antworten jsonb NOT NULL,
  setter_punkte int NOT NULL,
  closer_punkte int NOT NULL,
  grundlagen_punkte int NOT NULL,
  vorschlag text NOT NULL CHECK (vorschlag IN ('setter','closer','beides','einarbeiten')),
  abgegeben_am timestamptz NOT NULL DEFAULT now(),
  bestaetigt_rolle text CHECK (bestaetigt_rolle IS NULL OR bestaetigt_rolle IN ('setter','closer','beides')),
  bestaetigt_am timestamptz
);
SELECT rls_intern('vertrieb_eignung');
