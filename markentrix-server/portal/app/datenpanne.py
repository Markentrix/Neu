"""Datenpannen-Register: Uhr für die Meldefrist, Ampel, Entwürfe für die Meldung und die Erinnerung.
Wichtig: Für Kundendaten ist Markentrix Auftragsverarbeiter und muss den Kunden ohne unangemessene Verzögerung informieren (Art. 33 Abs. 2 DSGVO); die 72 Stunden
für die Behörde treffen dann den Kunden. Für eigene Daten (z. B. Leads) ist Markentrix selbst Verantwortlicher und meldet innerhalb von 72 Stunden (Art. 33 Abs. 1).
Es werden nur Entwürfe erzeugt. Verschickt wird nichts automatisch. Die Bewertung des Risikos und der Meldepflicht liegt beim Anwalt bzw. Verantwortlichen."""
from datetime import datetime, timedelta, timezone

from . import push, rechtstexte
from .db import tx

FRIST_STUNDEN = {"verantwortlicher": 72, "auftragsverarbeiter": 24}   # 72 h gesetzlich; 24 h ist ein interner Richtwert für „unverzüglich“
ROLLE_NAME = {"verantwortlicher": "Verantwortlicher (eigene Daten, z. B. Leads)", "auftragsverarbeiter": "Auftragsverarbeiter (Kundendaten)"}
KI_HINWEIS = "Dieser Text wurde mit KI-Unterstützung vorbereitet und muss vor dem Versand geprüft werden."


def frist(p: dict) -> datetime:
    return p["bekannt_seit"] + timedelta(hours=FRIST_STUNDEN[p["rolle"]])


def uhr_gestoppt(p: dict) -> bool:
    """Die Uhr steht, sobald die Pflichtmitteilung erfolgt ist (Behörde bzw. Kunden) oder eine Nicht-Meldung begründet ist."""
    if p["keine_meldung_begruendung"]:
        return True
    return bool(p["behoerde_gemeldet_am"] if p["rolle"] == "verantwortlicher" else p["kunden_informiert_am"])


def stand(p: dict, jetzt: datetime | None = None) -> dict:
    """Frist, verbleibende Minuten und Ampel. Erledigte oder gestoppte Fälle haben keine Ampelfarbe außer „erledigt“."""
    jetzt = jetzt or datetime.now(timezone.utc)
    f = frist(p)
    gesamt = FRIST_STUNDEN[p["rolle"]] * 60
    rest = round((f - jetzt).total_seconds() / 60)
    if p["abgeschlossen_am"] or uhr_gestoppt(p):
        ampel = "erledigt"
    else:
        ampel = "rot" if rest <= 0 else "gelb" if rest < gesamt / 3 else "gruen"
    return {"frist": f, "rest_min": rest, "ampel": ampel, "uhr_gestoppt": uhr_gestoppt(p), "stunden": FRIST_STUNDEN[p["rolle"]]}


def fehlend_zum_abschluss(p: dict) -> list[str]:
    out = []
    if not uhr_gestoppt(p):
        out.append("Pflichtmitteilung (Behörde bzw. Kunden) oder begründete Nicht-Meldung fehlt")
    if not (p["massnahmen"] or "").strip():
        out.append("ergriffene Maßnahmen fehlen")
    if not (p["beschreibung"] or "").strip():
        out.append("Beschreibung fehlt")
    if not p["risiko"]:
        out.append("Risikoeinschätzung fehlt")
    return out


def _d(x):
    return x.astimezone().strftime("%d.%m.%Y, %H:%M Uhr")


def _feld(wert, platzhalter):
    return wert if (wert or "").strip() else f"[{platzhalter}]"


