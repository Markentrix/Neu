-- Nachlauf nach dem Erstgespräch: 0 = nichts, 1 = Erinnerung „Ergebnis festhalten“ gesendet, 2 = Lead wieder auf Wiedervorlage gesetzt
ALTER TABLE gespraechstermine ADD COLUMN IF NOT EXISTS nachlauf smallint NOT NULL DEFAULT 0;
