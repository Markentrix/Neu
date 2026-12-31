"""Closer erstellt und sendet Angebote selbst, ausschließlich aus dem freigegebenen Katalog (Pakete mit festen Preisen).
Preise lassen sich nicht frei eintippen: Positionen und Beträge kommen immer vom Server aus `v_preise_aktuell`. Pakete „ab“-Preis, „nur auf Anfrage“ oder ohne Preis
gehen weiter über die Angebotsanfrage an den Admin. Die Funktion ist standardmäßig aus (Admin → Einstellungen → „Closer erstellen Angebote selbst“), weil sie Preise betrifft.
Erstellen und Senden nutzen dieselbe Logik und dieselben Prüfungen (gesperrte Leads, Firmendaten, Link zur Online-Annahme) wie im Admin."""
import json

from fastapi import APIRouter, Depends, HTTPException
from psycopg import errors
from pydantic import BaseModel, Field

from . import belege, einstellungen, rechtstexte, routes_leadangebot
from .db import tx
from .security import audit, require_admin, require_vertrieb

router = APIRouter(prefix="/api/vertrieb")
admin = APIRouter(prefix="/api/admin/einstellungen")


def aktiv(cur) -> bool:
    return bool((einstellungen.lesen(cur, "closer_angebote") or {}).get("aktiv"))


class AktivIn(BaseModel):
    aktiv: bool


@admin.get("/closer-angebote")
def lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return {"aktiv": aktiv(cur)}


@admin.put("/closer-angebote")
def speichern(d: AktivIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "closer_angebote", {"aktiv": d.aktiv})
        audit(cur, user, "einstellungen_closer_angebote", None, {"aktiv": d.aktiv})
    return {"ok": True}


def _lead_closer(cur, lid, user):
    """Der Lead, wenn der Nutzer sein Closer ist (oder ohne zugeteilten Closer als Closer/„beides“ sein Eigentümer). Sonst 404."""
    pid = user["vertriebspartner_id"]
    try:
        cur.execute("""SELECT l.*, v.unterrolle FROM leads l JOIN vertriebspartner v ON v.id=%s WHERE l.id=%s""", (pid, lid))
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Lead nicht gefunden.")
    l = cur.fetchone()
    if not l or not (l["closer_id"] == pid or (l["closer_id"] is None and l["vertriebspartner_id"] == pid and l["unterrolle"] in ("closer", "beides"))):
        raise HTTPException(404, "Lead nicht gefunden.")
    if not aktiv(cur):
        raise HTTPException(403, "Angebote erstellt derzeit nur der Admin. Stell eine Angebotsanfrage.")
    return l


def _pakete(cur) -> list:
    """Nur Pakete mit festem Preis: kein „ab“-Preis, nicht „nur auf Anfrage“, mindestens ein Betrag."""
    cur.execute("""SELECT v.code, v.kategorie, v.name, v.einrichtung_cent, v.monatlich_cent, v.projekt_cent, p.leistungen FROM v_preise_aktuell v JOIN produkte p ON p.code=v.code
                   WHERE NOT coalesce(v.nur_auf_anfrage, false) AND NOT coalesce(v.ab_preis, false)
                     AND (coalesce(v.einrichtung_cent,0) > 0 OR coalesce(v.monatlich_cent,0) > 0 OR coalesce(v.projekt_cent,0) > 0)
                   ORDER BY v.kategorie, v.name""")
    return cur.fetchall()


def _positionen(pakete: list) -> list:
    pos = []
    for p in pakete:
        if p["einrichtung_cent"]:
            pos.append({"text": f"{p['name']} – Einrichtung", "menge": 1, "einheit": "", "preis_cent": int(p["einrichtung_cent"])})
        if p["projekt_cent"]:
            pos.append({"text": p["name"], "menge": 1, "einheit": "", "preis_cent": int(p["projekt_cent"])})
        if p["monatlich_cent"]:
            pos.append({"text": f"{p['name']} – monatlich", "menge": 1, "einheit": "Monat", "preis_cent": int(p["monatlich_cent"]), "monatlich": True})
    return belege.positionen_pruefen(pos)


