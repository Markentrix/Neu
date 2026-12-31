-- 232 N02: Rückbuchungen einer Provision dürfen zusammen nie mehr als den Ursprungsbetrag abziehen (auch nicht über mehrere Monate oder parallel).
-- Schutz auf Datenbankebene per Trigger (sperrt die Ursprungszeile); bestehende Mehrfachrückbuchungen bleiben unverändert und werden nur gemeldet.
CREATE OR REPLACE FUNCTION provision_rueckbuchung_grenze() RETURNS trigger AS $$
DECLARE o_betrag integer; schon integer;
BEGIN
    IF NEW.art <> 'rueckbuchung' OR NEW.ursprung_id IS NULL THEN RETURN NEW; END IF;
    SELECT abs(betrag_cent) INTO o_betrag FROM provisionen WHERE id = NEW.ursprung_id FOR UPDATE;
    SELECT coalesce(sum(abs(betrag_cent)), 0) INTO schon FROM provisionen WHERE ursprung_id = NEW.ursprung_id AND art = 'rueckbuchung' AND id <> NEW.id;
    IF schon + abs(NEW.betrag_cent) > o_betrag THEN
        RAISE EXCEPTION 'Rückbuchung übersteigt die ursprüngliche Provision' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS provision_rueckbuchung_grenze ON provisionen;
CREATE TRIGGER provision_rueckbuchung_grenze BEFORE INSERT ON provisionen FOR EACH ROW EXECUTE FUNCTION provision_rueckbuchung_grenze();

-- Prüfweg für Bestandsdaten: Provisionen, die schon mehr als den Ursprungsbetrag zurückgebucht bekamen (nur Ansicht, keine stille Korrektur)
CREATE OR REPLACE VIEW v_provision_mehrfachrueckbuchung AS
SELECT o.id AS provision_id, o.vertriebspartner_id, o.kunden_id, o.monat AS ursprung_monat, o.betrag_cent AS ursprung_cent,
       count(r.id) AS rueckbuchungen, sum(abs(r.betrag_cent)) AS zurueckgebucht_cent, sum(abs(r.betrag_cent)) - abs(o.betrag_cent) AS zuviel_cent,
       array_agg(r.id ORDER BY r.monat) AS rueckbuchung_ids, array_agg(r.monat ORDER BY r.monat) AS rueckbuchung_monate
FROM provisionen o JOIN provisionen r ON r.ursprung_id = o.id AND r.art = 'rueckbuchung'
GROUP BY o.id HAVING sum(abs(r.betrag_cent)) > abs(o.betrag_cent);
