-- Quelle je Kampagne (leer = wie bisher aus UTM bzw. Vorlage) und zwei Kampagnen für die Website markentrix.de.
-- Beide Kampagnen sind angelegt, aber AUS und ohne „Rechtlich geprüft“: Die öffentliche Adresse antwortet 404, bis Christian den Wortlaut geprüft und die Seite im Admin eingeschaltet hat.
ALTER TABLE lead_kampagnen ADD COLUMN IF NOT EXISTS quelle text
  CHECK (quelle IS NULL OR quelle IN ('manuell','lead_finder','empfehlung','website','akquise','messe','google_ads','website_check','roi_rechner','linkedin','partner'));

INSERT INTO lead_kampagnen (slug, name, titel, untertitel, button, einwilligung_text, telefon_pflicht, website_abfragen, termin_anbieten, quelle, vorlage, notiz)
SELECT v.slug, v.name, v.name, 'Anfragen von markentrix.de (Schnittstelle der Website, keine eigene Seite)', 'Bericht anfordern',
       'Ich willige ein, dass sich Markentrix per E-Mail oder Telefon bei mir zum Website-Check-Bericht meldet. Ich bestätige, dass ich als Unternehmer (§ 14 BGB) handle. Die Einwilligung kann ich jederzeit widerrufen.',
       false, true, false, v.quelle, 'standard',
       'Von der Website markentrix.de per POST /api/public/funnel/' || v.slug || ' angesprochen. Einwilligungstext vor dem Livegang rechtlich prüfen lassen, dann „Rechtlich geprüft“ eintragen und einschalten.'
FROM (VALUES ('website-check', 'Website-Check (markentrix.de)', 'website_check'),
             ('google-ads',    'Google Ads (markentrix.de)',    'google_ads')) AS v(slug, name, quelle)
WHERE NOT EXISTS (SELECT 1 FROM lead_kampagnen k WHERE k.slug = v.slug);
