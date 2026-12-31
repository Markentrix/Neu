"""Gemeinsame Sichtbarkeitsregel für Aufgaben (N01). Gilt für Liste, Suche, Heute, Detail, Anlegen, Ändern, Erledigen und Löschen.
Fachbereich einer Aufgabe: mit Kunde → „kunden“, mit Nachricht → „nachrichten“, Closer-/Eignungs-Aufgaben zu Leads → „leads“.
Aufgaben ohne Fachbereich sind persönliche/Team-Aufgaben: eingeschränkte Admins sehen sie nur, wenn sie ihnen zugewiesen sind.
Volle Admins (admin_rechte NULL) sehen alles."""

BEREICH_SQL = """(CASE WHEN a.kunden_id IS NOT NULL THEN 'kunden' WHEN a.ticket_id IS NOT NULL THEN 'nachrichten'
                      WHEN a.auto_schluessel ~ '^(closer-|eignung-)' THEN 'leads' ELSE '' END)"""


def sichtbar(user: dict) -> tuple[str, dict]:
    """(SQL-Bedingung auf Alias a, Parameter) – mit %(ar_rechte)s / %(ar_me)s."""
    r = user.get("admin_rechte")
    if r is None:
        return "TRUE", {}
    return (f"({BEREICH_SQL} = ANY(%(ar_rechte)s::text[]) OR ({BEREICH_SQL} = '' AND lower(a.zustaendig) = lower(%(ar_me)s)))",
            {"ar_rechte": list(r), "ar_me": user["email"]})


def anlegen_erlaubt(user: dict, kunden_id, ticket_id) -> bool:
    r = user.get("admin_rechte")
    if r is None:
        return True
    return (not kunden_id or "kunden" in r) and (not ticket_id or "nachrichten" in r)
