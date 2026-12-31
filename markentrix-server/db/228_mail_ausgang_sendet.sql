-- 228 Zwischenstatus 'sendet' bei Mail-Freigabe (Audit F06): erst nach dem SMTP-Ergebnis gilt eine Mail als gesendet.
ALTER TABLE mail_ausgang DROP CONSTRAINT IF EXISTS mail_ausgang_status_check;
ALTER TABLE mail_ausgang ADD CONSTRAINT mail_ausgang_status_check CHECK (status IN ('wartet','sendet','gesendet','verworfen'));
