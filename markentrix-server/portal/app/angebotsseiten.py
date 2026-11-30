"""Angebot nach Muster: Prüfung der Seiteninhalte, Platzhalter-Sperre und AGB-Pflicht.
Die Seiteninhalte (Befunde, Rechnung, Stufen, Ablauf …) liegen je Angebot in belege.angebot_inhalt."""
from fastapi import HTTPException

from . import agb

MARKE = "⟦"            # Platzhalter in Vorlagen: ⟦Text⟧ muss vor dem Versand ersetzt werden
_TEXT = {"anrede": 200, "gespraech": 300, "starttermin": 120, "empfehlung_titel": 120, "empfehlung_text": 900, "nicht_enthalten": 900, "zusage": 900,
         "stufen_hinweis": 400, "annahme_text": 600, "befunde_titel": 120, "rechnung_titel": 120, "rechnung_intro": 300, "aenderung_titel": 120}
_LISTEN = {"befunde": (8, 400), "brauche": (8, 160)}


def _s(x, n) -> str:
    return str(x if x is not None else "").strip()[:n]


def pruefen(roh) -> dict | None:
    """Bereinigt die Seiteninhalte (Länge, Typen). Leer oder None → kein Angebot nach Muster."""
    if not roh:
        return None
    if not isinstance(roh, dict):
        raise HTTPException(400, "Die Angebotsseiten sind ungültig.")
    o: dict = {k: _s(roh.get(k), n) for k, n in _TEXT.items() if _s(roh.get(k), n)}
    for k, (anz, n) in _LISTEN.items():
        l = [_s(x, n) for x in (roh.get(k) or []) if _s(x, n)][:anz]
        if l:
            o[k] = l
    z = [[_s(a, 120), _s(b, 60)] for a, b in ((x + [""])[:2] for x in (roh.get("rechnung_zeilen") or []) if isinstance(x, list)) if _s(a, 120)][:8]
    if z:
        o["rechnung_zeilen"] = z
    f = roh.get("rechnung_fazit")
    if isinstance(f, list) and len(f) == 2 and _s(f[0], 120):
        o["rechnung_fazit"] = [_s(f[0], 120), _s(f[1], 60)]
    a = [{"fett": _s(x.get("fett"), 120), "text": _s(x.get("text"), 300)} for x in (roh.get("aenderungen") or []) if isinstance(x, dict) and _s(x.get("fett"), 120)][:6]
    if a:
        o["aenderungen"] = a
    st = []
    for x in (roh.get("stufen") or [])[:4]:
        if isinstance(x, dict) and _s(x.get("name"), 60):
            st.append({"name": _s(x["name"], 60), "text": _s(x.get("text"), 220), "einmalig": _s(x.get("einmalig"), 40), "monatlich": _s(x.get("monatlich"), 60), "empfohlen": bool(x.get("empfohlen"))})
    if st:
        o["stufen"] = st
    ab = [{"datum": _s(x.get("datum"), 40), "text": _s(x.get("text"), 220)} for x in (roh.get("ablauf") or []) if isinstance(x, dict) and _s(x.get("text"), 220)][:5]
    if ab:
        o["ablauf"] = ab
    b = [{"titel": _s(x.get("titel"), 60), "text": _s(x.get("text"), 900)} for x in (roh.get("bedingungen") or []) if isinstance(x, dict) and _s(x.get("text"), 900)][:10]
    if b:
        o["bedingungen"] = b
    if not o:
        return None
    try:
        o["anzahlung_prozent"] = max(0, min(100, int(roh.get("anzahlung_prozent", 50))))
        o["laufzeit_monate"] = max(1, min(60, int(roh.get("laufzeit_monate", 12))))
    except (TypeError, ValueError):
        raise HTTPException(400, "Anzahlung oder Laufzeit ist ungültig.")
    return o


def _strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


def platzhalter(inhalt, positionen=None, betreff="", einleitung="", schluss="") -> list[str]:
    """Alle noch nicht ersetzten ⟦Platzhalter⟧ im Angebot (Seiteninhalte, Positionen, Texte)."""
    teile = list(_strings(inhalt or {})) + list(_strings(positionen or [])) + [betreff or "", einleitung or "", schluss or ""]
    out = []
    for t in teile:
        i = t.find(MARKE)
        while i >= 0:
            j = t.find("⟧", i)
            out.append(t[i + 1:j if j > 0 else i + 40].strip()[:60])
            i = t.find(MARKE, (j if j > 0 else i) + 1)
    return list(dict.fromkeys(out))


def versand_pruefen(cur, b: dict) -> dict | None:
    """Vor Ausstellen und Versenden eines Angebots: noch Platzhalter offen? Ist eine AGB aktiv? Gibt die aktive AGB zurück."""
    p = platzhalter(b.get("angebot_inhalt"), b.get("positionen"), b.get("betreff"), b.get("einleitung"), b.get("schluss"))
    if p:
        raise HTTPException(400, "Im Angebot stehen noch Platzhalter, die ersetzt werden müssen: " + "; ".join(p[:6]) + (" …" if len(p) > 6 else "") + ".")
    a = agb.aktiv(cur)
    if not a:
        raise HTTPException(409, "Das Angebot kann nicht versendet werden: Es ist noch keine AGB hinterlegt. Bitte unter Einstellungen → AGB die AGB als PDF hochladen (Mitsenden eingeschaltet).")
    if not a["mitsenden"]:
        raise HTTPException(409, "Das Angebot kann nicht versendet werden: Die aktive AGB ist nicht zum Mitsenden freigegeben. Bitte unter Einstellungen → AGB „Mit Angeboten und Rechnungen mitsenden“ einschalten.")
    return a


def agb_vermerken(cur, bid, a: dict) -> None:
    cur.execute("UPDATE belege SET agb_version=%s, agb_sha256=%s WHERE id=%s", (a["version"], a["sha256"], bid))


def fuer_kopie(inhalt: dict | None) -> dict | None:
    """Kopie eines Angebots als Ausgangspunkt für einen anderen Kunden: alles, was je Kunde neu geschrieben wird, wird zum ⟦Platzhalter⟧.
    So geht kein Befund und keine Zahl des früheren Kunden versehentlich raus."""
    if not inhalt:
        return None
    o = dict(inhalt)
    ph = lambda t: f"{MARKE}{t}⟧"
    if "anrede" in o:
        o["anrede"] = ph("Anrede, z. B. Guten Tag Herr Mustermann,")
    if "starttermin" in o:
        o["starttermin"] = ph("Starttermin")
    if "befunde" in o:
        o["befunde"] = [ph(f"Befund {i}") for i in range(1, len(o["befunde"]) + 1)]
    if "rechnung_zeilen" in o:
        o["rechnung_zeilen"] = [[a, ph("Wert")] for a, _ in o["rechnung_zeilen"]]
    if "rechnung_fazit" in o:
        o["rechnung_fazit"] = [o["rechnung_fazit"][0], ph("Betrag")]
    if "empfehlung_text" in o:
        o["empfehlung_text"] = ph("Warum genau diese Stufe passt")
    if "ablauf" in o:
        o["ablauf"] = [{"datum": ph("Datum"), "text": a["text"]} for a in o["ablauf"]]
    return o
