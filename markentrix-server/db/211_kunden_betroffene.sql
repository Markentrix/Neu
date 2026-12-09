-- Betroffenenanfragen (Auskunft, Löschung …) von Endkunden eines Kunden: Besucher der Website, Shop-Besteller, Terminbucher.
-- Der Kunde (Inhaber) ist Verantwortlicher, Markentrix Auftragsverarbeiter; das Portal hilft beim Finden, Exportieren und Anonymisieren.
CREATE TABLE IF NOT EXISTS kunden_betroffene (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kunden_id uuid NOT NULL REFERENCES kunden(id) ON DELETE CASCADE,
  art text NOT NULL CHECK (art IN ('auskunft','loeschung','berichtigung','widerspruch','einschraenkung','uebertragung','sonstiges')),
  name text NOT NULL CHECK (length(name) <= 200),
  email text CHECK (email IS NULL OR length(email) <= 200),
  telefon text CHECK (telefon IS NULL OR length(telefon) <= 60),
  nachricht text CHECK (nachricht IS NULL OR length(nachricht) <= 3000),
  quelle text NOT NULL DEFAULT 'mail' CHECK (quelle IN ('mail','brief','telefon','formular','persoenlich')),
  status text NOT NULL DEFAULT 'neu' CHECK (status IN ('neu','in_arbeit','erledigt','abgelehnt')),
  identitaet_geprueft boolean NOT NULL DEFAULT false,
  eingang_am date NOT NULL DEFAULT current_date,
  frist_am date NOT NULL DEFAULT (current_date + 30),
  erledigt_am date,
  notiz text CHECK (notiz IS NULL OR length(notiz) <= 2000),
  erstellt_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS kunden_betroffene_idx ON kunden_betroffene (kunden_id, status, frist_am);
SELECT rls_kunde('kunden_betroffene', true);
