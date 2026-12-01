-- 175 Google-Bewertungstexte wurden bei 400 Zeichen abgeschnitten (jetzt bis 4.000). Zwischengespeicherte Antworten verwerfen, damit sie neu geholt werden.
BEGIN;
UPDATE website_dienste SET bew_cache = NULL, bew_stand = NULL WHERE bew_cache IS NOT NULL;
COMMIT;
