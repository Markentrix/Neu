-- 229 Kundenlöschung als nachverfolgbarer Auftrag (Audit F18): offene Reste (Uploads, Website-Aufträge) bleiben sichtbar und wiederholbar.
ALTER TABLE kunden ADD COLUMN IF NOT EXISTS loeschung_rest jsonb;
