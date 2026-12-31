"""Rollenführung für Setter und Closer: Aufgaben, Grenzen, Kurzhilfen und Kennzahlen-Definitionen an EINER Stelle.
Inhalt nach dem Auftrag vom 30.12.2026. Keine Preise, keine Zielquoten, keine Vergütungsregeln: Leistungen und Preise stehen nur im freigegebenen Katalog im System."""
from fastapi import APIRouter, Depends

from . import closeruebergabe
from .db import tx
from .security import require_vertrieb

router = APIRouter(prefix="/api/vertrieb")

PRINZIP = ("Setter prüfen die Grundpassung, verstehen den ersten Bedarf und vereinbaren ein qualifiziertes Beratungsgespräch. "
           "Closer vertiefen den Bedarf, prüfen die Lösung und führen zu einer informierten Entscheidung. "
           "Beide beraten respektvoll und ohne Druck. Eine Ablehnung wird dokumentiert und respektiert. Kontakt nur über freigegebene Kanäle und Prozesse.")
POSITION = "Mehr Anfragen. Weniger Aufwand."
REGEL = "Leistungen, Preise, Laufzeiten und Zusagen kommen nur aus dem aktuellen, freigegebenen Leistungskatalog im System. Nichts erfinden, keine garantierten Platzierungen, Umsätze oder Anfragen."