def entwurf_behoerde(p: dict, f: dict) -> str:
    """Meldung an die Aufsichtsbehörde mit den Pflichtangaben nach Art. 33 Abs. 3 DSGVO (nur für den Verantwortlichen)."""
    kunden = ", ".join(k["firma"] for k in p["kunden"]) or "keine Kundendaten"
    return "\n".join([
        "Meldung einer Verletzung des Schutzes personenbezogener Daten (Art. 33 DSGVO)", "",
        f"Verantwortlicher: {f['name']}, {f['strasse']}, {f['plz']} {f['ort']}", f"Ansprechpartner: {_feld(f['inhaber'], 'Name')}, {_feld(f['email'], 'E-Mail')}, {_feld(f['telefon'], 'Telefon')}", "",
        f"1. Art der Verletzung: {_feld(p['beschreibung'], 'bitte beschreiben')}",
        f"   Zeitpunkt, zu dem uns die Verletzung bekannt wurde: {_d(p['bekannt_seit'])}",
        f"2. Kategorien der betroffenen Daten: {_feld(p['daten_arten'], 'bitte ergänzen')}",
        f"   Ungefähre Zahl betroffener Personen: {p['personen_ca'] if p['personen_ca'] is not None else '[bitte ergänzen]'}",
        f"   Betroffene Kunden: {kunden}",
        f"3. Wahrscheinliche Folgen: Risiko laut unserer Einschätzung {p['risiko'] or '[bitte einschätzen]'}. [Folgen bitte konkret beschreiben]",
        f"4. Ergriffene oder vorgeschlagene Maßnahmen: {_feld(p['massnahmen'], 'bitte ergänzen')}", "",
        "Falls nicht alle Angaben innerhalb der Frist vorliegen, reichen wir sie schrittweise nach (Art. 33 Abs. 4 DSGVO).", "",
        f"Markentrix · {f['name']}", "", KI_HINWEIS])


def entwurf_kunde(p: dict, f: dict, kunde: dict | None = None) -> str:
    """Mitteilung an den Kunden (Verantwortlichen) nach Art. 33 Abs. 2 und dem Datenschutz-Vertrag."""
    name = kunde["firma"] if kunde else "[Firma]"
    return "\n".join([
        f"Betreff: Mitteilung über einen Datenschutzvorfall bei Markentrix ({p['bezeichnung']})", "",
        f"Guten Tag {name},", "",
        "wir müssen Sie über einen Vorfall informieren, der personenbezogene Daten betrifft, die wir in Ihrem Auftrag verarbeiten.", "",
        f"Was ist passiert: {_feld(p['beschreibung'], 'bitte beschreiben')}",
        f"Seit wann bekannt: {_d(p['bekannt_seit'])}",
        f"Betroffene Daten: {_feld(p['daten_arten'], 'bitte ergänzen')}",
        f"Ungefähre Zahl betroffener Personen: {p['personen_ca'] if p['personen_ca'] is not None else '[bitte ergänzen]'}",
        f"Was wir getan haben: {_feld(p['massnahmen'], 'bitte ergänzen')}", "",
        "Ob eine Meldung an die Aufsichtsbehörde oder eine Information der Betroffenen nötig ist, entscheiden Sie als Verantwortlicher. Die Meldefrist von 72 Stunden "
        "beginnt für Sie mit Ihrer Kenntnis. Wir unterstützen Sie mit allen Angaben, die wir haben.", "",
        f"Ansprechpartner bei uns: {_feld(f['inhaber'], 'Name')}, {_feld(f['email'], 'E-Mail')}, {_feld(f['telefon'], 'Telefon')}", "",
        "Ihr Markentrix-Team", "", KI_HINWEIS])


def lauf(cfg_=None) -> int:
    """Jede Minute: meldet den Admins offene Fälle, deren Frist bald abläuft (einmal) und abgelaufen ist (einmal)."""
    with tx("system") as cur:
        cur.execute("SELECT * FROM datenpannen WHERE abgeschlossen_am IS NULL")
        offen = [p for p in cur.fetchall() if not uhr_gestoppt(p)]
        todo = []
        for p in offen:
            s = stand(p)
            if s["ampel"] == "rot" and not p["ueberfaellig_gemeldet_am"]:
                todo.append((p, "ueberfaellig", "Meldefrist überschritten"))
            elif s["ampel"] == "gelb" and not p["bald_gemeldet_am"]:
                todo.append((p, "bald", "Meldefrist läuft bald ab"))
        for p, art, _ in todo:
            cur.execute(f"UPDATE datenpannen SET {art}_gemeldet_am=now() WHERE id=%s", (p["id"],))
        admins = push.admins(cur) if todo else []
    for p, _, titel in todo:
        push.senden(admins, titel, p["bezeichnung"], "/admin#datenpannen", tag="panne-" + str(p["id"]))
    return len(todo)


def firma_daten() -> dict:
    return rechtstexte.firma_system()
