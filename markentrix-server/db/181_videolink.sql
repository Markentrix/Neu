-- Videolink für Gespräche: fester Link je Vertriebler (Closer oder Setter), optional je Termin überschrieben.
ALTER TABLE vertriebspartner ADD COLUMN IF NOT EXISTS video_link text;
ALTER TABLE gespraechstermine ADD COLUMN IF NOT EXISTS video_link text;