@router.get("/leads/{lid}/angebot-katalog")
def katalog(lid: str, user: dict = Depends(require_vertrieb)):
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        if not aktiv(cur):
            return {"aktiv": False}
        l = _lead_closer(cur, lid, user)
        cur.execute("SELECT id, nummer, status, betreff, positionen, netto_cent, brutto_cent FROM belege WHERE lead_id=%s AND art='angebot' ORDER BY erstellt_am DESC", (lid,))
        angebote = cur.fetchall()
        return {"aktiv": True, "pakete": _pakete(cur), "angebote": angebote, "lead": {"firma": l["firma"], "email": l["email"], "ansprechpartner": l["ansprechpartner"]}, "partner": pid}


class ErstellenIn(BaseModel):
    paket_codes: list[str] = Field(min_length=1, max_length=10)
    einleitung: str = Field(default="", max_length=3000)


@router.post("/leads/{lid}/angebot-erstellen")
def erstellen(lid: str, d: ErstellenIn, user: dict = Depends(require_vertrieb)):
    """Legt aus den gewählten Katalog-Paketen einen Entwurf an (ersetzt einen offenen Entwurf dieses Leads). Preise kommen nur vom Server."""
    with tx("system") as cur:
        l = _lead_closer(cur, lid, user)
        if l["status"] in routes_leadangebot.BLOCKIERT:
            raise HTTPException(400, "Für diesen Lead darf kein Angebot gesendet werden (gesperrt, ohne Einwilligung, verloren oder tot).")
        frei = {p["code"]: p for p in _pakete(cur)}
        wahl = [frei[c] for c in dict.fromkeys(d.paket_codes) if c in frei]
        if len(wahl) != len(set(d.paket_codes)):
            raise HTTPException(400, "Mindestens ein Paket ist nicht im Katalog mit festem Preis. Dafür bitte eine Angebotsanfrage stellen.")
        pos = _positionen(wahl)
        f = rechtstexte.firma(cur)
        s = belege.summen(pos, f["mwst_satz"], f["kleinunternehmer"])
        leist = json.dumps([x for p in wahl for x in (p.get("leistungen") or []) if isinstance(x, str)][:60])
        betreff = "Ihr Angebot: " + ", ".join(p["name"] for p in wahl)[:150]
        gruss = routes_leadangebot._vorname_gruss(l)
        einl = d.einleitung.strip() or f"{gruss}\n\nvielen Dank für das Gespräch. Wie besprochen finden Sie hier unser Angebot."
        cur.execute("DELETE FROM belege WHERE lead_id=%s AND art='angebot' AND status='entwurf' AND nummer IS NULL", (lid,))
        cur.execute("""INSERT INTO belege (art, kunden_id, lead_id, betreff, einleitung, schluss, positionen, leistungen, netto_cent, ust_satz, ust_cent, brutto_cent, kleinunternehmer)
                       VALUES ('angebot', %s, %s, %s, %s, '', %s::jsonb, %s::jsonb, %s, %s, %s, %s, %s) RETURNING id""",
                    (l["kunden_id"], lid, betreff[:200], einl, json.dumps(pos), leist, s["netto_cent"], s["ust_satz"], s["ust_cent"], s["brutto_cent"], f["kleinunternehmer"]))
        bid = cur.fetchone()["id"]
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,%s)", (lid, "Angebotsentwurf aus dem Katalog erstellt: " + ", ".join(p["name"] for p in wahl), user["email"]))
        audit(cur, user, "closer_angebot_entwurf", l["kunden_id"], {"lead": lid, "pakete": [p["code"] for p in wahl]})
    return {"id": bid, "positionen": pos, "netto_cent": s["netto_cent"], "brutto_cent": s["brutto_cent"]}


class SendenIn(BaseModel):
    beleg_id: str
    an: str | None = Field(default=None, max_length=200)
    nur_link: bool = False


@router.post("/leads/{lid}/angebot-senden")
def senden(lid: str, d: SendenIn, user: dict = Depends(require_vertrieb)):
    """Stellt den Entwurf aus und sendet ihn mit Online-Annahme-Link, mit denselben Prüfungen wie im Admin."""
    with tx("system") as cur:
        _lead_closer(cur, lid, user)
        cur.execute("SELECT 1 FROM belege WHERE id=%s AND lead_id=%s AND art='angebot'", (d.beleg_id, lid))
        if not cur.fetchone():
            raise HTTPException(404, "Angebot nicht gefunden.")
    return routes_leadangebot.senden(lid, d.beleg_id, routes_leadangebot.SendenIn(an=d.an, nur_link=d.nur_link), user)
