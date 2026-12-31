-- 230 Vorgemerkte Mahnungen kennen Rechnung und Stufe (Audit F05): erst die Freigabe zählt die Mahnstufe hoch.
ALTER TABLE mail_ausgang ADD COLUMN IF NOT EXISTS beleg_id uuid;
ALTER TABLE mail_ausgang ADD COLUMN IF NOT EXISTS mahnstufe smallint;
