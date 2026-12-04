-- Neue Lead-Quellen: Google Ads, Website-Check (Funnel), ROI-Rechner, LinkedIn, Partner. Bestehende Leads bleiben unverändert.
DO $$
DECLARE c text;
BEGIN
  FOR c IN SELECT conname FROM pg_constraint WHERE conrelid='leads'::regclass AND contype='c' AND pg_get_constraintdef(oid) LIKE '%quelle%' LOOP
    EXECUTE format('ALTER TABLE leads DROP CONSTRAINT %I', c);
  END LOOP;
  ALTER TABLE leads ADD CONSTRAINT leads_quelle_check CHECK (quelle IN
    ('manuell','lead_finder','empfehlung','website','akquise','messe','google_ads','website_check','roi_rechner','linkedin','partner'));
END $$;
