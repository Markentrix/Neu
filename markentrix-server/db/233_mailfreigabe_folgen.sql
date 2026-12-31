-- 233 Mail-Freigabe (N03/N04/N12): fachliche Folge je wartender Mail, Historie, Status "hinfaellig" (überholt, nicht versendet).
ALTER TABLE mail_ausgang ADD COLUMN IF NOT EXISTS folge jsonb;                          -- was nach tatsächlichem Versand fachlich passieren soll (Beleg versendet, Mahnstufe, Erinnerungszähler)
ALTER TABLE mail_ausgang ADD COLUMN IF NOT EXISTS historie jsonb NOT NULL DEFAULT '[]'; -- nachvollziehbarer Verlauf: [{zeit, von, aktion, notiz}]
ALTER TABLE mail_ausgang DROP CONSTRAINT IF EXISTS mail_ausgang_status_check;
ALTER TABLE mail_ausgang ADD CONSTRAINT mail_ausgang_status_check CHECK (status IN ('wartet','sendet','gesendet','verworfen','hinfaellig'));
