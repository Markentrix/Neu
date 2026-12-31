-- 237 N13: Freigaben aus der Zeit vor Migration 227 haben keinen festgehaltenen Stand (stand IS NULL). Sie werden NICHT rekonstruiert (das wäre geraten),
-- sondern gekennzeichnet; der Vertriebler sieht erst nach einer Neufreigabe (Admin) eine PDF mit festem Stand. Bereits ausgegebene PDFs bleiben beim Vertriebler unberührt.
-- Prüfweg für Bestandsdaten: SELECT * FROM v_abrechnung_freigaben_ohne_stand;
CREATE OR REPLACE VIEW v_abrechnung_freigaben_ohne_stand AS
  SELECT f.vertriebspartner_id, v.name AS vertriebspartner, f.monat, f.summe_cent AS freigegebene_summe_cent, f.freigegeben_am, f.freigegeben_von, f.version,
         (SELECT coalesce(sum(p.betrag_cent) FILTER (WHERE p.status <> 'storniert'), 0) FROM provisionen p WHERE p.vertriebspartner_id = f.vertriebspartner_id AND p.monat = f.monat) AS aktuelle_summe_cent
  FROM abrechnung_freigaben f JOIN vertriebspartner v ON v.id = f.vertriebspartner_id
  WHERE f.stand IS NULL;
