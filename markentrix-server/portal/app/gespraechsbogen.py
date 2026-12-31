"""Gesprächsbogen: sechs feste Fragen, die bei jedem Lead im Portal stehen. Fragen, Nachfragen und Zahlenfelder gibt es nur hier (eine Quelle);
die Oberfläche baut sich daraus auf. Gespeichert wird je Lead ein Block mit Antworten."""
from fastapi import HTTPException

FRAGEN = [
    {"id": "verlust", "titel": "Verlust", "frage": "Wenn bei Ihnen eine Anfrage nicht sofort beantwortet wird: Was passiert damit, und wie oft kommt das in einer normalen Woche vor?",
     "nachfrage": None, "zahlen": [{"id": "A", "label": "Wert A", "hinweis": "Anfragen pro Woche, die nicht sofort beantwortet werden", "einheit": "pro Woche"}],
     "auswahl": {"id": "kanal", "label": "Kanal", "optionen": ["Telefon", "E-Mail", "WhatsApp", "Kontaktformular", "Instagram/Facebook", "Persönlich vor Ort", "Mehrere"]}},
    {"id": "wert", "titel": "Wert", "frage": "Was ist ein typischer Auftrag oder Kunde wert, und wie viele echte Anfragen davon kommen pro Woche?",
     "nachfrage": "Was bleibt davon bei Ihnen als Gewinn hängen?",
     "zahlen": [{"id": "W", "label": "Wert W", "hinweis": "Wert eines typischen Auftrags oder Kunden", "einheit": "€"},
                {"id": "q", "label": "Wert q", "hinweis": "Echte Anfragen pro Woche", "einheit": "pro Woche"},
                {"id": "r", "label": "Wert r", "hinweis": "Was davon als Gewinn bleibt", "einheit": "%"}]},
    {"id": "auffindbarkeit", "titel": "Auffindbarkeit", "frage": "Woher kommen Ihre besten Kunden, und was sehen die, wenn sie Sie vorher googeln?", "nachfrage": None, "zahlen": []},
    {"id": "ablauf", "titel": "Ablauf", "frage": "Wer nimmt bei Ihnen Anfragen an, wann ist diese Person nicht erreichbar, und wo landen Termine?", "nachfrage": None, "zahlen": []},
    {"id": "ziel", "titel": "Ziel", "frage": "Was soll in sechs Monaten bei Ihnen anders sein, damit sich dieses Gespräch gelohnt hat?", "nachfrage": "Woran würden Sie das merken?", "zahlen": []},
    {"id": "entscheidung", "titel": "Entscheidung", "frage": "Wer entscheidet außer Ihnen mit, und was müsste passieren, damit Sie in den nächsten zwei Wochen entscheiden können?",
     "nachfrage": "Was hat Sie bisher davon abgehalten?", "zahlen": []},
    {"id": "rahmen", "titel": "Rahmen", "frage": "Warum beschäftigt Sie das gerade jetzt, bis wann soll sich etwas tun, und gibt es einen Rahmen, in dem Sie dafür investieren würden? (Nur, wenn es im Gespräch passt.)", "nachfrage": None, "zahlen": []},
]
# Herkunft einer Angabe: vom Interessenten bestätigt (Standard, sobald etwas eingetragen ist), Einschätzung des Setters oder noch zu klären
QUELLEN = ("bestaetigt", "einschaetzung", "offen")
QUELLEN_TEXT = {"bestaetigt": "Vom Interessenten bestätigt", "einschaetzung": "Einschätzung des Setters", "offen": "Noch zu klären"}
UEBERGABE = [
    {"id": "u_gesehen", "label": "Das habe ich gesehen", "hinweis": "Der eine konkrete Satz aus dem Zwei-Minuten-Check"},
    {"id": "u_zitate", "label": "Das hat er gesagt", "hinweis": "Zwei bis drei Zitate in seinen Worten, z. B. „Abends geht keiner ran“"},
    {"id": "u_einwaende", "label": "Einwände", "hinweis": "Welche kamen, wie wurden sie beantwortet"},
    {"id": "u_hinweise", "label": "Hinweise", "hinweis": "Wer entscheidet, Vorlieben, Stolpersteine"},
    {"id": "u_ansprechpartner", "label": "Funktion und Rolle bei der Entscheidung", "hinweis": "Wer ist der Ansprechpartner, entscheidet er allein?"},
    {"id": "u_zusagen", "label": "Intern bestätigte Zusagen", "hinweis": "Nur was intern ausdrücklich freigegeben ist (z. B. Sonderwunsch, Termin, Umfang). Wird mit der Übergabe an die Umsetzung in die Kundenakte übernommen"},
    {"id": "u_leistung", "label": "Vermuteter Leistungsbereich", "hinweis": "Nur eine vorläufige Einordnung, der Closer prüft sie"},
]
MAX_TEXT = 2000
PFLICHT = ["verlust", "wert", "entscheidung"]   # ohne diese drei kann der Closer nicht sinnvoll einsteigen; die übrigen drei sind freiwillig
for _f in FRAGEN:
    _f["pflicht"] = _f["id"] in PFLICHT
