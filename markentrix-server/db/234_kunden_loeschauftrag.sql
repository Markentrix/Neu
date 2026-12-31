-- 234 N05: Löschziele und Fortschritt der Kundenlöschung werden vor den unwiderruflichen Schritten dauerhaft im Auftrag gespeichert.
-- loeschauftrag = {"uploads": bool, "websites": [{"domain": "...", "art": "live", "eingereicht_am": "ISO"|null}], "gespeichert_am": "ISO"}
-- loeschung_rest bleibt die Kurzform dessen, was noch offen ist (leer = vollständig, erst nach Abschlussnachweis).
ALTER TABLE kunden ADD COLUMN IF NOT EXISTS loeschauftrag jsonb;
