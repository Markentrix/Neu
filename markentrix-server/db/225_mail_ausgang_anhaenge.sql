-- Mehrere Anhänge in der Mail-Freigabe: der erste liegt wie bisher in anhang*, weitere als Liste (name, typ, daten base64)
ALTER TABLE mail_ausgang ADD COLUMN IF NOT EXISTS weitere_anhaenge jsonb;
