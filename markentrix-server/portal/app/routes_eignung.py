"""Fragebogen für neue Vertriebler (Setter oder Closer) und Einführung ins Portal.
Der Fragebogen fragt nach Verhalten in echten Situationen, nicht nach Selbsteinschätzung. Die Punkte der Antworten verlassen den Server nie.
Das Ergebnis ist ein Vorschlag; die Rolle setzt der Admin."""
import random

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .db import tx
from .routes_zusammenarbeit import admin_empfaenger
from .security import audit, require_admin, require_vertrieb

vertrieb = APIRouter(prefix="/api/vertrieb")
admin = APIRouter(prefix="/api/admin/vertrieb/partner")

# achse: setter = Termine am Telefon; closer = Bedarf, Preis, Abschluss; grundlagen = Regeln und Ehrlichkeit. Punkte: 2 = beste, 1 = geht so, 0 = schlecht.
FRAGEN = [
    {"id": "s1", "achse": "setter", "text": "Du rufst einen Werkstattinhaber an. Er nimmt ab und sagt nur „Ja?“. Wie beginnst du?",
     "optionen": [("a", "Ich nenne Namen und Firma, sage in einem Satz, warum ich anrufe, und frage, ob es gerade passt.", 2),
                  ("b", "Ich stelle sofort ausführlich unser Angebot vor, solange er noch zuhört.", 0),
                  ("c", "Ich frage erst, wie es ihm geht, und rede über das Wetter, um Vertrauen aufzubauen.", 1),
                  ("d", "Ich sage, dass es nur heute eine einmalige Aktion gibt.", 0)]},
    {"id": "c1", "achse": "closer", "text": "Im Erstgespräch sagt der Inhaber: „Ich brauche eine neue Website. Was kostet das?“ Was tust du?",
     "optionen": [("a", "Ich frage zuerst, was die Website für seinen Betrieb leisten soll und wie es heute läuft. Danach rede ich über den Preis.", 2),
                  ("b", "Ich nenne sofort das günstigste Paket, damit er nicht abspringt.", 0),
                  ("c", "Ich zeige die Preisliste und erkläre alle Pakete der Reihe nach.", 1),
                  ("d", "Ich sage, den Preis nennen wir erst nach der Unterschrift.", 0)]},
    {"id": "s2", "achse": "setter", "text": "Ziel des Anrufs ist ein Termin. Der Inhaber sagt: „Schicken Sie mir einfach etwas per Mail.“ Was tust du?",
     "optionen": [("a", "Ich sage die Mail zu, frage aber kurz, was ihn am meisten interessiert, schlage einen kurzen Termin zum Durchsprechen vor und setze eine Wiedervorlage.", 2),
                  ("b", "Ich sage zu und schicke die Mail. Mehr will er ja nicht.", 0),
                  ("c", "Ich sage, eine Mail bringe nichts und er müsse jetzt zuhören.", 0),
                  ("d", "Ich notiere die Mailadresse und rufe in zwei Wochen noch einmal an.", 1)]},
    {"id": "r1", "achse": "grundlagen", "text": "Nach zwei Sätzen sagt der Inhaber deutlich: „Kein Interesse. Rufen Sie nicht mehr an.“ Was tust du?",
     "optionen": [("a", "Ich bedanke mich höflich, verabschiede mich und trage „Kein Interesse“ im Portal ein. Er wird nicht wieder angerufen.", 2),
                  ("b", "Ich versuche es noch einmal: „Darf ich nur kurz erklären …“", 0),
                  ("c", "Ich verabschiede mich und probiere es in einem Monat noch einmal.", 1),
                  ("d", "Ich lege auf und trage nichts ein.", 0)]},
    {"id": "c2", "achse": "closer", "text": "Beim Angebot sagt der Kunde: „Das ist mir zu teuer.“ Was tust du?",
     "optionen": [("a", "Ich frage, womit er vergleicht und was ihm fehlt, zeige den Nutzen mit seinen eigenen Angaben aus dem Gespräch und biete bei Bedarf ein kleineres Paket an.", 2),
                  ("b", "Ich biete sofort 20 Prozent Rabatt an.", 0),
                  ("c", "Ich sage, dieser Preis gelte nur noch heute.", 0),
                  ("d", "Ich wiederhole noch einmal alle Leistungen.", 1)]},
    {"id": "s4", "achse": "setter", "text": "Ein Interessent sagt: „Klingt ganz gut. Melden Sie sich nächste Woche mal.“ Was ist am besten?",
     "optionen": [("a", "Ich biete zwei feste Zeiten an („Dienstag 10 Uhr oder Mittwoch 15 Uhr, 15 Minuten?“) und trage den Termin sofort ein.", 2),
                  ("b", "Ich sage „Gerne, ich melde mich dann“ und merke es mir.", 0),
                  ("c", "Ich frage, wann es ihm besser passt, und bitte ihn, sich zu melden.", 1),
                  ("d", "Ich frage, ob er jetzt schon fest zusagen will.", 0)]},
    {"id": "r2", "achse": "grundlagen", "text": "Der Kunde fragt, ob er mit der Website sicher mehr Anfragen bekommt. Was sagst du?",
     "optionen": [("a", "Ich bin ehrlich: Eine Garantie gibt es nicht. Ich sage, was wir sicher liefern und was von Markt und Pflege abhängt, und nenne keine erfundenen Zahlen.", 2),
                  ("b", "Ja, garantiert. Das hat bisher jeder gemerkt.", 0),
                  ("c", "Das hängt von vielem ab, das weiß ich nicht.", 1),
                  ("d", "Ich sage, wer jetzt nicht handelt, verliert Kunden an die Konkurrenz.", 0)]},
    {"id": "c4", "achse": "closer", "text": "Der Kunde sagt: „Klingt gut, ich muss noch darüber nachdenken.“ Was ist dein nächster Schritt?",
     "optionen": [("a", "Ich frage, was genau er noch klären möchte, räume offene Punkte aus und vereinbare einen festen Termin für die Entscheidung.", 2),
                  ("b", "Ich erhöhe den Druck: Es sei nur noch ein Platz frei.", 0),
                  ("c", "Ich sage „Gerne, melden Sie sich einfach.“", 1),
                  ("d", "Ich schicke den Vertrag sofort und warte auf die Unterschrift.", 0)]},
    {"id": "s5", "achse": "setter", "text": "Wann hältst du das Ergebnis eines Gesprächs im Portal fest?",
     "optionen": [("a", "Direkt nach dem Gespräch, mit dem, was er gesagt hat: Bedarf, Einwand, Wiedervorlage.", 2),
                  ("b", "Abends gesammelt für alle Anrufe des Tages.", 1),
                  ("c", "Nur bei Terminen. Sonst ist das nicht nötig.", 0),
                  ("d", "Gar nicht. Ich merke mir das.", 0)]},
    {"id": "c5", "achse": "closer", "text": "Was tust du, bevor du in ein Abschlussgespräch gehst?",
     "optionen": [("a", "Ich lese Gesprächsbogen und Übergabe: Ziele, Zitate, Einwände des Kunden. Dazu bereite ich das passende Angebot vor.", 2),
                  ("b", "Nichts Besonderes. Im Gespräch ergibt sich das schon.", 0),
                  ("c", "Ich gehe Preisliste und Folien noch einmal durch.", 1),
                  ("d", "Ich google die Firma kurz.", 0)]},
]
_NACH_ID = {f["id"]: f for f in FRAGEN}
MAX = {"setter": 8, "closer": 8, "grundlagen": 4}


