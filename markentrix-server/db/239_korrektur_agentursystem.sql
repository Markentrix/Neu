-- 239 Korrektur Agentursystem (B01–B17). Erweitert nur; ändert keine vorhandenen Daten.
-- B01: Kündigungserklärung, geplantes Ende und tatsächlich wirksame Beendigung sind getrennt. Der Status bleibt bis zum Ende unverändert (wie beim vorhandenen Kündigungswunsch-Weg).
ALTER TABLE buchungen ADD COLUMN IF NOT EXISTS kuendigung_erklaert_am timestamptz;
ALTER TABLE buchungen ADD COLUMN IF NOT EXISTS ende_geplant date;
ALTER TABLE buchungen ADD COLUMN IF NOT EXISTS wirksam_am timestamptz;
CREATE INDEX IF NOT EXISTS buchungen_ende_geplant_idx ON buchungen (ende_geplant) WHERE ende_geplant IS NOT NULL AND wirksam_am IS NULL;

-- B06/B08: Fortsetzung des Aufgabenlaufs in Stapeln (höchstens einmal je Berliner Tag und Buchung).
ALTER TABLE buchungen ADD COLUMN IF NOT EXISTS aufgaben_lauf_am date;

-- B03: gewünschtes Ende bei einer Beendigungs-Änderung
ALTER TABLE buchung_aenderungen ADD COLUMN IF NOT EXISTS wirksam_ab date;
