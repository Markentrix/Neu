-- Nachprüfung 2, Befund 4: Fingerabdruck des Bestellinhalts je Vorgangskennung.
-- Gleiche Kennung + anderer Inhalt darf nicht still als "wiederholt" gelten (409).
-- Bestehende Bestellungen mit Kennung (ohne Fingerabdruck) werden weiter nur über die E-Mail verglichen.
ALTER TABLE shop_bestellungen ADD COLUMN IF NOT EXISTS vorgang_fp text;
