-- Praktikanten und Testvertriebler brauchen keinen Handelsvertretervertrag: pro Vertriebler schaltbar (Standard: Vertrag nötig)
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS vertrag_erforderlich boolean NOT NULL DEFAULT true;
