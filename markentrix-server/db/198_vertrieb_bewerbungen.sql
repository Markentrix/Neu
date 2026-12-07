-- Öffentliche Bewerbungen für den Vertrieb (Funktion standardmäßig aus; Texte vom Anwalt prüfen lassen)
CREATE TABLE IF NOT EXISTS vertrieb_bewerbungen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL, email text NOT NULL, telefon text, ort text, erfahrung text, nachricht text,
  status text NOT NULL DEFAULT 'neu' CHECK (status IN ('neu','eingeladen','abgelehnt')),
  einwilligung_am timestamptz NOT NULL DEFAULT now(),
  partner_id uuid REFERENCES vertriebspartner(id) ON DELETE SET NULL,
  erstellt_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS vertrieb_bewerbungen_status ON vertrieb_bewerbungen (status, erstellt_am DESC);
SELECT rls_intern('vertrieb_bewerbungen');
