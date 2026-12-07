-- Vertriebsstart: Feedback des Admins an Vertriebler (Fokus der Woche), Erinnerungs-Sperre
CREATE TABLE IF NOT EXISTS vertrieb_feedback (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  partner_id uuid NOT NULL REFERENCES vertriebspartner(id) ON DELETE CASCADE,
  text text NOT NULL CHECK (length(text) BETWEEN 1 AND 600),
  thema text CHECK (thema IS NULL OR thema IN ('leitfaden','uebung','zahlen','spielregeln')),
  von text NOT NULL,
  erstellt_am timestamptz NOT NULL DEFAULT now(),
  gelesen_am timestamptz
);
CREATE INDEX IF NOT EXISTS vertrieb_feedback_idx ON vertrieb_feedback (partner_id, erstellt_am DESC);
SELECT rls_intern('vertrieb_feedback');
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS erinnert_am timestamptz;
