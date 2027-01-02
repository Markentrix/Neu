-- Nachprüfung 2: Leistungsperiode bei wiederkehrenden Aufgaben, eindeutige Freigabe-Zuordnung (Auftrag, Periode, Aufgabe/Liefergegenstand).
ALTER TABLE aufgaben ADD COLUMN IF NOT EXISTS periode text;                      -- 'YYYY-MM' bei wiederkehrenden Leistungsaufgaben
UPDATE aufgaben SET periode = substring(auto_schluessel from ':(\d{4}-\d{2})$')
  WHERE periode IS NULL AND auto_schluessel LIKE 'lv:%' AND auto_schluessel ~ ':\d{4}-\d{2}$';
ALTER TABLE kundenfreigaben ADD COLUMN IF NOT EXISTS periode text;               -- Leistungsperiode, für die der Inhalt freigegeben wird
ALTER TABLE kundenfreigaben ADD COLUMN IF NOT EXISTS aufgabe_id uuid REFERENCES aufgaben(id) ON DELETE SET NULL;   -- Liefergegenstand: die Freigabe-Aufgabe, der sie dient
CREATE INDEX IF NOT EXISTS kundenfreigaben_buchung ON kundenfreigaben (buchung_id) WHERE buchung_id IS NOT NULL;