_ZAHLEN = {z["id"]: z for f in FRAGEN for z in f["zahlen"]}
_KANAL = next(f["auswahl"] for f in FRAGEN if f.get("auswahl"))["optionen"]


def pruefen(roh: dict) -> dict:
    """Nimmt nur bekannte Felder an. Texte höchstens 2.000 Zeichen, Zahlen nicht negativ (r höchstens 100), leere Felder entfallen."""
    if not isinstance(roh, dict):
        raise HTTPException(422, "Ungültige Angaben.")
    sauber: dict = {}
    for f in FRAGEN:
        i = f["id"]
        q = roh.get(i + "_quelle")
        if q not in (None, ""):
            if q not in QUELLEN:
                raise HTTPException(422, "Unbekannte Herkunft der Angabe.")
            sauber[i + "_quelle"] = q
        for schluessel in (i, i + "_nach"):
            v = roh.get(schluessel)
            if v is None or v == "":
                continue
            if schluessel.endswith("_nach") and not f["nachfrage"]:
                raise HTTPException(422, "Unbekanntes Feld: " + schluessel)
            if not isinstance(v, str):
                raise HTTPException(422, "Die Antwort muss Text sein.")
            v = v.replace("\x00", "").strip()
            if len(v) > MAX_TEXT:
                raise HTTPException(422, f"Die Antwort „{f['titel']}“ ist zu lang (höchstens {MAX_TEXT} Zeichen).")
            if v:
                sauber[schluessel] = v
    for k, v in roh.items():
        if k in _ZAHLEN:
            if v is None or v == "":
                continue
            try:
                z = float(str(v).replace(",", "."))
            except ValueError:
                raise HTTPException(422, f"{_ZAHLEN[k]['label']}: Bitte eine Zahl eingeben.")
            if not (0 <= z <= 1_000_000_000) or (k == "r" and z > 100):
                raise HTTPException(422, f"{_ZAHLEN[k]['label']}: Bitte eine Zahl zwischen 0 und {'100' if k == 'r' else '1.000.000.000'} eingeben.")
            sauber[k] = int(z) if z == int(z) else round(z, 2)
    for u in UEBERGABE:
        v = roh.get(u["id"])
        if v is None or v == "":
            continue
        if not isinstance(v, str):
            raise HTTPException(422, "Die Antwort muss Text sein.")
        v = v.replace("\x00", "").strip()
        if len(v) > MAX_TEXT:
            raise HTTPException(422, f"„{u['label']}“ ist zu lang (höchstens {MAX_TEXT} Zeichen).")
        if v:
            sauber[u["id"]] = v
    kanal = roh.get("kanal")
    if kanal:
        if kanal not in _KANAL:
            raise HTTPException(422, "Unbekannter Kanal.")
        sauber["kanal"] = kanal
    unbekannt = [k for k in roh if k not in sauber and k not in {f["id"] for f in FRAGEN} | {f["id"] + "_nach" for f in FRAGEN} | {f["id"] + "_quelle" for f in FRAGEN} | set(_ZAHLEN) | {"kanal"} | {u["id"] for u in UEBERGABE}]
    if unbekannt:
        raise HTTPException(422, "Unbekanntes Feld: " + unbekannt[0])
    return sauber


def fehlende(a: dict) -> list:
    """Titel der Pflichtfragen, die noch keine Antwort haben (Text oder eine der Zahlen)."""
    fehlt = []
    for f in FRAGEN:
        if f["id"] in PFLICHT and not (str(a.get(f["id"]) or "").strip() or any(a.get(z["id"]) not in (None, "") for z in f["zahlen"])):
            fehlt.append(f["titel"])
    return fehlt


def beantwortet(a: dict) -> int:
    """Wie viele der sechs Fragen haben eine Antwort (Text oder Zahl)."""
    n = 0
    for f in FRAGEN:
        if a.get(f["id"]) or any(a.get(z["id"]) not in (None, "") for z in f["zahlen"]) or (f.get("auswahl") and a.get("kanal")):
            n += 1
    return n


def lesen(cur, lid: str) -> dict:
    cur.execute("SELECT antworten, geaendert_am, geaendert_von FROM lead_gespraechsbogen WHERE lead_id=%s", (lid,))
    r = cur.fetchone()
    a = (r["antworten"] if r else {}) or {}
    return {"fragen": FRAGEN, "uebergabe": UEBERGABE, "antworten": a, "beantwortet": beantwortet(a), "pflicht": PFLICHT, "fehlt": fehlende(a), "quellen": QUELLEN_TEXT, "geaendert_am": r["geaendert_am"].isoformat() if r else None, "geaendert_von": r["geaendert_von"] if r else None}


def speichern(cur, lid: str, roh: dict, von: str) -> dict:
    a = pruefen(roh)
    cur.execute("""INSERT INTO lead_gespraechsbogen (lead_id, antworten, geaendert_von) VALUES (%s,%s::jsonb,%s)
                   ON CONFLICT (lead_id) DO UPDATE SET antworten=EXCLUDED.antworten, geaendert_am=now(), geaendert_von=EXCLUDED.geaendert_von""",
                (lid, __import__("json").dumps(a), von))
    return {"ok": True, "beantwortet": beantwortet(a)}
