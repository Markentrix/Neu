"""KI-Leitfäden für den Closer: einer nur fürs Erstgespräch, einer fürs Abschlussgespräch. Grundlage sind die erfassten Daten des Leads (Gesprächsbogen, Übergabe, Website-Check).
Erstellt wird auf Klick; die KI bekommt nur die Betriebs- und Gesprächsdaten dieses Leads."""
import json
import uuid

from fastapi import APIRouter, Depends, HTTPException

from . import einstellungen, ki, uebergabe
from .db import tx
from .routes_vertrieb import eigener_lead
from .security import audit, rate_limit, require_admin, require_vertrieb

admin = APIRouter(prefix="/api/admin/leads")
vertrieb = APIRouter(prefix="/api/vertrieb/leads")
ARTEN = ("setter", "erst", "abschluss")


def _lesen(cur, lid) -> dict:
    cur.execute("SELECT art, inhalt, erstellt_am, erstellt_von FROM lead_leitfaeden WHERE lead_id=%s", (str(lid),))
    d = {a: None for a in ARTEN}
    for r in cur.fetchall():
        d[r["art"]] = {"inhalt": r["inhalt"], "erstellt_am": r["erstellt_am"].isoformat(), "erstellt_von": r["erstellt_von"]}
    return d


def _erzeugen(cur_lead: dict, art: str, user: dict):
    if art not in ARTEN:
        raise HTTPException(404, "Unbekannter Leitfaden.")
    lid = str(cur_lead["id"])
    rate_limit("leitfaden:" + str(user["id"]), 30, 3600)
    with tx("system") as cur:
        from . import ki_wissen as _kw; cfg = einstellungen.lesen(cur, "ki") or {}; cfg["_wissen"] = _kw.block(_kw.lesen(cur))
        u = uebergabe.uebersicht(cur, lid)
        cur.execute("SELECT antworten FROM lead_gespraechsbogen WHERE lead_id=%s", (lid,))
        r = cur.fetchone()
        bogen = (r["antworten"] if r else {}) or {}
        cur.execute("SELECT inhalt FROM lead_aktivitaeten WHERE lead_id=%s AND art IN ('notiz','anruf','antwort','termin') ORDER BY zeit DESC LIMIT 8", (lid,))
        verlauf = " | ".join((x["inhalt"] or "")[:160] for x in cur.fetchall())
        cur.execute("SELECT score, ergebnis FROM lead_checks WHERE lead_id=%s ORDER BY erstellt_am DESC LIMIT 1", (lid,))
        c = cur.fetchone()
        cur.execute("SELECT branche, ort, website FROM leads WHERE id=%s", (lid,))
        l = cur.fetchone()
    if not cfg.get("api_key"):
        raise HTTPException(400, "Für den Leitfaden fehlt der KI-Schlüssel (Einstellungen → KI). Bitte beim Team melden.")
    daten = {"firma": u["betrieb"], "branche": l["branche"], "ort": l["ort"], "website": l["website"], "termin": u["termin"], "quelle": u["quelle"],
             "gesehen_vom_setter": u["gesehen"], "zitate_des_kunden": u["zitate"], "bekannte_einwaende": u["einwaende"], "hinweise": u["hinweise"], "zahlen": u["zahlen"],
             "verlust_und_kanal": " ".join(x for x in (u["verlust"], u["kanal"]) if x), "auffindbarkeit": u["auffindbarkeit"], "ablauf": u["ablauf"],
             "ziel": " ".join(x for x in (u["ziel"], u["ziel_nach"]) if x), "entscheidung": " ".join(x for x in (u["entscheidung"], u["entscheidung_nach"]) if x),
             "was_bleibt_als_gewinn": bogen.get("wert_nach", ""), "verlauf": verlauf}
    if c:
        daten["website_check"] = f"Score {c['score']}/100. " + json.dumps(c["ergebnis"], ensure_ascii=False)[:600]
    daten = {k: v for k, v in daten.items() if v}
    try:
        inhalt = ki.leitfaden_erzeugen(cfg["api_key"], cfg.get("modell") or ki.STANDARD_MODELL, art, daten, cfg.get("_wissen", ""))
    except Exception as e:
        raise ki.fehler(e, user, "Der KI-Dienst hat nicht geantwortet. Bitte später erneut versuchen.")
    with tx("system") as cur:
        cur.execute("""INSERT INTO lead_leitfaeden (lead_id, art, inhalt, erstellt_von) VALUES (%s,%s,%s::jsonb,%s)
                       ON CONFLICT (lead_id, art) DO UPDATE SET inhalt=EXCLUDED.inhalt, erstellt_am=now(), erstellt_von=EXCLUDED.erstellt_von""", (lid, art, json.dumps(inhalt, ensure_ascii=False), user["email"]))
        audit(cur, user, "lead_leitfaden", None, {"id": lid, "art": art})
    return {"inhalt": inhalt}


def _lead_admin(cur, lid):
    try:
        lid = str(uuid.UUID(lid))
    except ValueError:
        raise HTTPException(404, "Lead nicht gefunden.")
    cur.execute("SELECT * FROM leads WHERE id=%s", (lid,))
    l = cur.fetchone()
    if not l:
        raise HTTPException(404, "Lead nicht gefunden.")
    return l


@admin.get("/{lid}/leitfaeden")
def lesen_admin(lid: str, user: dict = Depends(require_admin)):
    with tx("system") as cur:
        return _lesen(cur, _lead_admin(cur, lid)["id"])


@admin.post("/{lid}/leitfaden/{art}")
def erzeugen_admin(lid: str, art: str, user: dict = Depends(require_admin)):
    with tx("system") as cur:
        l = _lead_admin(cur, lid)
    return _erzeugen(l, art, user)


@vertrieb.get("/{lid}/leitfaeden")
def lesen_vertrieb(lid: str, user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        return _lesen(cur, eigener_lead(cur, lid, user["vertriebspartner_id"])["id"])


@vertrieb.post("/{lid}/leitfaden/{art}")
def erzeugen_vertrieb(lid: str, art: str, user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        l = eigener_lead(cur, lid, user["vertriebspartner_id"])
    return _erzeugen(l, art, user)
