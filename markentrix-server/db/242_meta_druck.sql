-- Meta Ads und Druckwerbung als Katalogprodukte (Entscheidung Inhaber 01.01.2027).
-- Preise, Laufzeiten und Leistungsumfang wurden NICHT vorgegeben (markentrix.de nennt dazu nichts): "nur auf Anfrage", kein Preis, keine Mindestlaufzeit.
-- Preise setzt der Inhaber in Admin -> Preise/Pakete; bis dahin sind die Produkte nur auf Anfrage und nicht einzeln buchbar.
INSERT INTO produkte (code,kategorie,name,beschreibung,abrechnung,laufzeit_monate,nur_auf_anfrage,einzeln_buchbar,aktiv,sortierung) VALUES
 ('META_ADS','lead','META ADS','Werbekampagnen auf Facebook und Instagram, Entwürfe zur Freigabe (Werbebudget zahlt der Kunde direkt an den Anbieter)','monatlich',NULL,true,false,true,62),
 ('DRUCKWERBUNG','ci','DRUCKWERBUNG','Gestaltung von Druckerzeugnissen (zum Beispiel Flyer, Plakate) zur Freigabe; Druckkosten nach Angebot','projekt',NULL,true,false,true,63)
ON CONFLICT (code) DO NOTHING;

INSERT INTO leistung_vorlagen (kategorie, schluessel, produkt_code, titel, tage, verantwortlich, art, voraussetzung, vorgaenger, braucht, freigabe, abschluss, sortierung) VALUES
 ('lead','meta_zugaenge','META_ADS','Konto- und Tracking-Zugänge klären',5,'Projektverantwortlicher','einmalig','Auftrag ist bestätigt',NULL,NULL,false,'Zugänge (Werbekonto, Seite/Profil, Zahlungsart beim Kunden, Tracking) sind dokumentiert',210),
 ('lead','meta_ziel','META_ADS','Zielsetzung und vereinbartes Werbebudget festhalten',7,'Projektverantwortlicher','einmalig','Zugänge liegen vor','meta_zugaenge',NULL,false,'Ziel und das vom Kunden bestätigte Werbebudget stehen im Auftrag (Werbebudget gehört dem Kunden und wird nicht von Markentrix gezahlt)',220),
 ('lead','meta_einrichtung','META_ADS','Kampagne einrichten (pausiert)',12,'Projektverantwortlicher','einmalig','Ziel und Budget liegen vor','meta_ziel',NULL,false,'Kampagne ist angelegt und pausiert',230),
 ('lead','meta_freigabe','META_ADS','Anzeigentexte und Motive vom Kunden freigeben lassen',14,'Projektverantwortlicher','einmalig','Kampagne ist eingerichtet','meta_einrichtung','freigabe',true,'Freigabe des zuletzt vorgelegten Stands dieser Leistung liegt vor',240),
 ('lead','meta_start','META_ADS','Kampagne starten',15,'Projektverantwortlicher','einmalig','Freigabe liegt vor','meta_freigabe',NULL,false,'Kampagne läuft, Startzeitpunkt und Budget sind dokumentiert',250),
 ('lead','meta_ueberwachung','META_ADS','Kampagne überwachen (Budget, Leistung, Fehler)',30,'Projektverantwortlicher','laufend','Kampagne läuft','meta_start',NULL,false,'Monatliche Kontrolle dokumentiert',260),
 ('lead','meta_bericht','META_ADS','Ergebnisbericht an den Kunden',30,'Projektverantwortlicher','laufend','Kampagne läuft','meta_start',NULL,false,'Bericht ist beim Kunden',270),
 ('ci','druck_vorgaben','DRUCKWERBUNG','Vorgaben und Unterlagen klären (Format, Menge, Motiv, Logo)',5,'Projektverantwortlicher','einmalig','Auftrag ist bestätigt',NULL,NULL,false,'Vorgaben und Unterlagen sind dokumentiert',310),
 ('ci','druck_entwurf','DRUCKWERBUNG','Entwurf erstellen',10,'Projektverantwortlicher','einmalig','Vorgaben liegen vor','druck_vorgaben',NULL,false,'Entwurf liegt zur Freigabe vor',320),
 ('ci','druck_freigabe','DRUCKWERBUNG','Druckfreigabe vom Kunden einholen',14,'Projektverantwortlicher','einmalig','Entwurf liegt vor','druck_entwurf','freigabe',true,'Freigabe des zuletzt vorgelegten Stands dieser Leistung liegt vor',330),
 ('ci','druck_produktion','DRUCKWERBUNG','Druckauftrag erteilen und Produktion begleiten',21,'Projektverantwortlicher','einmalig','Druckfreigabe liegt vor','druck_freigabe',NULL,false,'Druckauftrag ist erteilt, Liefertermin ist dokumentiert',340),
 ('ci','druck_lieferung','DRUCKWERBUNG','Lieferung prüfen und an den Kunden übergeben',30,'Projektverantwortlicher','einmalig','Ware ist geliefert','druck_produktion',NULL,false,'Lieferung ist geprüft und beim Kunden angekommen; Mängel sind dokumentiert',350)
ON CONFLICT (kategorie, schluessel) DO NOTHING;
