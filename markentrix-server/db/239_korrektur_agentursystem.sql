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

-- B09: Umsetzung je Auftrag statt je Kunde (Bestand wird Auftrag 1, nichts geht verloren)
ALTER TABLE umsetzungsuebergaben ADD COLUMN IF NOT EXISTS id uuid DEFAULT gen_random_uuid();
UPDATE umsetzungsuebergaben SET id = gen_random_uuid() WHERE id IS NULL;
ALTER TABLE umsetzungsuebergaben ALTER COLUMN id SET NOT NULL;
ALTER TABLE umsetzungsuebergaben ADD COLUMN IF NOT EXISTS auftrag_nr int NOT NULL DEFAULT 1;
ALTER TABLE umsetzungsuebergaben ADD COLUMN IF NOT EXISTS titel text;
ALTER TABLE umsetzungsuebergaben ADD COLUMN IF NOT EXISTS angebot_id uuid;
ALTER TABLE umsetzungsuebergaben ADD COLUMN IF NOT EXISTS wiedergeoeffnet_am timestamptz;
ALTER TABLE umsetzungsuebergaben ADD COLUMN IF NOT EXISTS wiedergeoeffnet_grund text;
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname='umsetzungsuebergaben_pkey' AND conrelid='umsetzungsuebergaben'::regclass
             AND (SELECT array_agg(a.attname::text) FROM pg_attribute a WHERE a.attrelid=conrelid AND a.attnum = ANY(conkey)) = ARRAY['kunden_id']) THEN
    ALTER TABLE umsetzungsuebergaben DROP CONSTRAINT umsetzungsuebergaben_pkey;
    ALTER TABLE umsetzungsuebergaben ADD PRIMARY KEY (id);
  END IF;
END $$;
CREATE UNIQUE INDEX IF NOT EXISTS umsetzungsuebergaben_auftrag_uq ON umsetzungsuebergaben (kunden_id, auftrag_nr);
ALTER TABLE umsetzung_rueckfragen ADD COLUMN IF NOT EXISTS auftrag_id uuid;
UPDATE umsetzung_rueckfragen r SET auftrag_id = u.id FROM umsetzungsuebergaben u WHERE u.kunden_id = r.kunden_id AND u.auftrag_nr = 1 AND r.auftrag_id IS NULL;
ALTER TABLE buchungen ADD COLUMN IF NOT EXISTS umsetzung_id uuid;

-- B07: Aufgabenabhängigkeiten (Vorgänger-Aufgabe und Beleg) und begründete Ausnahme
ALTER TABLE leistung_vorlagen ADD COLUMN IF NOT EXISTS vorgaenger text;
ALTER TABLE leistung_vorlagen ADD COLUMN IF NOT EXISTS braucht text CHECK (braucht IN ('freigabe','pruefung'));
UPDATE leistung_vorlagen SET vorgaenger='unterlagen' WHERE kategorie='website' AND schluessel='entwurf' AND vorgaenger IS NULL;
UPDATE leistung_vorlagen SET vorgaenger='entwurf', braucht='freigabe' WHERE kategorie='website' AND schluessel='freigabe' AND vorgaenger IS NULL;
UPDATE leistung_vorlagen SET vorgaenger='freigabe', braucht='pruefung' WHERE kategorie='website' AND schluessel='pruefung' AND vorgaenger IS NULL;
UPDATE leistung_vorlagen SET vorgaenger='pruefung' WHERE kategorie='website' AND schluessel='veroeffentlichung' AND vorgaenger IS NULL;
UPDATE leistung_vorlagen SET vorgaenger='veroeffentlichung' WHERE kategorie='website' AND schluessel='betreuung' AND vorgaenger IS NULL;
UPDATE leistung_vorlagen SET vorgaenger='einrichtung' WHERE kategorie='ki' AND schluessel='umsetzung' AND vorgaenger IS NULL;
UPDATE leistung_vorlagen SET vorgaenger='umsetzung', braucht='freigabe' WHERE kategorie='ki' AND schluessel='freigabe' AND vorgaenger IS NULL;
UPDATE leistung_vorlagen SET vorgaenger='freigabe' WHERE kategorie='ki' AND schluessel='betreuung' AND vorgaenger IS NULL;
UPDATE leistung_vorlagen SET vorgaenger='einrichtung' WHERE kategorie='sichtbarkeit' AND schluessel='betreuung' AND vorgaenger IS NULL;
ALTER TABLE aufgaben ADD COLUMN IF NOT EXISTS vorlage_schluessel text;
ALTER TABLE aufgaben ADD COLUMN IF NOT EXISTS ausnahme_grund text;
ALTER TABLE aufgaben ADD COLUMN IF NOT EXISTS ausnahme_von text;
ALTER TABLE aufgaben ADD COLUMN IF NOT EXISTS ausnahme_am timestamptz;
-- Bestand: Schlüssel aus dem bisherigen auto_schluessel 'lv:<buchung>:<schluessel>[:<monat>]' nachtragen
UPDATE aufgaben SET vorlage_schluessel = split_part(auto_schluessel, ':', 3) WHERE auto_schluessel LIKE 'lv:%' AND vorlage_schluessel IS NULL;

-- B16: Zugangsübergabe: Nachweise bleiben, wesentliche Änderung öffnet den Vorgang erneut
ALTER TABLE kunden_zugaenge ADD COLUMN IF NOT EXISTS uebergabe_nachweise jsonb NOT NULL DEFAULT '[]';
ALTER TABLE kunden_zugaenge ADD COLUMN IF NOT EXISTS erledigt_art text CHECK (erledigt_art IN ('dokumentiert','technisch_bestaetigt'));
ALTER TABLE kunden_zugaenge ADD COLUMN IF NOT EXISTS erledigt_nachweis text;
ALTER TABLE kunden_zugaenge ADD COLUMN IF NOT EXISTS wieder_geoeffnet_am timestamptz;
