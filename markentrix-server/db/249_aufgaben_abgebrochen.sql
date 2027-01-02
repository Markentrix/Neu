-- Q8: Aufgaben einer beendeten Leistung gelten nicht als erbracht. Eigener Status „abgebrochen“ mit Grund, Zeitpunkt und Auslöser.
DO $$
DECLARE c text;
BEGIN
  FOR c IN SELECT conname FROM pg_constraint WHERE conrelid = 'aufgaben'::regclass AND contype = 'c' AND pg_get_constraintdef(oid) LIKE '%status%offen%erledigt%' AND pg_get_constraintdef(oid) NOT LIKE '%abgebrochen%'
  LOOP
    EXECUTE format('ALTER TABLE aufgaben DROP CONSTRAINT %I', c);
  END LOOP;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'aufgaben'::regclass AND conname = 'aufgaben_status_check') THEN
    ALTER TABLE aufgaben ADD CONSTRAINT aufgaben_status_check CHECK (status IN ('offen','erledigt','abgebrochen'));
  END IF;
END $$;
ALTER TABLE aufgaben ADD COLUMN IF NOT EXISTS abgebrochen_am timestamptz;
ALTER TABLE aufgaben ADD COLUMN IF NOT EXISTS abgebrochen_ausloeser text;
-- Altbestand nur anhand des belastbaren Merkmals berichtigen: vom System beim Leistungsende als „erledigt“ markiert (Vermerk und Grund gesetzt). Von Menschen erledigte Aufgaben bleiben unverändert.
UPDATE aufgaben SET status = 'abgebrochen', abgebrochen_am = coalesce(abgebrochen_am, erledigt_am), abgebrochen_ausloeser = 'Leistung beendet (nachträglich berichtigt)', erledigt_am = NULL, erledigt_von = NULL
 WHERE status = 'erledigt' AND erledigt_von = 'System (Leistung beendet)' AND abgebrochen_grund IS NOT NULL;

-- Q9: erkannte Lücken bei wiederkehrenden Leistungsaufgaben (Perioden, in denen die Aufgabe nicht entstanden ist). Nichts wird automatisch nachträglich erzeugt:
-- ein Verantwortlicher entscheidet (technischer Ausfall → nachholen, vereinbarte Pause, tatsächlich ausgefallen) und begründet.
CREATE TABLE IF NOT EXISTS leistung_luecken (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  buchung_id uuid NOT NULL REFERENCES buchungen(id) ON DELETE CASCADE,
  vorlage_schluessel text NOT NULL,
  periode text NOT NULL,
  zustaendig text,
  naechster_schritt text NOT NULL DEFAULT 'Lücke klären: nachholen, vereinbarte Pause oder tatsächlich ausgefallen',
  status text NOT NULL DEFAULT 'offen' CHECK (status IN ('offen','geklaert')),
  entscheidung text CHECK (entscheidung IN ('nachholen','pause','ausgefallen')),
  begruendung text,
  geklaert_von text, geklaert_am timestamptz,
  erkannt_am timestamptz NOT NULL DEFAULT now(),
  UNIQUE (buchung_id, vorlage_schluessel, periode)
);
CREATE INDEX IF NOT EXISTS leistung_luecken_kunde ON leistung_luecken (kunden_id, status);
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename = 'leistung_luecken' AND policyname = 'intern') THEN PERFORM rls_intern('leistung_luecken'); END IF;
END $$;
