"""Kalender-Rechenwerk: wiederkehrende Termine auflösen (Berliner Ortszeit, Sommerzeit bleibt korrekt) und iCalendar-Text erzeugen."""
from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Berlin")
MAX_VORKOMMEN = 800
REGELN = ("taeglich", "woechentlich", "monatlich", "jaehrlich")
RRULE = {"taeglich": "DAILY", "woechentlich": "WEEKLY", "monatlich": "MONTHLY", "jaehrlich": "YEARLY"}


def _datum(start: date, regel: str, k: int) -> date | None:
    """Der k-te Termin der Serie; None, wenn es den Tag nicht gibt (z. B. 31. im April, 29.2. im Nicht-Schaltjahr)."""
    if regel == "taeglich":
        return start + timedelta(days=k)
    if regel == "woechentlich":
        return start + timedelta(weeks=k)
    if regel == "monatlich":
        m = start.month - 1 + k
        j, mo = start.year + m // 12, m % 12 + 1
        return date(j, mo, start.day) if start.day <= monthrange(j, mo)[1] else None
    j = start.year + k
    return date(j, start.month, start.day) if (start.month, start.day) != (2, 29) or monthrange(j, 2)[1] == 29 else None


def vorkommen(e: dict, von: datetime, bis: datetime, ohne_original: bool = False) -> list[tuple[datetime, datetime]]:
    """Alle Termine des Eintrags, die [von, bis) berühren (UTC). Ohne Wiederholung nur der Eintrag selbst."""
    s, en = e["start"], e["ende"]
    regel = e.get("wiederholung")
    if not regel:
        return [] if ohne_original else ([(s, en)] if s < bis and en > von else [])
    ls = s.astimezone(TZ)
    tage = (en.astimezone(TZ).date() - ls.date()).days if e.get("ganztag") else None
    dauer = en - s
    letzte = e.get("wiederholung_bis")
    out = []
    k = 0
    while k < MAX_VORKOMMEN * 3 and len(out) < MAX_VORKOMMEN:
        tag = _datum(ls.date(), regel, k)
        k += 1
        if tag is None:
            continue
        if letzte and tag > letzte:
            break
        a = datetime.combine(tag, ls.time() if not e.get("ganztag") else time(0), TZ).astimezone(timezone.utc)
        if a >= bis:
            break
        z = (datetime.combine(tag + timedelta(days=tage), time(0), TZ).astimezone(timezone.utc)) if e.get("ganztag") else a + dauer
        if z > von and not (ohne_original and a == s):
            out.append((a, z))
    return out


def _falten(zeile: str) -> str:
    roh, teile = zeile.encode(), []
    while len(roh) > 74:
        schnitt = 74
        while schnitt > 0 and (roh[schnitt] & 0xC0) == 0x80:
            schnitt -= 1
        teile.append(roh[:schnitt].decode())
        roh = b" " + roh[schnitt:]
    teile.append(roh.decode())
    return "\r\n".join(teile)


def text(s) -> str:
    return str(s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")


def _utc(d: datetime) -> str:
    return d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ics(name: str, ereignisse: list[dict], methode: str = "PUBLISH", organizer: str | None = None, teilnehmer: str | None = None) -> bytes:
    """ereignisse: {uid, titel, start, ende, ganztag, ort, notiz, url, sequenz, abgesagt}. Ganztägige Termine als DATE (Ende exklusiv)."""
    jetzt = _utc(datetime.now(timezone.utc))
    z = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Markentrix//Portal//DE", "CALSCALE:GREGORIAN", f"METHOD:{methode}", f"X-WR-CALNAME:{text(name)}"]
    for e in ereignisse:
        z += ["BEGIN:VEVENT", f"UID:{e['uid']}@markentrix", f"DTSTAMP:{jetzt}", f"SEQUENCE:{e.get('sequenz', 0)}"]
        if e.get("ganztag"):
            z += [f"DTSTART;VALUE=DATE:{e['start'].astimezone(TZ):%Y%m%d}", f"DTEND;VALUE=DATE:{e['ende'].astimezone(TZ):%Y%m%d}"]
        else:
            z += [f"DTSTART:{_utc(e['start'])}", f"DTEND:{_utc(e['ende'])}"]
        z.append(f"SUMMARY:{text(e['titel'])}")
        for feld, wert in (("LOCATION", e.get("ort")), ("DESCRIPTION", e.get("notiz")), ("URL", e.get("url"))):
            if wert:
                z.append(f"{feld}:{text(wert) if feld != 'URL' else wert}")
        if e.get("rrule"):
            z.append("RRULE:" + e["rrule"])
        if organizer:
            z.append(f"ORGANIZER;CN=Markentrix:mailto:{organizer}")
        if teilnehmer:
            z.append(f"ATTENDEE;CN={text(teilnehmer)};RSVP=FALSE;PARTSTAT=NEEDS-ACTION:mailto:{teilnehmer}")
        z += ["STATUS:" + ("CANCELLED" if e.get("abgesagt") else "CONFIRMED"), "END:VEVENT"]
    z.append("END:VCALENDAR")
    return ("\r\n".join(_falten(x) for x in z) + "\r\n").encode()
