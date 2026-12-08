"""Reaktionszeiten (SLA) für Kundenanfragen: Frist in Arbeitsstunden (Mo bis Fr), Ampel, Auswertung, Alarm vor Ablauf, optional Zeile im Monatsbericht.
Gemessen wird immer (nur intern sichtbar). Alarm und Monatsbericht sind Standard aus. Eine Zusage an Kunden ist eine Vertragsfrage (Anwalt)."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import einstellungen, push
from .db import tx

TZ = ZoneInfo("Europe/Berlin")
STANDARD = {"alarm": False, "im_bericht": False, "stunden_standard": 8, "pakete": {}, "von": 8, "bis": 17, "alarm_vorlauf_min": 120}


def cfg(cur) -> dict:
    return {**STANDARD, **(einstellungen.lesen(cur, "sla") or {})}


def frist(start: datetime, stunden: float, von: int = 8, bis: int = 17) -> datetime:
    """Zeitpunkt, an dem `stunden` Arbeitsstunden (Mo bis Fr, von bis bis Uhr, Berlin) nach `start` verbraucht sind."""
    t = start.astimezone(TZ)
    rest = timedelta(hours=stunden)
    for _ in range(400):
        if t.weekday() >= 5 or t.hour >= bis:
            t = (t + timedelta(days=1)).replace(hour=von, minute=0, second=0, microsecond=0)
            continue
        if t.hour < von:
            t = t.replace(hour=von, minute=0, second=0, microsecond=0)
        ende = t.replace(hour=bis, minute=0, second=0, microsecond=0)
        if ende - t >= rest:
            return t + rest
        rest -= ende - t
        t = ende
    return t


def stunden_fuer(c: dict, paket) -> float:
    return float((c.get("pakete") or {}).get(paket or "", c["stunden_standard"]))


def _zeilen(cur, c: dict, bedingung: str, args=()) -> list:
    cur.execute(f"""SELECT t.id, t.betreff, t.erstellt_am, t.erste_antwort_am, t.sla_gemeldet_am, k.id AS kunden_id, k.firma, k.paket_code
                    FROM tickets t JOIN kunden k ON k.id=t.kunden_id WHERE {bedingung}""", args)
    out = []
    for r in cur.fetchall():
        h = stunden_fuer(c, r["paket_code"])
        r["frist"] = frist(r["erstellt_am"], h, int(c["von"]), int(c["bis"]))
        r["stunden"] = h
        out.append(r)
    return out


def offene(cur, c: dict | None = None) -> list:
    """Anfragen des Kunden, die noch keine erste Antwort haben, mit Frist und Ampel."""
    c = c or cfg(cur)
    jetzt = datetime.now(timezone.utc)
    z = _zeilen(cur, c, "t.status<>'erledigt' AND t.erste_antwort_am IS NULL AND t.letzte_nachricht_von='kunde' AND k.status IN ('aktiv','onboarding','pausiert')")
    for r in z:
        rest = (r["frist"] - jetzt).total_seconds() / 60
        r["rest_min"] = round(rest)
        gesamt = max(1.0, r["stunden"] * 60)
        r["ampel"] = "rot" if rest < 0 else "gelb" if rest < min(120, gesamt / 2) else "gruen"
    return sorted(z, key=lambda r: r["frist"])


def auswertung(cur, c: dict | None = None, von: date | None = None, bis: date | None = None) -> dict:
    """Erste Antworten im Zeitraum: wie viele innerhalb der Frist waren."""
    c = c or cfg(cur)
    bis = bis or date.today() + timedelta(days=1)
    von = von or bis - timedelta(days=91)
    z = _zeilen(cur, c, "t.erste_antwort_am >= %s AND t.erste_antwort_am < %s", (von, bis))
    ok = sum(1 for r in z if r["erste_antwort_am"] <= r["frist"])
    return {"anzahl": len(z), "in_frist": ok, "quote": round(100 * ok / len(z)) if z else None}


def kunde_auswertung(cur, kid, von: date, bis: date) -> dict:
    c = cfg(cur)
    z = _zeilen(cur, c, "t.kunden_id=%s AND t.erste_antwort_am >= %s AND t.erste_antwort_am < %s", (kid, von, bis))
    ok = sum(1 for r in z if r["erste_antwort_am"] <= r["frist"])
    return {"anzahl": len(z), "in_frist": ok}


def lauf(cfg_=None) -> int:
    """Jede Minute: meldet den Admins Anfragen, deren Frist bald abläuft oder abgelaufen ist (nur wenn eingeschaltet, je Anfrage einmal)."""
    with tx("system") as cur:
        c = cfg(cur)
        if not c["alarm"]:
            return 0
        jetzt = datetime.now(timezone.utc)
        faellig = [r for r in offene(cur, c) if not r["sla_gemeldet_am"] and r["rest_min"] <= int(c["alarm_vorlauf_min"])]
        if not faellig:
            return 0
        cur.execute("UPDATE tickets SET sla_gemeldet_am=%s WHERE id = ANY(%s)", (jetzt, [r["id"] for r in faellig]))
        admins = push.admins(cur)
    for r in faellig[:5]:
        push.senden(admins, "Antwortfrist läuft ab" if r["rest_min"] >= 0 else "Antwortfrist überschritten", f"{r['firma']}: {r['betreff']}", "/admin#postfach", tag="sla-" + str(r["id"]))
    return len(faellig)
