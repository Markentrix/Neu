-- Vertriebs-Unterrollen (Setter, Closer, beides, Leiter), Anwerbung, Closer je Lead/Kunde, Übergabe an den Kunden.
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS unterrolle text NOT NULL DEFAULT 'beides';
ALTER TABLE vertriebspartner DROP CONSTRAINT IF EXISTS vertriebspartner_unterrolle_check;
ALTER TABLE vertriebspartner ADD CONSTRAINT vertriebspartner_unterrolle_check CHECK (unterrolle IN ('setter','closer','beides','leiter'));
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS angeworben_von uuid REFERENCES vertriebspartner(id) ON DELETE SET NULL;
ALTER TABLE leads ADD COLUMN IF NOT EXISTS closer_id uuid REFERENCES vertriebspartner(id) ON DELETE SET NULL;
ALTER TABLE leads ADD COLUMN IF NOT EXISTS closer_zugeteilt_am timestamptz;
CREATE INDEX IF NOT EXISTS leads_closer_idx ON leads (closer_id) WHERE closer_id IS NOT NULL;
ALTER TABLE kunden ADD COLUMN IF NOT EXISTS closer_id uuid REFERENCES vertriebspartner(id) ON DELETE SET NULL;
ALTER TABLE provisionen DROP CONSTRAINT IF EXISTS provisionen_art_check;
ALTER TABLE provisionen ADD CONSTRAINT provisionen_art_check CHECK (art IN ('laufend','verlaengerung','rueckbuchung','leiter'));

CREATE TABLE IF NOT EXISTS kunden_uebergabe (
  kunden_id uuid PRIMARY KEY REFERENCES kunden(id) ON DELETE CASCADE,
  lead_id uuid,
  inhalt jsonb NOT NULL DEFAULT '{}',
  erstellt_am timestamptz NOT NULL DEFAULT now()
);
SELECT rls_intern('kunden_uebergabe');