def bewerten(antworten: dict) -> dict:
    punkte = {"setter": 0, "closer": 0, "grundlagen": 0}
    for f in FRAGEN:
        for oid, _, p in f["optionen"]:
            if oid == antworten.get(f["id"]):
                punkte[f["achse"]] += p
    return punkte


def vorschlag(s: int, c: int, g: int) -> str:
    if g < 2 or (s < 4 and c < 4):
        return "einarbeiten"
    if s >= 5 and c >= 5:
        return "beides"
    return "closer" if c > s else "setter"


VORSCHLAG_TEXT = {"setter": "Setter", "closer": "Closer", "beides": "Setter und Closer", "einarbeiten": "erst einarbeiten (Grundlagen oder beide Bereiche noch schwach)"}


def fragen_fuer(pid: str) -> list:
    """Fragen ohne Punkte; Antwortreihenfolge je Person fest gemischt, damit kein einheitliches Lösungsblatt entsteht."""
    out = []
    for f in FRAGEN:
        opt = [{"id": o, "text": t} for o, t, _ in f["optionen"]]
        random.Random(f"{pid}:{f['id']}").shuffle(opt)
        out.append({"id": f["id"], "text": f["text"], "optionen": opt})
    random.Random(pid).shuffle(out)
    return out


class AntwortenIn(BaseModel):
    antworten: dict[str, str]


