"""Persönlicher Start nach der Rollenvergabe: Nachricht an den Vertriebler und der Wochenplan „Deine erste Woche“.
Der Plan richtet sich nach der Rolle und zählt nur, was im Portal wirklich festgehalten wurde."""
from . import push

TITEL = {"setter": "Setter", "closer": "Closer", "beides": "Setter und Closer"}
BESCHREIBUNG = {"setter": "Du rufst Betriebe an und vereinbarst Termine für die Erstgespräche.",
                "closer": "Du führst die Erst- und Abschlussgespräche und erstellst die Angebote.",
                "beides": "Du rufst an und führst auch die Gespräche bis zum Angebot."}
FENSTER_TAGE = 14


def nachricht(cur, pid, rolle: str) -> None:
    """Glocke und Push an den Vertriebler, sobald der Admin die Rolle bestätigt hat."""
    ids = push.partner(cur, pid)
    if ids and rolle in TITEL:
        push.senden(ids, f"Deine Rolle steht: {TITEL[rolle]}", "Unter „Heute“ siehst du deine erste Woche mit kleinen Schritten.", "/vertrieb#heute", "rolle")


def _zahl(cur, sql: str, pid) -> int:
    cur.execute(sql, (pid,))
    return list(cur.fetchone().values())[0]


def plan(cur, pid) -> dict | None:
    """Wochenplan der ersten 14 Tage nach der Rollenbestätigung (ohne Fragebogen: ab Anlage). None, wenn nicht mehr nötig."""
    cur.execute("""SELECT v.unterrolle, v.uebung_am, v.leitfaden_gelesen_am, coalesce(e.bestaetigt_am, v.erstellt_am) AS start, e.sicherheit, e.bestaetigt_rolle,
                          (now() - coalesce(e.bestaetigt_am, v.erstellt_am)) AS alter
                   FROM vertriebspartner v LEFT JOIN vertrieb_eignung e ON e.partner_id=v.id WHERE v.id=%s AND v.status='aktiv'""", (pid,))
    p = cur.fetchone()
    if not p or p["unterrolle"] not in TITEL or p["alter"].days >= FENSTER_TAGE:
        return None
    rolle = p["unterrolle"]
    anrufe = _zahl(cur, "SELECT count(*) FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id WHERE l.vertriebspartner_id=%s AND a.art='anruf'", pid)
    termine = _zahl(cur, "SELECT count(*) FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id WHERE l.vertriebspartner_id=%s AND a.art='termin'", pid)
    angebote = _zahl(cur, "SELECT count(*) FROM angebotsanfragen WHERE vertriebspartner_id=%s", pid)
    feedback = _zahl(cur, "SELECT count(*) FROM vertrieb_feedback WHERE partner_id=%s", pid)
    punkte = [{"text": "Übungsmodus durchspielen", "tag": "Tag 1", "erledigt": bool(p["uebung_am"]), "link": "#uebung"}]
    if rolle in ("setter", "beides"):
        punkte += [{"text": f"Die ersten 10 Anrufe mit dem Leitfaden ({min(anrufe, 10)} von 10)", "tag": "Tag 2", "erledigt": anrufe >= 10, "link": "#heute"},
                   {"text": "Den ersten Termin vereinbaren", "tag": "Tag 3", "erledigt": termine >= 1, "link": "#leads"}]
    if rolle in ("closer", "beides"):
        punkte += [{"text": "Den Telefonleitfaden lesen", "tag": "Tag 2", "erledigt": bool(p["leitfaden_gelesen_am"]), "link": "#leitfaden"},
                   {"text": "Das erste Angebot anfragen", "tag": "Tag 3", "erledigt": angebote >= 1, "link": "#leads"}]
    punkte.append({"text": "Erstes Feedback von Markentrix bekommen", "tag": "Tag 5", "erledigt": feedback >= 1, "link": "#heute"})
    warum = ("Das passt zu deinen Antworten im Fragebogen." if p["bestaetigt_rolle"] and p["sicherheit"] == "eindeutig"
             else "Wir starten so und schauen nach den ersten Wochen gemeinsam, ob es gut passt.")
    return {"rolle": rolle, "titel": f"Du startest als {TITEL[rolle]}", "text": BESCHREIBUNG[rolle] + " " + warum, "tag": p["alter"].days + 1,
            "punkte": punkte, "fertig": all(x["erledigt"] for x in punkte)}
