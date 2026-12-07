"""Einarbeitungs-Prüfung für Vertriebler: Wissenstest (Auswertung auf dem Server) und Probeanruf mit Abnahme durch das Team.
Wirkt nur, wenn sie eingeschaltet ist (Standard aus) UND die Startsperre „Leads erst nach den Startschritten“ an ist.
Die Fragen sind ein Vorschlag und sollten vom Team gelesen und bei Bedarf angepasst werden."""
from . import einstellungen

STANDARD = {"aktiv": False, "bestehen_prozent": 80, "probeanruf_pflicht": False}

# (Frage, [Antworten], Index der richtigen Antwort)
FRAGEN = [
    ("Ein Betrieb sagt am Telefon klar „Kein Interesse, bitte nicht mehr anrufen“. Was tust du?",
     ["Ich versuche es in zwei Wochen nochmal", "Ich bedanke mich, trage es ein und rufe nicht mehr an", "Ich rufe von einer anderen Nummer an"], 1),
    ("Darf ein Lead angerufen werden, wenn keine Ansprache-Grundlage eingetragen ist?",
     ["Ja, im B2B ist alles erlaubt", "Ja, wenn der Lead offen aussieht", "Nein, erst die Grundlage klären oder eintragen"], 2),
    ("Was sagst du über Ergebnisse, die Markentrix für den Betrieb erreichen kann?",
     ["Ich beschreibe ehrlich, was wir tun, und verspreche keine Ergebnisse", "Ich verspreche konkrete Zahlen, das überzeugt", "Ich nenne Beispielkunden mit Umsätzen"], 0),
    ("Wer steht auf der Sperrliste?",
     ["Betriebe und Personen, die nicht kontaktiert werden dürfen", "Leads, die besonders wertvoll sind", "Vertriebler, die gesperrt wurden"], 0),
    ("Ein Interessent fragt nach einem Rabatt. Was tust du?",
     ["Ich sage einen Rabatt zu", "Ich sage, dass es nur heute gilt", "Ich verweise auf das Angebot im Portal und kläre Sonderwünsche mit dem Team"], 2),
    ("Wo hältst du ein Gespräch fest?",
     ["In einer privaten Notiz auf dem Handy", "Im Portal beim Lead, direkt nach dem Anruf", "Gar nicht, das merke ich mir"], 1),
    ("Ein Betrieb möchte, dass seine Daten gelöscht werden. Was tust du?",
     ["Ich gebe es sofort an das Team weiter, damit die Frist eingehalten wird", "Ich ignoriere das, bis es sich ergibt", "Ich lösche nur meine Notizen"], 0),
    ("Darfst du Kundendaten in privaten Chats oder Gruppen teilen?",
     ["Ja, wenn es schnell gehen muss", "Nein, Kundendaten bleiben im Portal", "Ja, wenn die Gruppe nur aus Kollegen besteht"], 1),
    ("Wie sprichst du Betriebe an?",
     ["Mit „Sie“, freundlich und ohne Druck", "Mit „Du“, damit es locker wirkt", "So, wie es sich gerade ergibt"], 0),
    ("Das Portal zahlt Provisionen aus. Stimmt das?",
     ["Ja, automatisch am Monatsende", "Nein, das Portal zeigt die Abrechnung, die Auszahlung macht Markentrix gesondert", "Ja, nach jedem Abschluss"], 1),
]


def lesen(cur) -> dict:
    return {**STANDARD, **(einstellungen.lesen(cur, "pruefung") or {})}


def fragen_oeffentlich() -> list:
    return [{"id": i, "frage": f, "antworten": a} for i, (f, a, _) in enumerate(FRAGEN)]


def auswerten(antworten: list) -> dict:
    falsch = [i for i, (_, _, r) in enumerate(FRAGEN) if i >= len(antworten) or antworten[i] != r]
    richtig = len(FRAGEN) - len(falsch)
    return {"richtig": richtig, "gesamt": len(FRAGEN), "prozent": round(100 * richtig / len(FRAGEN)), "falsch": falsch}


def offen(cur, pid) -> list[str]:
    """Noch offene Prüfungsschritte (leer, wenn die Prüfung aus ist)."""
    cfg = lesen(cur)
    if not cfg["aktiv"]:
        return []
    cur.execute("SELECT wissenstest_bestanden_am, probeanruf_abgenommen_am FROM vertriebspartner WHERE id=%s", (pid,))
    p = cur.fetchone()
    if not p:
        return []
    fehlt = []
    if not p["wissenstest_bestanden_am"]:
        fehlt.append("Wissenstest bestehen")
    if cfg["probeanruf_pflicht"] and not p["probeanruf_abgenommen_am"]:
        fehlt.append("Probeanruf mit dem Team (Abnahme)")
    return fehlt


def ergaenze(cur, pid, punkte: list) -> list:
    """Hängt die Prüfungsschritte an die Startcheckliste (nur wenn die Prüfung an ist)."""
    cfg = lesen(cur)
    if not cfg["aktiv"]:
        return punkte
    cur.execute("SELECT wissenstest_bestanden_am, probeanruf_abgenommen_am FROM vertriebspartner WHERE id=%s", (pid,))
    p = cur.fetchone()
    neu = [{"code": "wissenstest", "text": f"Wissenstest bestehen (ab {cfg['bestehen_prozent']} %)", "erledigt": bool(p["wissenstest_bestanden_am"]), "link": "#pruefung"}]
    if cfg["probeanruf_pflicht"]:
        neu.append({"code": "probeanruf", "text": "Probeanruf mit dem Team (wird vom Team abgenommen)", "erledigt": bool(p["probeanruf_abgenommen_am"]), "link": "#uebung"})
    return punkte + neu