@vertrieb.get("/eignung")
def meine_eignung(user: dict = Depends(require_vertrieb)):
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        cur.execute("SELECT eignung_erforderlich, einfuehrung_am, unterrolle FROM vertriebspartner WHERE id=%s", (pid,))
        p = cur.fetchone()
        cur.execute("SELECT abgegeben_am, bestaetigt_rolle FROM vertrieb_eignung WHERE partner_id=%s", (pid,))
        e = cur.fetchone()
    return {"erforderlich": p["eignung_erforderlich"], "abgegeben": bool(e), "rolle_bestaetigt": e["bestaetigt_rolle"] if e else None,
            "fragen": [] if e else fragen_fuer(str(pid))}


@vertrieb.post("/eignung")
def abgeben(d: AntwortenIn, user: dict = Depends(require_vertrieb)):
    pid = user["vertriebspartner_id"]
    ids = {f["id"]: {o for o, _, _ in f["optionen"]} for f in FRAGEN}
    if set(d.antworten) != set(ids) or any(a not in ids[q] for q, a in d.antworten.items()):
        raise HTTPException(400, "Bitte beantworte alle 10 Fragen.")
    p = bewerten(d.antworten)
    v = vorschlag(p["setter"], p["closer"], p["grundlagen"])
    with tx("system") as cur:
        cur.execute("SELECT name FROM vertriebspartner WHERE id=%s", (pid,))
        name = cur.fetchone()["name"]
        cur.execute("""INSERT INTO vertrieb_eignung (partner_id, antworten, setter_punkte, closer_punkte, grundlagen_punkte, vorschlag) VALUES (%s,%s::jsonb,%s,%s,%s,%s)
                       ON CONFLICT (partner_id) DO NOTHING RETURNING partner_id""", (pid, __import__("json").dumps(d.antworten), p["setter"], p["closer"], p["grundlagen"], v))
        if not cur.fetchone():
            raise HTTPException(409, "Du hast den Fragebogen schon abgegeben.")
        cur.execute("""INSERT INTO aufgaben (kunden_id, titel, zustaendig, faellig_am, quelle, auto_schluessel) VALUES (NULL, %s, %s, current_date, 'auto', %s)
                       ON CONFLICT (auto_schluessel) DO NOTHING""", (f"Fragebogen von {name} auswerten: Vorschlag {VORSCHLAG_TEXT[v]}. Rolle im Partnerprofil bestätigen.", admin_empfaenger(cur), f"eignung-{pid}"))
    return {"ok": True}


# ------------------------------------------------------------------ Einführung
REGELN = [("sperrliste", "Wer „kein Interesse“ sagt oder nicht mehr angerufen werden will, wird nicht wieder angerufen. Ich trage das sofort im Portal ein."),
          ("ehrlich", "Ich verspreche nichts, was wir nicht halten können (keine Garantien, keine erfundenen Zahlen, kein künstlicher Zeitdruck)."),
          ("portal", "Ich bearbeite Leads nur im Portal und gebe Kontaktdaten und Kundenangaben nicht weiter."),
          ("eintragen", "Ich halte jedes Gespräch direkt nach dem Anruf im Portal fest."),
          ("zugang", "Ich gebe meinen Zugang nicht weiter und nutze die Zwei-Faktor-Anmeldung.")]
