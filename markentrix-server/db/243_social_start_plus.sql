-- Social Start und Social Plus nach markentrix.de/preise (abgerufen 02.01.2027, Entscheidung Inhaber: Preise der Website gelten).
-- Laufzeit: die Website nennt keine (steht im schriftlichen Angebot) -> keine Mindestlaufzeit hinterlegt.
-- SOCIAL_MEDIA (749 EUR, Preisliste September 2026) bleibt für bestehende Buchungen unverändert bestehen.
INSERT INTO produkte (code,kategorie,name,beschreibung,abrechnung,laufzeit_monate,nur_auf_anfrage,einzeln_buchbar,aktiv,sortierung,leistungen) VALUES
 ('SOCIAL_START','sichtbarkeit','SOCIAL START','Zehn eigene Beiträge im Monat für Instagram und Facebook, Redaktionsplan zur Freigabe, KI-erstellte Bilder, monatlicher Kurzbericht','monatlich',NULL,false,true,true,45,
  '["Zehn eigene Beiträge im Monat für Instagram und Facebook","Redaktionsplan zur Freigabe","KI-erstellte Bilder","Monatlicher Kurzbericht"]'::jsonb),
 ('SOCIAL_PLUS','sichtbarkeit','SOCIAL PLUS','30 eigene Inhalte im Monat auf bis zu fünf Plattformen, Community-Management an Werktagen, KI-Bilder, Redaktionsplan zur Freigabe, monatlicher Kurzbericht','monatlich',NULL,false,true,true,46,
  '["30 eigene Inhalte im Monat insgesamt, verteilt auf bis zu fünf Plattformen (Facebook, Instagram, TikTok, LinkedIn; YouTube nur bei vereinbarten Videos)","Community-Management an Werktagen","KI-Bilder","Redaktionsplan zur Freigabe","Monatlicher Kurzbericht"]'::jsonb)
ON CONFLICT (code) DO NOTHING;

INSERT INTO produkt_preise (produkt_code,gueltig_ab,einrichtung_cent,monatlich_cent,projekt_cent,ab_preis,quelle) VALUES
 ('SOCIAL_START','2027-01-01',NULL,39900,NULL,false,'markentrix.de/preise, abgerufen 02.01.2027 (netto)'),
 ('SOCIAL_PLUS','2027-01-01',NULL,59900,NULL,false,'markentrix.de/preise, abgerufen 02.01.2027 (netto)')
ON CONFLICT (produkt_code, gueltig_ab) DO NOTHING;

-- Ablaufvorlagen: dieselbe Kette wie SOCIAL_MEDIA, je Produkt eigene Schlüssel
INSERT INTO leistung_vorlagen (kategorie, schluessel, produkt_code, titel, tage, verantwortlich, art, voraussetzung, vorgaenger, braucht, freigabe, abschluss, sortierung)
SELECT v.kategorie, replace(v.schluessel,'social_',p.pre), p.code, v.titel, v.tage, v.verantwortlich, v.art, v.voraussetzung,
       CASE WHEN v.vorgaenger IS NULL THEN NULL ELSE replace(v.vorgaenger,'social_',p.pre) END, v.braucht, v.freigabe, v.abschluss, v.sortierung + p.offs
FROM leistung_vorlagen v
CROSS JOIN (VALUES ('SOCIAL_START','socialstart_',100),('SOCIAL_PLUS','socialplus_',200)) AS p(code,pre,offs)
WHERE v.produkt_code = 'SOCIAL_MEDIA'
ON CONFLICT (kategorie, schluessel) DO NOTHING;