SETTER = {
    "titel": "Setter",
    "ziel": "Du vereinbarst ein qualifiziertes Beratungsgespräch für den Closer.",
    "schritte": [
        {"id": "vorbereiten", "titel": "A · Kontakt vorbereiten", "punkte": ["Unternehmen, Branche und Standort ansehen, die Website prüfen.", "Notizen und bisherigen Verlauf im Lead lesen.", "Den Gesprächsanlass festhalten.", "Keine ausführliche kostenlose Strategieanalyse."]},
        {"id": "erstkontakt", "titel": "B · Erstkontakt", "punkte": ["Vorstellen, Anlass und Nutzen nennen, die Zuständigkeit klären.", "Wenige Fragen stellen:", "Wie kommen derzeit neue Kunden?", "Wo soll es mehr Anfragen oder weniger Aufwand geben?", "Was funktioniert bei Website oder Werbung nicht?", "Wie werden Anfragen und Terminwünsche bearbeitet?", "Ist eine Veränderung zeitnah geplant?", "Wer entscheidet?"]},
        {"id": "passung", "titel": "C · Passung prüfen", "punkte": ["Ein qualifizierter Termin braucht: erkennbaren Bedarf oder Ziel, Interesse an einer Beratung, den passenden Ansprechpartner und einen verbindlich abgestimmten Termin.", "Budget und Entscheidungsprozess ansprechen, soweit es passt.", "Was du nicht weißt, schreibst du als „Noch zu klären“.", "Die Zustimmung zu einer Kalendereinladung allein macht noch keinen qualifizierten Termin."]},
        {"id": "termin", "titel": "D · Termin vereinbaren", "punkte": ["Zweck und Ablauf des Gesprächs erklären und den Termin ausdrücklich abstimmen.", "Kontaktdaten und Format prüfen, den Entscheider einbeziehen.", "Hilfreiche Unterlagen nennen.", "Die Bestätigung läuft über den bestehenden Terminprozess."]},
        {"id": "uebergabe", "titel": "E · Übergabe", "punkte": ["Strukturiert übergeben (Bereiche A bis G).", "Aussagen des Interessenten und deine Einschätzung trennen.", "Einwände und Vereinbarungen festhalten, an den zuständigen Closer geben."]},
        {"id": "ergebnis", "titel": "F · Ergebnis je Kontakt", "punkte": ["Nicht erreicht · Rückruf vereinbart · Kein Interesse · Aktuell nicht passend · Beratungstermin vereinbart · Weitere Klärung erforderlich.", "Jeder offene Vorgang bekommt eine nächste Aktion, einen Verantwortlichen und einen Termin (die Wiedervorlage)."]},
    ],
    "grenzen": ["Keine individuellen Preise oder Rabatte.", "Keine Vertragsänderungen.", "Keine verbindlichen technischen Versprechen.", "Keine Ergebnisgarantien.", "Keine Angebote ohne Berechtigung.", "Nichts beschönigen, um einen Termin zu bekommen."],
}
CLOSER = {
    "titel": "Closer",
    "ziel": "Du vertiefst den Bedarf, prüfst die Lösung und führst zu einer informierten Entscheidung.",
    "schritte": [
        {"id": "vorbereiten", "titel": "A · Vorbereitung", "punkte": ["Übergabe und Verlauf lesen, Website und bisherige Maßnahmen ansehen.", "Fragen vorbereiten.", "Bereits Bekanntes nur kurz bestätigen, nicht noch einmal abfragen."]},
        {"id": "bedarf", "titel": "B · Bedarf vertiefen", "punkte": ["Was soll besser werden? Welche Leistung oder welches Produkt steht im Mittelpunkt?", "Zielkunden und Region, Kapazität, Hindernisse.", "Was passiert nach einer Anfrage? Bisherige Maßnahmen und Erwartungen."]},
        {"id": "passung", "titel": "C · Wirtschaftliche und organisatorische Passung", "punkte": ["Budget bzw. Investitionsrahmen, Priorität und Starttermin.", "Entscheider und Entscheidungsprozess.", "Inhalte, Zugänge, Ansprechpartner, bestehende Verträge.", "Keine vertraulichen Daten oder Passwörter im Gesprächsbogen."]},
        {"id": "loesung", "titel": "D · Lösung empfehlen", "punkte": ["Den Bedarf in den Worten des Interessenten wiedergeben.", "Begründete Empfehlung aus dem freigegebenen Angebot: Umfang, Nutzen, Grenzen, Mitwirkung.", "Einmalige und laufende Kosten trennen.", "Nichts Unnötiges verkaufen. Technisches vor einer Zusage intern prüfen."]},
        {"id": "entscheidung", "titel": "E · Entscheidung begleiten", "punkte": ["Einwände sachlich behandeln, die Passung prüfen.", "Angebot je nach Berechtigung erstellen oder intern anfragen.", "Einen verbindlichen nächsten Schritt vereinbaren.", "Mündliches Interesse ist kein unterschriebener Auftrag: Es gelten die bestehenden Abschlussbedingungen."]},
        {"id": "umsetzung", "titel": "F · Übergabe an die Umsetzung", "punkte": ["Festhalten: Leistungen und Umfang, Angebot bzw. Vertragsgrundlage, bestätigte Preise und Laufzeiten, Ziele und Erwartungen, Ansprechpartner, Termine, besondere Anforderungen, intern bestätigte Zusagen, Unterlagen, nächste Schritte.", "Das Kunden-Onboarding startet über den vorgesehenen Prozess („Zum Kunden machen“). Es gibt keine zweite Checkliste."]},
    ],
    "ergebnisse": ["Angebot erforderlich", "Weitere fachliche Klärung", "Weiteres Gespräch mit Entscheidern", "Entscheidung ausstehend, mit Nachfasstermin", "Angenommen, gemäß bestehendem Abschlussprozess", "Abgelehnt, mit dokumentiertem Grund"],
    "grenzen": ["Keine Preise oder Zusagen außerhalb des freigegebenen Katalogs.", "Keine Ergebnisgarantien.", "Kein Druck: Eine Ablehnung wird respektiert und dokumentiert."],
}
# Kurzhilfen: nur die jeweils passende erscheint im Lead, ohne Pflicht-Lesen vor einer Aktion
HILFEN = {
    "setter_bogen": "Dein Ziel ist ein qualifizierter Termin: erkennbarer Bedarf, Interesse an der Beratung, passender Ansprechpartner, verbindlich abgestimmter Termin. Was du nicht weißt, wählst du als „Noch zu klären“. Was du nur vermutest, als „Einschätzung des Setters“.",
    "setter_uebergabe": "Übergib so, dass der Closer nichts doppelt fragen muss. Fehlendes Budget oder ein ungeklärter Entscheidungsprozess hindern die Übergabe nicht, sie erscheinen beim Closer als „Noch zu klären“.",
    "closer_lesen": "Lies die Übergabe, bestätige Bekanntes nur kurz und frag nach, was fehlt. Fehlt etwas Wesentliches, gib mit einer konkreten Rückfrage zurück. Die Zuständigkeit ändert sich dadurch nicht.",
    "closer_ergebnis": "Mündliches Interesse ist noch kein Auftrag. „Kunde sagt Ja“ meldest du erst, wenn die bestehenden Abschlussbedingungen erfüllt sind. Danach startet das Kunden-Onboarding über „Zum Kunden machen“.",
}
KENNZAHLEN = {
    "setter": [
        {"id": "gespraeche", "titel": "Stattgefundene Beratungsgespräche", "definition": "Gebuchte Gespräche zu deinen Leads, deren Ende in der Vergangenheit liegt und zu denen der Gesprächsführer nach dem Termin ein Ergebnis mit Notiz erfasst hat. Die Markierung durch den Gesprächsführer gilt als Beleg, dass das Gespräch stattgefunden hat."},
        {"id": "uebergaben", "titel": "Übergaben insgesamt", "definition": "Leads, die du an einen Closer übergeben hast."},
        {"id": "rueckfragen", "titel": "Übergaben mit Rückfrage", "definition": "Davon Übergaben, bei denen der Closer zurückgefragt hat. Weniger Rückfragen bedeuten vollständigere Übergaben."},
        {"id": "passung", "titel": "Passende Interessenten", "definition": "Übergebene Leads, die später ein Angebot bekamen oder Kunde wurden. Anrufmenge und gebuchte Termine allein zählen nicht."},
    ],
    "closer": [
        {"id": "uebernommen", "titel": "Übernommene Übergaben", "definition": "Übergaben, die du übernommen hast."},
        {"id": "rueckfragen", "titel": "Rückfragen an Setter", "definition": "Übergaben, die du mit einer Rückfrage zurückgegeben hast."},
        {"id": "angebote", "titel": "Leads mit Angebot", "definition": "Deine Leads, die im Status „Angebot“ stehen oder darüber hinaus gekommen sind."},
        {"id": "abschluesse", "titel": "Abschlüsse", "definition": "Deine Leads im Status „gewonnen“, nach der bestehenden Definition des Abschlusses."},
    ],
    "hinweis": "Es gibt keine Zielquoten. An Vergütung und Provisionsregeln ändert diese Übersicht nichts.",
}


