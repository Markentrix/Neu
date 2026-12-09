-- 217 Closer-Ablauf: Termin gehört dem Closer, „Neu übergeben“ mit Wartezeit, Erinnerungen nach dem Gespräch.
ALTER TABLE gespraechstermine ADD COLUMN IF NOT EXISTS closer_id uuid REFERENCES vertriebspartner(id) ON DELETE SET NULL;
ALTER TABLE gespraechstermine ADD COLUMN IF NOT EXISTS nachgefragt boolean NOT NULL DEFAULT false;
ALTER TABLE leads ADD COLUMN IF NOT EXISTS closer_gesehen_am timestamptz;
ALTER TABLE leads ADD COLUMN IF NOT EXISTS uebergabe_erinnert boolean NOT NULL DEFAULT false;
CREATE INDEX IF NOT EXISTS gespraechstermine_closer_idx ON gespraechstermine (closer_id, start) WHERE closer_id IS NOT NULL;

-- Bestand: bereits zugeteilte Leads gelten als gesehen, vergangene Gespräche als nachgefragt (sonst gäbe es eine Meldungsflut).
UPDATE leads SET closer_gesehen_am = now(), uebergabe_erinnert = true WHERE closer_id IS NOT NULL AND closer_gesehen_am IS NULL;
UPDATE gespraechstermine SET nachgefragt = true WHERE ende < now();
UPDATE gespraechstermine g SET closer_id = l.closer_id FROM leads l WHERE g.lead_id = l.id AND l.closer_id IS NOT NULL AND g.status = 'gebucht' AND g.start > now() AND g.closer_id IS NULL;
