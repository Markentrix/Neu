-- Website-Wächter: fehlen Impressum- oder Datenschutz-Verweis auf der Startseite? (reine Hinweisfunktion, keine Rechtsprüfung)
ALTER TABLE website_qualitaet ADD COLUMN IF NOT EXISTS pflicht_fehlt jsonb NOT NULL DEFAULT '[]'::jsonb;
