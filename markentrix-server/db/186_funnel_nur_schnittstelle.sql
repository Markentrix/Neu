-- „Nur Schnittstelle der Website“: Die Kampagne nimmt Leads per POST /api/public/funnel/<Kennung> an, hat aber keine öffentliche Seite (/f/<Kennung>) und kein öffentliches GET.
-- Die Einwilligung holt in diesem Fall das Formular der Website selbst ein. Darum gilt hier nur „aktiv“, nicht „Rechtlich geprüft“.
ALTER TABLE lead_kampagnen ADD COLUMN IF NOT EXISTS nur_schnittstelle boolean NOT NULL DEFAULT false;
UPDATE lead_kampagnen SET nur_schnittstelle = true, aktiv = true WHERE slug IN ('website-check', 'google-ads');
