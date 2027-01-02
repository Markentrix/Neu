-- Q5: Annahme eines Zusatzangebots eines Bestandskunden wird in die Umsetzung überführt: verbindlicher Übernahmeschritt mit Zuständigem, Frist und überprüfbarem Abschluss.
CREATE TABLE IF NOT EXISTS angebot_uebernahmen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  beleg_id uuid NOT NULL REFERENCES belege(id) ON DELETE CASCADE,
  angebot_nummer text NOT NULL,
  angebot_stand text NOT NULL,                       -- Fingerabdruck von Nummer, Positionen und Summen zum Zeitpunkt der Annahme
  angenommen_am timestamptz NOT NULL DEFAULT now(),
  kanal text NOT NULL CHECK (kanal IN ('kundenportal','team','angebotslink')),
  angenommen_von text,
  zustaendig text,
  frist date NOT NULL,
  status text NOT NULL DEFAULT 'offen' CHECK (status IN ('offen','abgeschlossen')),
  entscheidung text CHECK (entscheidung IN ('bestehender_auftrag','neuer_auftrag','keine_umsetzung')),
  auftrag_id uuid,
  buchung_ids uuid[],
  begruendung text,
  abgeschlossen_von text, abgeschlossen_am timestamptz,
  erstellt_am timestamptz NOT NULL DEFAULT now(),
  UNIQUE (beleg_id)
);
CREATE INDEX IF NOT EXISTS angebot_uebernahmen_kunde ON angebot_uebernahmen (kunden_id, status);
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename = 'angebot_uebernahmen' AND policyname = 'intern') THEN PERFORM rls_intern('angebot_uebernahmen'); END IF;
END $$;

-- Q6: Eine Leistung darf nur einem Auftrag desselben Kunden zugeordnet sein.
CREATE OR REPLACE FUNCTION buchung_auftrag_pruefen() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.umsetzung_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM umsetzungsuebergaben u WHERE u.id = NEW.umsetzung_id AND u.kunden_id = NEW.kunden_id) THEN
    RAISE EXCEPTION 'Der Auftrag gehört nicht zu diesem Kunden.' USING ERRCODE = 'P0001';
  END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS buchung_auftrag_pruefen ON buchungen;
CREATE TRIGGER buchung_auftrag_pruefen BEFORE INSERT OR UPDATE OF umsetzung_id, kunden_id ON buchungen FOR EACH ROW EXECUTE FUNCTION buchung_auftrag_pruefen();
