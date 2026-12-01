-- 174 Ein API-Schlüssel („AIza…“) wurde als Place-ID eingetragen und stand dadurch im öffentlichen Link „Bewertung schreiben“.
-- Solche Werte werden entfernt; die Anzeige fällt auf die manuell eingetragenen Zahlen zurück, bis eine echte Place-ID (ChIJ…) gespeichert ist.
BEGIN;
UPDATE website_dienste SET bew_place_id = NULL, bew_cache = NULL, bew_stand = NULL, geaendert_am = now() WHERE bew_place_id LIKE 'AIza%';
COMMIT;
