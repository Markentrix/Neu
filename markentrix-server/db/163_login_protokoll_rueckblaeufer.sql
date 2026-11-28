-- 163 Login-Protokoll (wer hat sich wann angemeldet, auch Fehlversuche) und Rückläufer/Übersprungen im Mail-Verlauf.
BEGIN;
CREATE TABLE IF NOT EXISTS login_protokoll (
  id          bigserial PRIMARY KEY,
  zeit        timestamptz NOT NULL DEFAULT now(),
  benutzer_id uuid REFERENCES benutzer(id) ON DELETE CASCADE,
  kunden_id   uuid REFERENCES kunden(id) ON DELETE CASCADE,
  ok          boolean NOT NULL,
  art         text NOT NULL DEFAULT 'passwort',   -- passwort | passkey | link
  grund       text,                               -- bei Fehlern: passwort | code | gesperrt | inaktiv
  ip          text,                               -- gekürzt (IPv4 letztes Byte, IPv6 letzte 80 Bit entfernt)
  geraet      text                                -- grobe Angabe, z. B. „Chrome auf Windows“
);
CREATE INDEX IF NOT EXISTS login_protokoll_benutzer_idx ON login_protokoll (benutzer_id, zeit DESC);
CREATE INDEX IF NOT EXISTS login_protokoll_kunde_idx ON login_protokoll (kunden_id, zeit DESC) WHERE kunden_id IS NOT NULL;
SELECT rls_intern('login_protokoll');

ALTER TABLE mail_verlauf ADD COLUMN IF NOT EXISTS zurueck boolean NOT NULL DEFAULT false;        -- Rückläufer: Ziel-Server hat die Mail später abgewiesen
ALTER TABLE mail_verlauf ADD COLUMN IF NOT EXISTS zurueck_am timestamptz;
ALTER TABLE mail_verlauf ADD COLUMN IF NOT EXISTS uebersprungen boolean NOT NULL DEFAULT false;  -- wegen der Erinnerungs-Obergrenze nicht gesendet
COMMIT;