def _zahlen(cur, pid, rolle: str) -> dict:
    z = {}
    if rolle == "setter":
        cur.execute("""SELECT count(DISTINCT g.lead_id) AS n FROM gespraechstermine g JOIN leads l ON l.id = g.lead_id
                       WHERE l.vertriebspartner_id=%s AND g.status = 'gebucht' AND g.ende < now()
                         AND EXISTS (SELECT 1 FROM lead_aktivitaeten a WHERE a.lead_id=l.id AND a.ergebnis IS NOT NULL AND a.zeit >= g.start)""", (pid,))
        z["gespraeche"] = cur.fetchone()["n"]
        cur.execute("SELECT count(*) AS n FROM leads WHERE vertriebspartner_id=%s AND closer_id IS NOT NULL", (pid,))
        z["uebergaben"] = cur.fetchone()["n"]
        cur.execute("""SELECT count(*) AS n FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id
                       WHERE l.vertriebspartner_id=%s AND a.inhalt LIKE 'Rückfrage des Closers zur Übergabe:%%'""", (pid,))
        z["rueckfragen"] = cur.fetchone()["n"]
        cur.execute("SELECT count(*) AS n FROM leads WHERE vertriebspartner_id=%s AND closer_id IS NOT NULL AND status IN ('angebot','gewonnen')", (pid,))
        z["passung"] = cur.fetchone()["n"]
    else:
        cur.execute("""SELECT count(*) AS n FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id
                       WHERE l.closer_id=%s AND a.inhalt LIKE 'Übergabe übernommen.%%'""", (pid,))
        z["uebernommen"] = cur.fetchone()["n"]
        cur.execute("""SELECT count(*) AS n FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id
                       WHERE l.closer_id=%s AND a.inhalt LIKE 'Rückfrage des Closers zur Übergabe:%%'""", (pid,))
        z["rueckfragen"] = cur.fetchone()["n"]
        cur.execute("SELECT count(*) AS n FROM leads WHERE closer_id=%s AND status IN ('angebot','gewonnen')", (pid,))
        z["angebote"] = cur.fetchone()["n"]
        cur.execute("SELECT count(*) AS n FROM leads WHERE closer_id=%s AND status='gewonnen'", (pid,))
        z["abschluesse"] = cur.fetchone()["n"]
    return z


@router.get("/rollenfuehrung")
def rollenfuehrung(user: dict = Depends(require_vertrieb)):
    """Rollenführung für die eigene Rolle (Setter, Closer oder beides) mit Kurzhilfen und Kennzahlen samt Definition."""
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        cur.execute("SELECT unterrolle FROM vertriebspartner WHERE id=%s", (pid,))
        r = cur.fetchone()
        u = (r or {}).get("unterrolle") or "beides"
        rollen = ["setter"] if u == "setter" else ["closer"] if u == "closer" else ["setter", "closer"]
        out = {"unterrolle": u, "prinzip": PRINZIP, "positionierung": POSITION, "regel": REGEL, "uebergabe_aktiv": closeruebergabe.aktiv(cur), "hilfen": {k: v for k, v in HILFEN.items() if k.split("_")[0] in rollen}, "hinweis": KENNZAHLEN["hinweis"], "rollen": []}
        for ro in rollen:
            inhalt = SETTER if ro == "setter" else CLOSER
            zahlen = _zahlen(cur, pid, ro)
            out["rollen"].append({**inhalt, "rolle": ro, "kennzahlen": [{**k, "wert": zahlen.get(k["id"])} for k in KENNZAHLEN[ro]]})
    return out
