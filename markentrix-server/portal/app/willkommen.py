"""Willkommen für neue Vertriebler: Sobald jemand die Einladung zum ersten Mal annimmt (Passwort gesetzt), bekommt er eine Nachricht in der Glocke und per Mail
mit den ersten Schritten. Der Admin erfährt, dass der Zugang aktiv ist. Beim Zurücksetzen des Passworts passiert nichts davon."""
from . import config, mailer, push, spielregeln
from .db import tx

SCHRITTE = ("Zwei-Faktor-Anmeldung einrichten (Menü „Konto“) und die App aufs Handy legen (Menü „So geht’s“).",
            "Deinen Handelsvertretervertrag lesen (Menü „Mein Vertrag“) und den Datenschutz-Hinweis für Vertriebler beachten.",
            "Im „Übungsmodus“ und im „Leitfaden“ ein Gespräch durchgehen, bevor du den ersten Lead anrufst.",
            "Unter „Heute anrufen“ siehst du deine Leads. Nach jedem Anruf Ergebnis und Wiedervorlage festhalten.",
            "Bei Fragen: Hilfe-Suche oben oder der runde „?“-Knopf unten rechts. Das Team antwortet.")


def mailtext(name: str, erreichbar: str = "") -> str:
    return (f"Hallo {name},\n\nschön, dass du dabei bist. Dein Zugang zum Markentrix-Portal ist aktiv: {config.BASE_URL}/vertrieb\n\nDeine ersten Schritte:\n\n"
            + "\n".join(f"{i}. {s}" for i, s in enumerate(SCHRITTE, 1)) + (f"\n\nSo erreichst du das Team: {erreichbar}" if erreichbar else "") + "\n\nViel Erfolg!" + mailer.SIGNATUR_DU)


def vertriebler(benutzer_id) -> None:
    """Wirft nie: ein Fehler hier darf die Anmeldung nicht stören."""
    try:
        with tx("system") as cur:
            cur.execute("SELECT b.email, b.name, v.name AS partner FROM benutzer b LEFT JOIN vertriebspartner v ON v.id=b.vertriebspartner_id WHERE b.id=%s AND b.rolle='vertrieb'", (benutzer_id,))
            u = cur.fetchone()
            admins = push.admins(cur) if u else []
            erreichbar = spielregeln.lesen(cur)["erreichbar"]
        if not u:
            return
        name = (u["name"] or u["partner"] or "").split(" ")[0] or "und willkommen"
        push.senden([benutzer_id], "Willkommen bei Markentrix", "Schön, dass du dabei bist. Hier sind deine ersten Schritte: Menü „So geht’s“.", "/vertrieb#willkommen", "willkommen")
        push.senden(admins, "Vertriebler ist startklar", f"{u['name'] or u['email']} hat die Einladung angenommen und sich angemeldet.", "/admin#vertrieb", "willkommen-admin")
        mailer.senden(u["email"], "Willkommen bei Markentrix: deine ersten Schritte", mailtext(name, erreichbar))
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger("willkommen").exception("Willkommensnachricht fehlgeschlagen")
