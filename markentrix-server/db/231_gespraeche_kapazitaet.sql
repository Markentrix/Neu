-- 231 Kapazität je Closer (Entscheidung B02): Gespräche zur gleichen Startzeit sind erlaubt, solange genug Closer da sind.
-- Den Schutz übernimmt die Kapazitätsprüfung (kapazitaet.py) unter dem Termin-Sperrlock; der globale Index auf die Startzeit entfällt.
DROP INDEX IF EXISTS gespraechstermine_start_uq;
