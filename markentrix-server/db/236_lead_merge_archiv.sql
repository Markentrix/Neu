-- 236 N10: Vollständige Sicherung dessen, was bei einer Lead-Zusammenführung nicht übernommen wird (Konflikte, abweichende Gesprächsbogen-Antworten, der gelöschte Lead selbst).
CREATE TABLE IF NOT EXISTS lead_merge_archiv (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  behalten_id uuid NOT NULL,
  geloescht_id uuid NOT NULL,
  geloescht_lead jsonb NOT NULL,          -- die komplette Zeile des gelöschten Leads
  konflikte jsonb NOT NULL DEFAULT '{}',  -- je Tabelle alle nicht übernommenen Zeilen (ohne Kürzung)
  bogen jsonb,                            -- {"behalten": {...}, "doppelt": {...}, "abweichend": {Frage: {"behalten": .., "doppelt": ..}}}
  umgehaengt jsonb NOT NULL DEFAULT '{}',
  bestaetigt_konflikte boolean NOT NULL DEFAULT false,
  erstellt_von text NOT NULL,
  erstellt_am timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS lead_merge_archiv_behalten ON lead_merge_archiv (behalten_id, erstellt_am DESC);
SELECT rls_intern('lead_merge_archiv');
