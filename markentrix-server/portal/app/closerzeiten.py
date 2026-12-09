"""Eigene Sperrzeiten der Closer (wiederkehrend je Wochentag, z. B. Mittagspause) und die Prüfung, ob ein Gespräch hineinfällt.
Gespeichert als Liste {tage: [1..7], von: "HH:MM", bis: "HH:MM"} (1 = Montag). Abwesenheit (Urlaub) bleibt getrennt in vertriebspartner.abwesend_von/bis."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Berlin")
_ZEIT = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
MAX_EINTRAEGE = 14


def pruefen(liste) -> list[dict]:
    """Prüft und bereinigt die Eingabe. Wirft ValueError mit verständlicher Meldung."""
    if not isinstance(liste, list) or len(liste) > MAX_EINTRAEGE:
        raise ValueError(f"Höchstens {MAX_EINTRAEGE} Sperrzeiten.")
    aus = []
    for e in liste:
        if not isinstance(e, dict):
            raise ValueError("Ungültige Sperrzeit.")
        tage = sorted({int(t) for t in (e.get("tage") or []) if str(t).isdigit() and 1 <= int(t) <= 7})
        von, bis = str(e.get("von") or ""), str(e.get("bis") or "")
        if not tage:
            raise ValueError("Bitte mindestens einen Wochentag wählen.")
        if not (_ZEIT.match(von) and _ZEIT.match(bis)) or von >= bis:
            raise ValueError("Uhrzeiten bitte als HH:MM, Beginn vor Ende.")
        aus.append({"tage": tage, "von": von, "bis": bis})
    return aus


def beschreibung(e: dict) -> str:
    namen = {1: "Mo", 2: "Di", 3: "Mi", 4: "Do", 5: "Fr", 6: "Sa", 7: "So"}
    return f"{', '.join(namen[t] for t in e['tage'])} {e['von']}–{e['bis']}"


def gesperrt(sperrzeiten, start: datetime, ende: datetime) -> bool:
    """True, wenn das Gespräch (start bis ende) in eine Sperrzeit fällt (Berliner Zeit)."""
    s, e = start.astimezone(TZ), ende.astimezone(TZ)
    tag = s.isoweekday()
    for z in sperrzeiten or []:
        if tag in z.get("tage", []) and s.strftime("%H:%M") < z["bis"] and (e.strftime("%H:%M") > z["von"] or e.date() != s.date()):
            return True
    return False
