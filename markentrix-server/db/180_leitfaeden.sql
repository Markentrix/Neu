-- KI-Leitfäden für den Closer: Erstgespräch und Abschlussgespräch, je Lead eine aktuelle Fassung.
CREATE TABLE IF NOT EXISTS lead_leitfaeden (
  lead_id uuid NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
  art text NOT NULL CHECK (art IN ('setter','erst','abschluss')),
  inhalt jsonb NOT NULL,
  erstellt_am timestamptz NOT NULL DEFAULT now(),
  erstellt_von text,
  PRIMARY KEY (lead_id, art)
);
SELECT rls_intern('lead_leitfaeden');
