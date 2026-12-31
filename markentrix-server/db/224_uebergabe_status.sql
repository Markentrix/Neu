-- Übergabe Setter -> Closer: Status und Rückfrage. NULL = keine Übergabe; 'uebergeben' = wartet auf den Closer; 'uebernommen' = Closer hat übernommen;
-- 'rueckfrage' = Closer hat mit konkreter Rückfrage zurückgegeben, der Setter ergänzt. Keine Geld- oder Provisionslogik.
ALTER TABLE leads ADD COLUMN IF NOT EXISTS uebergabe_status text CHECK (uebergabe_status IN ('uebergeben','uebernommen','rueckfrage'));
ALTER TABLE leads ADD COLUMN IF NOT EXISTS uebergabe_rueckfrage text CHECK (uebergabe_rueckfrage IS NULL OR length(uebergabe_rueckfrage) <= 1000);
ALTER TABLE leads ADD COLUMN IF NOT EXISTS uebergabe_status_am timestamptz;
-- bestehende Übergaben gelten als übergeben bzw. (wenn der Closer sie gesehen hat) als übernommen
UPDATE leads SET uebergabe_status = CASE WHEN closer_gesehen_am IS NULL THEN 'uebergeben' ELSE 'uebernommen' END, uebergabe_status_am = COALESCE(closer_gesehen_am, closer_zugeteilt_am)
 WHERE closer_id IS NOT NULL AND uebergabe_status IS NULL;