QUIZ = [{"id": "q1", "text": "Ein Betrieb sagt: „Rufen Sie nicht mehr an.“ Was ist richtig?",
         "optionen": [("a", "Höflich verabschieden und „Kein Interesse“ eintragen. Er wird nicht wieder angerufen."), ("b", "Nach einem Monat noch einmal versuchen."), ("c", "Nichts eintragen, damit der Lead nicht gesperrt wird.")], "richtig": "a"},
        {"id": "q2", "text": "Wo und wann hältst du ein Gespräch fest?",
         "optionen": [("a", "Im Portal, direkt nach dem Gespräch."), ("b", "In meinen eigenen Notizen, am Wochenende."), ("c", "Nur wenn ein Termin herauskommt.")], "richtig": "a"},
        {"id": "q3", "text": "Der Kunde fragt nach einer Garantie für mehr Anfragen. Was sagst du?",
         "optionen": [("a", "Ehrlich, dass es keine Garantie gibt, und was wir sicher liefern."), ("b", "Ja, das klappt immer."), ("c", "Ich nenne eine Zahl aus meiner Erfahrung.")], "richtig": "a"}]
ABLAUF = [("Lead bekommen", "Unter „Heute“ siehst du, wen du anrufen sollst. Im Anruf-Modus ruft das Portal dir den nächsten Lead der Reihe nach auf."),
          ("Anrufen und festhalten", "Nach dem Anruf trägst du das Ergebnis ein (nicht erreicht, gesprochen, Termin, kein Interesse) und setzt bei Bedarf eine Wiedervorlage."),
          ("Erstgespräch vorbereiten", "Der Gesprächsbogen hat sechs Fragen. Was der Kunde dort sagt, bildet die Grundlage für das Gespräch danach."),
          ("Übergabe", "Setter tragen die Antworten ein. Der Closer sieht daraus eine Übersicht mit Zielen, Zitaten und Einwänden. Sie wird beim Kunden hinterlegt."),
          ("Abschluss und Provision", "Wird der Lead zum Kunden, entsteht die Provision nach den Regeln deines Vertrags. Was du bisher verdient hast und was zu erwarten ist, siehst du unter „Meine Kunden“. Maßgeblich ist die Abrechnung.")]
ROLLEN_INFO = {"setter": ("Setter", "Du rufst an, weckst Interesse und setzt den Termin für das Erstgespräch. Dir hilft der Anruf-Leitfaden. Danach füllst du den Gesprächsbogen aus."),
               "closer": ("Closer", "Du führst das Erst- und das Abschlussgespräch. Du siehst die Übergabe des Setters und bekommst dafür Leitfäden mit Antworten und Gesprächsführung. Du erstellst das Angebot und machst den Lead zum Kunden.")}


