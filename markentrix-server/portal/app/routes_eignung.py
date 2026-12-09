"""Fragebogen für neue Vertriebler (Setter oder Closer) und Einführung ins Portal.
Der Fragebogen fragt nach Verhalten in echten Situationen, nicht nach Selbsteinschätzung. Die Punkte der Antworten verlassen den Server nie.
Das Ergebnis ist ein Vorschlag; die Rolle setzt der Admin."""
import random

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import rollenstart, verpflichtung
from .db import tx
from .eignung_fragen import ANZAHL, FRAGEN, INTRO, MAX, MAX_V1, NEIGUNG, VERSION, VORSCHLAG_TEXT, WUNSCH, bewerten, vorschlag
from .routes_zusammenarbeit import admin_empfaenger
from .security import audit, require_admin, require_vertrieb

vertrieb = APIRouter(prefix="/api/vertrieb")
admin = APIRouter(prefix="/api/admin/vertrieb/partner")

_FRAGEN_ALL = {f["id"]: {o for o, _, _ in f["optionen"]} for f in FRAGEN} | {n["id"]: {o for o, _, _ in n["optionen"]} for n in NEIGUNG} | {WUNSCH["id"]: {o for o, _ in WUNSCH["optionen"]}}


def fragen_fuer(pid: str) -> list:
    """Fragen ohne Punkte. Teil 1 (Neigung) zuerst, dann die Situationen, am Ende der Wunsch.
    Antwortreihenfolge je Person fest gemischt, damit kein einheitliches Lösungsblatt entsteht."""
    def mische(liste, teil, schluessel):
        out = []
        for f in liste:
            opt = [{"id": o[0], "text": o[1]} for o in f["optionen"]]
            random.Random(f"{pid}:{f['id']}").shuffle(opt)
            out.append({"id": f["id"], "text": f["text"], "teil": teil, "optionen": opt})
        random.Random(f"{pid}:{schluessel}").shuffle(out)
        return out
    wunsch = [{"id": WUNSCH["id"], "text": WUNSCH["text"], "teil": 3, "optionen": [{"id": o, "text": t} for o, t in WUNSCH["optionen"]]}]
    return mische(NEIGUNG, 1, "n") + mische(FRAGEN, 2, "f") + wunsch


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
            "intro": [{"titel": t, "text": x} for t, x in INTRO], "fragen": [] if e else fragen_fuer(str(pid))}


@vertrieb.post("/eignung")
def abgeben(d: AntwortenIn, user: dict = Depends(require_vertrieb)):
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        verpflichtung.pflicht(cur, pid)
    if set(d.antworten) != set(_FRAGEN_ALL) or any(a not in _FRAGEN_ALL[q] for q, a in d.antworten.items()):
        raise HTTPException(400, f"Bitte beantworte alle {ANZAHL} Fragen.")
    p = bewerten(d.antworten)
    wunsch = d.antworten[WUNSCH["id"]]
    v = vorschlag(p, wunsch)
    with tx("system") as cur:
        cur.execute("SELECT name FROM vertriebspartner WHERE id=%s", (pid,))
        name = cur.fetchone()["name"]
        cur.execute("""INSERT INTO vertrieb_eignung (partner_id, antworten, setter_punkte, closer_punkte, grundlagen_punkte, vorschlag, version, neigung_setter, neigung_closer, wunsch, sicherheit, begruendung)
                       VALUES (%s,%s::jsonb,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (partner_id) DO NOTHING RETURNING partner_id""",
                    (pid, __import__("json").dumps(d.antworten), p["setter"], p["closer"], p["grundlagen"], v["vorschlag"], VERSION, p["neigung_setter"], p["neigung_closer"], wunsch, v["sicherheit"], v["begruendung"]))
        if not cur.fetchone():
            raise HTTPException(409, "Du hast den Fragebogen schon abgegeben.")
        cur.execute("""INSERT INTO aufgaben (kunden_id, titel, zustaendig, faellig_am, quelle, auto_schluessel) VALUES (NULL, %s, %s, current_date, 'auto', %s)
                       ON CONFLICT (auto_schluessel) DO NOTHING""", (f"Fragebogen von {name} auswerten: Vorschlag {VORSCHLAG_TEXT[v['vorschlag']]} ({v['sicherheit']}). Rolle im Partnerprofil bestätigen.", admin_empfaenger(cur), f"eignung-{pid}"))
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
    with tx("system") as cur:
        verpflichtung.pflicht(cur, user["vertriebspartner_id"])
    if set(d.regeln) != {i for i, _ in REGELN}:
        raise HTTPException(400, "Bitte bestätige alle Regeln.")
    falsch = [i + 1 for i, q in enumerate(QUIZ) if d.quiz.get(q["id"]) != q["richtig"]]
    if falsch:
        nummern = " und ".join(str(n) for n in falsch)
        raise HTTPException(400, f"{len(falsch)} von {len(QUIZ)} Antworten stimmen noch nicht (Frage {nummern}). Lies die Hinweise oben noch einmal und versuche es erneut.")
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
        v1 = (e["version"] or 1) == 1
        ant = e["antworten"]
        zeilen = [{"frage": f["text"], "achse": f["achse"], "gewaehlt": next((t for o, t, _ in f["optionen"] if o == ant.get(f["id"])), ""),
                   "punkte": next((p_ for o, _, p_ in f["optionen"] if o == ant.get(f["id"])), 0)} for f in FRAGEN if f["id"] in ant]
        neig = [{"frage": n["text"], "gewaehlt": next((t for o, t, _ in n["optionen"] if o == ant.get(n["id"])), ""), "rolle": next((r for o, _, r in n["optionen"] if o == ant.get(n["id"])), "")} for n in NEIGUNG if n["id"] in ant]
        out.update({"abgegeben_am": e["abgegeben_am"], "version": e["version"] or 1, "max": MAX_V1 if v1 else MAX, "setter": e["setter_punkte"], "closer": e["closer_punkte"], "grundlagen": e["grundlagen_punkte"],
                    "neigung_setter": e["neigung_setter"], "neigung_closer": e["neigung_closer"], "wunsch": e["wunsch"], "sicherheit": e["sicherheit"], "begruendung": e["begruendung"],
                    "vorschlag": e["vorschlag"], "vorschlag_text": VORSCHLAG_TEXT[e["vorschlag"]], "bestaetigt_rolle": e["bestaetigt_rolle"], "antworten": zeilen, "neigung": neig})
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
        rollenstart.nachricht(cur, pid, d.rolle)
    return {"ok": True}


@admin.post("/{pid}/eignung/zuruecksetzen")
def zuruecksetzen(pid: str, user: dict = Depends(require_admin)):
    """Fragebogen löschen, damit er noch einmal ausgefüllt werden kann."""
    with tx("admin") as cur:
        cur.execute("DELETE FROM vertrieb_eignung WHERE partner_id=%s", (pid,))
        audit(cur, user, "eignung_zurueck", None, {"partner": pid})
    return {"ok": True}
