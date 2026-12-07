-- Neue Kundenrolle „Büro“: Rechnungen, Angebote und Dokumente von Markentrix ansehen, Nachrichten schreiben; nichts annehmen, nichts ändern
ALTER TABLE benutzer DROP CONSTRAINT IF EXISTS benutzer_kunden_rolle_check;
ALTER TABLE benutzer ADD CONSTRAINT benutzer_kunden_rolle_check CHECK (kunden_rolle IN ('inhaber','mitarbeiter','nur_lesen','empfang','buero'));