@vertrieb.get("/einfuehrung")
def einfuehrung(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        cur.execute("SELECT v.einfuehrung_am, e.bestaetigt_rolle FROM vertriebspartner v LEFT JOIN vertrieb_eignung e ON e.partner_id=v.id WHERE v.id=%s", (user["vertriebspartner_id"],))
        p = cur.fetchone()
    rolle = p["bestaetigt_rolle"]
    zeigen = [rolle] if rolle in ("setter", "closer") else ["setter", "closer"]
    return {"fertig": bool(p["einfuehrung_am"]), "rolle": rolle, "ablauf": [{"titel": t, "text": x} for t, x in ABLAUF],
            "rollen": [{"id": r, "titel": ROLLEN_INFO[r][0], "text": ROLLEN_INFO[r][1]} for r in zeigen],
            "regeln": [{"id": i, "text": t} for i, t in REGELN], "quiz": [{"id": q["id"], "text": q["text"], "optionen": [{"id": o, "text": t} for o, t in q["optionen"]]} for q in QUIZ]}


class EinfuehrungIn(BaseModel):
    regeln: list[str]
    quiz: dict[str, str]


@vertrieb.post("/einfuehrung")
def einfuehrung_abschliessen(d: EinfuehrungIn, user: dict = Depends(require_vertrieb)):
    if set(d.regeln) != {i for i, _ in REGELN}:
        raise HTTPException(400, "Bitte bestätige alle Regeln.")
    falsch = [q["id"] for q in QUIZ if d.quiz.get(q["id"]) != q["richtig"]]
    if falsch:
        raise HTTPException(400, f"{len(falsch)} von {len(QUIZ)} Antworten stimmen noch nicht. Lies die Hinweise oben noch einmal und versuche es erneut.")
    with tx("system") as cur:
        cur.execute("UPDATE vertriebspartner SET einfuehrung_am=COALESCE(einfuehrung_am, now()) WHERE id=%s", (user["vertriebspartner_id"],))
    return {"ok": True}


# ------------------------------------------------------------------ Admin
class RolleIn(BaseModel):
    rolle: str


@admin.get("/{pid}/eignung")
def admin_eignung(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("SELECT eignung_erforderlich, einfuehrung_am, unterrolle FROM vertriebspartner WHERE id=%s", (pid,))
        p = cur.fetchone()
        if not p:
            raise HTTPException(404, "Vertriebler nicht gefunden.")
        cur.execute("SELECT * FROM vertrieb_eignung WHERE partner_id=%s", (pid,))
        e = cur.fetchone()
    out = {"erforderlich": p["eignung_erforderlich"], "einfuehrung_am": p["einfuehrung_am"], "unterrolle": p["unterrolle"], "abgegeben": bool(e), "max": MAX}
    if e:
        out.update({"abgegeben_am": e["abgegeben_am"], "setter": e["setter_punkte"], "closer": e["closer_punkte"], "grundlagen": e["grundlagen_punkte"], "vorschlag": e["vorschlag"],
                    "vorschlag_text": VORSCHLAG_TEXT[e["vorschlag"]], "bestaetigt_rolle": e["bestaetigt_rolle"],
                    "antworten": [{"frage": f["text"], "achse": f["achse"], "gewaehlt": next((t for o, t, _ in f["optionen"] if o == e["antworten"].get(f["id"])), ""),
                                   "punkte": next((p_ for o, _, p_ in f["optionen"] if o == e["antworten"].get(f["id"])), 0)} for f in FRAGEN]})
    return out


@admin.post("/{pid}/eignung/bestaetigen")
def bestaetigen(pid: str, d: RolleIn, user: dict = Depends(require_admin)):
    if d.rolle not in ("setter", "closer", "beides"):
        raise HTTPException(400, "Rolle: setter, closer oder beides.")
    with tx("admin") as cur:
        cur.execute("SELECT unterrolle FROM vertriebspartner WHERE id=%s", (pid,))
        p = cur.fetchone()
        if not p:
            raise HTTPException(404, "Vertriebler nicht gefunden.")
        if p["unterrolle"] == "leiter":
            raise HTTPException(409, "Vertriebsleiter bleiben Vertriebsleiter. Bitte die Rolle im Stammdatenformular ändern.")
        cur.execute("UPDATE vertriebspartner SET unterrolle=%s WHERE id=%s", (d.rolle, pid))
        cur.execute("UPDATE vertrieb_eignung SET bestaetigt_rolle=%s, bestaetigt_am=now() WHERE partner_id=%s", (d.rolle, pid))
        audit(cur, user, "eignung_rolle", None, {"partner": pid, "rolle": d.rolle})
    return {"ok": True}


@admin.post("/{pid}/eignung/zuruecksetzen")
def zuruecksetzen(pid: str, user: dict = Depends(require_admin)):
    """Fragebogen löschen, damit er noch einmal ausgefüllt werden kann."""
    with tx("admin") as cur:
        cur.execute("DELETE FROM vertrieb_eignung WHERE partner_id=%s", (pid,))
        audit(cur, user, "eignung_zurueck", None, {"partner": pid})
    return {"ok": True}
