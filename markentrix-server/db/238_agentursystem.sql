-- 238 Agentursystem (A01–A10): verbindlicher Leistungsumfang je Buchung mit Änderungsprozess, Vorlagen für Leistungsaufgaben, Umsetzungsübergabe,
-- Qualitätsprüfung, Zugänge/Eigentum (nur Metadaten, nie Passwörter) und Versionsstand bei Kundenfreigaben. Alle neuen Tabellen sind nur intern lesbar.

-- A02: Gültiger Umfang je Buchung. Nach der Bestätigung ist er gesperrt und ändert sich nur über eine bestätigte Änderung.
CREATE TABLE IF NOT EXISTS buchung_umfang (
  buchung_id uuid PRIMARY KEY REFERENCES buchungen(id) ON DELETE CASCADE,
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  umfang text, grenzen text, zuarbeit text, zusagen text,
  angebot_beleg_id uuid REFERENCES belege(id) ON DELETE SET NULL,
  quelle text NOT NULL DEFAULT 'buchung' CHECK (quelle IN ('angebot','buchung','manuell')),
  pruefbeduerftig boolean NOT NULL DEFAULT true,
  pruefhinweis text,
  version int NOT NULL DEFAULT 1,
  bestaetigt_am timestamptz, bestaetigt_von text,
  erstellt_am timestamptz NOT NULL DEFAULT now(), geaendert_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS buchung_umfang_kunde ON buchung_umfang (kunden_id);
CREATE TABLE IF NOT EXISTS buchung_umfang_staende (      -- append-only: jeder frühere Stand bleibt erhalten
  id bigserial PRIMARY KEY,
  buchung_id uuid NOT NULL REFERENCES buchungen(id) ON DELETE CASCADE,
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  version int NOT NULL, inhalt jsonb NOT NULL, gueltig_von timestamptz NOT NULL DEFAULT now(), gueltig_bis timestamptz,
  aenderung_id uuid, erstellt_von text,
  UNIQUE (buchung_id, version)
);
CREATE OR REPLACE FUNCTION umfang_sperre() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.bestaetigt_am IS NOT NULL AND coalesce(current_setting('mk.umfang_erlaubt', true), '') <> 'ja'
     AND (NEW.umfang, NEW.grenzen, NEW.zuarbeit, NEW.zusagen) IS DISTINCT FROM (OLD.umfang, OLD.grenzen, OLD.zuarbeit, OLD.zusagen) THEN
    RAISE EXCEPTION 'Der bestätigte Leistungsumfang kann nur über eine bestätigte Änderung angepasst werden.' USING ERRCODE = 'P0001';
  END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS buchung_umfang_sperre ON buchung_umfang;
CREATE TRIGGER buchung_umfang_sperre BEFORE UPDATE ON buchung_umfang FOR EACH ROW EXECUTE FUNCTION umfang_sperre();
SELECT rls_intern('buchung_umfang'); SELECT rls_intern('buchung_umfang_staende');

CREATE TABLE IF NOT EXISTS buchung_aenderungen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  buchung_id uuid NOT NULL REFERENCES buchungen(id) ON DELETE CASCADE,
  art text NOT NULL CHECK (art IN ('zusatz','aenderung','beendigung')),
  beschreibung text NOT NULL CHECK (length(beschreibung) BETWEEN 3 AND 4000),
  neue_werte jsonb NOT NULL DEFAULT '{}',                  -- nur umfang/grenzen/zuarbeit/zusagen
  preis_einmalig_cent bigint, preis_monatlich_cent bigint,
  aufgaben_wirkung text, termin_wirkung text,
  status text NOT NULL DEFAULT 'entwurf' CHECK (status IN ('entwurf','zur_bestaetigung','bestaetigt','angewendet','verworfen')),
  freigabe_id uuid REFERENCES kundenfreigaben(id) ON DELETE SET NULL,
  bestaetigung_art text CHECK (bestaetigung_art IN ('kundenfreigabe','schriftlich_extern')),
  bestaetigung_nachweis text, bestaetigt_von text, bestaetigt_am timestamptz,
  angewendet_am timestamptz, angewendet_von text,
  erstellt_von text NOT NULL, erstellt_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS buchung_aenderungen_kunde ON buchung_aenderungen (kunden_id, erstellt_am DESC);
SELECT rls_intern('buchung_aenderungen');

-- A03: Vorlagen je Produktkategorie aus dem Katalog. Ohne bestätigte fachliche Grundlage bleiben sie Entwurf und werden als „Vorlage ungeprüft“ gekennzeichnet.
CREATE TABLE IF NOT EXISTS leistung_vorlagen (
  kategorie text NOT NULL, schluessel text NOT NULL,
  titel text NOT NULL, tage int NOT NULL DEFAULT 5 CHECK (tage BETWEEN 0 AND 365),
  verantwortlich text, art text NOT NULL DEFAULT 'einmalig' CHECK (art IN ('einmalig','laufend')),
  voraussetzung text, freigabe boolean NOT NULL DEFAULT false, abschluss text,
  status text NOT NULL DEFAULT 'entwurf' CHECK (status IN ('entwurf','bestaetigt')),
  sortierung int NOT NULL DEFAULT 0, aktiv boolean NOT NULL DEFAULT true,
  PRIMARY KEY (kategorie, schluessel)
);
SELECT rls_katalog('leistung_vorlagen');
INSERT INTO leistung_vorlagen (kategorie, schluessel, titel, tage, verantwortlich, art, voraussetzung, freigabe, abschluss, sortierung) VALUES
 ('website','unterlagen','Unterlagen und Inhalte vom Kunden einholen',3,'Projektverantwortlicher','einmalig','Auftrag ist bestätigt',false,'Texte, Bilder und Logo liegen vor',10),
 ('website','entwurf','Website-Entwurf erstellen',10,'Projektverantwortlicher','einmalig','Unterlagen liegen vor',false,'Entwurf steht zur Freigabe bereit',20),
 ('website','freigabe','Entwurf vom Kunden freigeben lassen',14,'Projektverantwortlicher','einmalig','Entwurf liegt vor',true,'Freigabe des geprüften Stands liegt vor',30),
 ('website','pruefung','Qualitätsprüfung vor Veröffentlichung durchführen',16,'Projektverantwortlicher','einmalig','Freigabe liegt vor',false,'Prüfung bestanden oder Ausnahme begründet',40),
 ('website','veroeffentlichung','Website veröffentlichen und Übergabe dokumentieren',18,'Projektverantwortlicher','einmalig','Prüfung bestanden',false,'Website ist erreichbar, Zugänge sind dokumentiert',50),
 ('website','betreuung','Laufende Website-Betreuung prüfen',30,'Projektverantwortlicher','laufend','Website ist veröffentlicht',false,'Monatliche Kontrolle dokumentiert',60),
 ('ki','einrichtung','Einrichtung und Zugänge klären',5,'Projektverantwortlicher','einmalig','Auftrag ist bestätigt',false,'Zugänge und Vorgaben liegen vor',10),
 ('ki','umsetzung','Automatisierung bzw. Assistenten einrichten',15,'Projektverantwortlicher','einmalig','Zugänge liegen vor',false,'Einrichtung fertig, Testlauf dokumentiert',20),
 ('ki','freigabe','Einrichtung vom Kunden abnehmen lassen',20,'Projektverantwortlicher','einmalig','Testlauf liegt vor',true,'Abnahme liegt vor',30),
 ('ki','betreuung','Laufende Betreuung und Auswertung prüfen',30,'Projektverantwortlicher','laufend','Go-live erfolgt',false,'Monatliche Kontrolle dokumentiert',40),
 ('sichtbarkeit','einrichtung','Profile und Zugänge prüfen',5,'Projektverantwortlicher','einmalig','Auftrag ist bestätigt',false,'Zugänge sind dokumentiert',10),
 ('sichtbarkeit','betreuung','Laufende Betreuung durchführen',30,'Projektverantwortlicher','laufend','Einrichtung erfolgt',false,'Monatliche Kontrolle dokumentiert',20),
 ('ci','entwurf','Entwurf erstellen',10,'Projektverantwortlicher','einmalig','Briefing liegt vor',false,'Entwurf steht zur Freigabe bereit',10),
 ('ci','freigabe','Entwurf vom Kunden freigeben lassen',14,'Projektverantwortlicher','einmalig','Entwurf liegt vor',true,'Freigabe des geprüften Stands liegt vor',20),
 ('ci','auslieferung','Finale Dateien ausliefern',18,'Projektverantwortlicher','einmalig','Freigabe liegt vor',false,'Dateien übergeben',30)
ON CONFLICT DO NOTHING;
ALTER TABLE aufgaben ADD COLUMN IF NOT EXISTS buchung_id uuid REFERENCES buchungen(id) ON DELETE SET NULL;
ALTER TABLE aufgaben ADD COLUMN IF NOT EXISTS vorlage_status text;
ALTER TABLE aufgaben ADD COLUMN IF NOT EXISTS abgebrochen_grund text;
CREATE INDEX IF NOT EXISTS aufgaben_buchung ON aufgaben (buchung_id) WHERE buchung_id IS NOT NULL;

-- A04: Übergabe vom Abschluss an die Umsetzung (zusätzlich zur Setter→Closer-Übergabe in kunden_uebergabe)
CREATE TABLE IF NOT EXISTS umsetzungsuebergaben (
  kunden_id uuid PRIMARY KEY REFERENCES kunden(id) ON DELETE CASCADE,
  lead_id uuid, ziel text, zusagen text, sonder text, termine text, unterlagen text, risiken text, ansprechpartner text,
  verantwortlich_id uuid REFERENCES benutzer(id) ON DELETE SET NULL, verantwortlich_name text,
  status text NOT NULL DEFAULT 'offen' CHECK (status IN ('offen','uebernommen','rueckfrage','abgeschlossen')),
  uebernommen_am timestamptz, uebernommen_von text,
  erstellt_am timestamptz NOT NULL DEFAULT now(), geaendert_am timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS umsetzung_rueckfragen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  frage text NOT NULL CHECK (length(frage) BETWEEN 3 AND 2000),
  an_typ text NOT NULL CHECK (an_typ IN ('closer','setter','admin')), an_name text,
  status text NOT NULL DEFAULT 'offen' CHECK (status IN ('offen','beantwortet')),
  antwort text, beantwortet_von text, beantwortet_am timestamptz,
  gestellt_von text NOT NULL, gestellt_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS umsetzung_rueckfragen_kunde ON umsetzung_rueckfragen (kunden_id, gestellt_am DESC);
SELECT rls_intern('umsetzungsuebergaben'); SELECT rls_intern('umsetzung_rueckfragen');

-- A07: Qualitätsprüfung vor Veröffentlichung
CREATE TABLE IF NOT EXISTS qualitaetspruefungen (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  buchung_id uuid REFERENCES buchungen(id) ON DELETE SET NULL,
  freigabe_id uuid REFERENCES kundenfreigaben(id) ON DELETE SET NULL,
  art text NOT NULL CHECK (art IN ('website','anzeigen','druck','betreuung','sonstiges')),
  titel text NOT NULL,
  punkte jsonb NOT NULL DEFAULT '[]',
  status text NOT NULL DEFAULT 'offen' CHECK (status IN ('offen','bestanden','ausnahme')),
  freigabe_stand_hash text,
  ausnahme_grund text, ausnahme_von text, ausnahme_am timestamptz,
  abgeschlossen_von text, abgeschlossen_am timestamptz,
  erstellt_von text NOT NULL, erstellt_am timestamptz NOT NULL DEFAULT now(), geaendert_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS qualitaetspruefungen_kunde ON qualitaetspruefungen (kunden_id, erstellt_am DESC);
SELECT rls_intern('qualitaetspruefungen');

-- A09: Zugänge, Domains, Konten: nur Metadaten und Verweise, niemals Passwörter oder Tokens
CREATE TABLE IF NOT EXISTS kunden_zugaenge (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  buchung_id uuid REFERENCES buchungen(id) ON DELETE SET NULL,
  art text NOT NULL CHECK (art IN ('domain','hosting','werbekonto','unternehmensprofil','social_konto','sonstiges')),
  bezeichnung text NOT NULL CHECK (length(bezeichnung) BETWEEN 2 AND 200),
  anbieter text,
  eigentuemer text NOT NULL DEFAULT 'unbekannt' CHECK (eigentuemer IN ('kunde','markentrix','unbekannt')),
  berechtigung text NOT NULL DEFAULT 'unbekannt' CHECK (berechtigung IN ('keine','lesen','bearbeiten','inhaber','unbekannt')),
  kostentraeger text NOT NULL DEFAULT 'unbekannt' CHECK (kostentraeger IN ('kunde','markentrix','weiterberechnet','unbekannt')),
  verantwortlich text, erneuerung_am date,
  bei_vertragsende text NOT NULL DEFAULT 'unklar' CHECK (bei_vertragsende IN ('uebergeben','entziehen','behalten','unklar')),
  ablage_verweis text CHECK (ablage_verweis IS NULL OR length(ablage_verweis) <= 300),
  uebergabe_status text NOT NULL DEFAULT 'offen' CHECK (uebergabe_status IN ('offen','erledigt')),
  erledigt_am timestamptz, erledigt_von text, notiz text,
  erstellt_von text NOT NULL, erstellt_am timestamptz NOT NULL DEFAULT now(), geaendert_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS kunden_zugaenge_kunde ON kunden_zugaenge (kunden_id);
SELECT rls_intern('kunden_zugaenge');

-- A06: freigegebener Stand und Prüfsumme an der Kundenfreigabe
ALTER TABLE kundenfreigaben ADD COLUMN IF NOT EXISTS stand_hash text;
ALTER TABLE kundenfreigaben ADD COLUMN IF NOT EXISTS freigegebener_stand jsonb;

-- A10: Beendigung einzelner Leistungen
ALTER TABLE buchungen ADD COLUMN IF NOT EXISTS beendet_grund text;
ALTER TABLE buchungen ADD COLUMN IF NOT EXISTS beendet_am timestamptz;
