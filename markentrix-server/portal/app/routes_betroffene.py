"""Betroffenenanfragen der Endkunden eines Kunden (Besucher, Shop-Besteller, Terminbucher): Anfrage erfassen, Daten finden, Auskunft als Datei, Anonymisieren.
Der Kunde ist Verantwortlicher; Auskunft und Löschung gibt es nur zu einer erfassten Anfrage mit bestätigter Identitätsprüfung. Rechnungsrelevante Bestellungen bleiben
bis zum Ende der Aufbewahrungsfrist erhalten (Frist vom Steuerberater/Anwalt bestätigen lassen)."""
import re
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .db import tx
from .security import EMAIL_RE, audit, rate_limit, require_inhaber

kunde = APIRouter(prefix="/api/kunde/betroffene")

AUFBEWAHRUNG_JAHRE = 10        # Bestellungen: handels-/steuerrechtliche Aufbewahrung (Richtwert, vom Steuerberater bestätigen lassen)
ARTEN = ("auskunft", "loeschung", "berichtigung", "widerspruch", "einschraenkung", "uebertragung", "sonstiges")
ZIEL = "[gelöscht]"

# Tabelle -> (Bezeichnung, Spalten für E-Mail, Spalten für Telefon/Kontakt, Spalten für die Auskunft)
QUELLEN = {
    "anfragen": ("Anfragen (Formular, Mail, Telefon)", ["kontakt"], ["kontakt"], ["name", "kontakt", "nachricht", "quelle", "status", "erstellt_am"]),
    "kontakte": ("Kontakte", ["email"], ["telefon"], ["name", "firma", "email", "telefon", "notiz", "erstellt_am"]),
    "termine": ("Termine", ["kontakt_info"], ["kontakt_info"], ["titel", "beginn", "kontakt_name", "kontakt_info", "status", "notiz"]),
    "website_termine": ("Online gebuchte Termine", ["email"], ["telefon"], ["start", "name", "email", "telefon", "nachricht", "status", "erstellt_am"]),
    "website_warteliste": ("Warteliste", ["email"], ["telefon"], ["name", "email", "telefon", "tag", "status", "erstellt_am"]),
    "website_gutscheine": ("Gutscheine", ["email"], ["telefon"], ["ref", "name", "email", "telefon", "betrag", "empfaenger", "widmung", "status", "erstellt_am"]),
    "shop_bestellungen": ("Shop-Bestellungen", ["email"], ["telefon"], ["ref", "status", "name", "email", "telefon", "lieferart", "adresse", "zahlungsart", "summe_cent", "anmerkung", "erstellt_am"]),
    "bewertungsanfragen": ("Bewertungsanfragen", ["empfaenger_kontakt"], ["empfaenger_kontakt"], ["empfaenger_kontakt", "status", "gesendet_am", "erstellt_am"]),
}
# Was beim Anonymisieren überschrieben wird (Text-Spalten); alles andere (Beträge, Status, Referenz) bleibt für die Buchführung
ANONYM = {
    "anfragen": ["name", "kontakt", "nachricht"], "kontakte": ["name", "firma", "email", "telefon", "notiz"], "termine": ["kontakt_name", "kontakt_info", "notiz"],
    "website_termine": ["name", "email", "telefon", "nachricht"], "website_gutscheine": ["name", "email", "telefon", "empfaenger", "widmung"],
    "shop_bestellungen": ["name", "email", "telefon", "anmerkung", "notiz"], "bewertungsanfragen": ["empfaenger_kontakt"],
}
LOESCHEN = ("website_warteliste",)      # ohne Buchführungsbezug: ganz löschen


def _ziffern(s: str) -> str:
    return re.sub(r"\D", "", s or "")


class SucheIn(BaseModel):
    email: str | None = Field(default=None, max_length=200)
    telefon: str | None = Field(default=None, max_length=60)


def _kriterien(d: SucheIn) -> tuple[str, str]:
    mail = (d.email or "").strip().lower()
    tel = _ziffern(d.telefon or "")
    if mail and not EMAIL_RE.match(mail):
        raise HTTPException(400, "Bitte eine gültige E-Mail-Adresse angeben.")
    if tel and len(tel) < 6:
        raise HTTPException(400, "Die Telefonnummer ist zu kurz für eine sichere Suche.")
    if not mail and not tel:
        raise HTTPException(400, "Bitte E-Mail-Adresse oder Telefonnummer angeben.")
    return mail, tel


def _bedingung(tabelle: str, mail: str, tel: str) -> tuple[str, list]:
    """WHERE-Teil: exakter Vergleich (E-Mail ohne Groß/Klein, Telefon nur Ziffern), nie Teiltreffer."""
    _, mcols, tcols, _ = QUELLEN[tabelle]
    teile, args = [], []
    if mail:
        for c in mcols:
            teile.append(f"lower(trim({c})) = %s"); args.append(mail)
    if tel:
        for c in tcols:
            teile.append(f"regexp_replace(coalesce({c},''), '\\D', '', 'g') = %s"); args.append(tel)
    return "(" + " OR ".join(teile) + ")", args


def _zaehlen(cur, kid, mail, tel) -> dict:
    out = {}
    for t, (titel, *_r) in QUELLEN.items():
        w, a = _bedingung(t, mail, tel)
        cur.execute(f"SELECT count(*) AS n FROM {t} WHERE kunden_id=%s AND {w}", [kid] + a)
        n = cur.fetchone()["n"]
        if n:
            out[t] = {"titel": titel, "anzahl": n}
    return out


def _anfrage(cur, kid, aid, geprueft=True) -> dict:
    cur.execute("SELECT * FROM kunden_betroffene WHERE id=%s AND kunden_id=%s", (aid, kid))
    r = cur.fetchone()
    if not r:
        raise HTTPException(404, "Anfrage nicht gefunden.")
    if geprueft and not r["identitaet_geprueft"]:
        raise HTTPException(400, "Bitte zuerst die Identität der anfragenden Person prüfen und bei der Anfrage bestätigen (Schutz vor Auskunft an Unbefugte).")
    return r


@kunde.get("")
def liste(user: dict = Depends(require_inhaber)):
    with tx("system") as cur:
        cur.execute("SELECT * FROM kunden_betroffene WHERE kunden_id=%s ORDER BY (status IN ('neu','in_arbeit')) DESC, frist_am, erstellt_am DESC LIMIT 200", (user["kunden_id"],))
        return {"anfragen": cur.fetchall(), "heute": date.today()}


class AnfrageIn(BaseModel):
    art: str
    name: str = Field(min_length=2, max_length=200)
    email: str | None = Field(default=None, max_length=200)
    telefon: str | None = Field(default=None, max_length=60)
    nachricht: str | None = Field(default=None, max_length=3000)
    quelle: str = "mail"


@kunde.post("")
def anlegen(d: AnfrageIn, user: dict = Depends(require_inhaber)):
    rate_limit("betroffene:" + str(user["kunden_id"]), 60, 3600)
    if d.art not in ARTEN:
        raise HTTPException(400, "Unbekannte Art der Anfrage.")
    if d.quelle not in ("mail", "brief", "telefon", "formular", "persoenlich"):
        raise HTTPException(400, "Unbekannter Eingangsweg.")
    with tx("system") as cur:
        cur.execute("""INSERT INTO kunden_betroffene (kunden_id, art, name, email, telefon, nachricht, quelle) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                    (user["kunden_id"], d.art, d.name.strip(), (d.email or "").strip() or None, (d.telefon or "").strip() or None, d.nachricht, d.quelle))
        aid = cur.fetchone()["id"]
        audit(cur, user, "betroffene_angelegt", user["kunden_id"], {"art": d.art})
    return {"ok": True, "id": aid}


class AenderungIn(BaseModel):
    status: str | None = None
    identitaet_geprueft: bool | None = None
    notiz: str | None = Field(default=None, max_length=2000)


@kunde.patch("/{aid}")
def aendern(aid: str, d: AenderungIn, user: dict = Depends(require_inhaber)):
    if d.status is not None and d.status not in ("neu", "in_arbeit", "erledigt", "abgelehnt"):
        raise HTTPException(400, "Unbekannter Status.")
    with tx("system") as cur:
        _anfrage(cur, user["kunden_id"], aid, geprueft=False)
        if d.status is not None:
            cur.execute("UPDATE kunden_betroffene SET status=%s, erledigt_am=CASE WHEN %s IN ('erledigt','abgelehnt') THEN current_date ELSE NULL END WHERE id=%s", (d.status, d.status, aid))
        if d.identitaet_geprueft is not None:
            cur.execute("UPDATE kunden_betroffene SET identitaet_geprueft=%s WHERE id=%s", (d.identitaet_geprueft, aid))
        if d.notiz is not None:
            cur.execute("UPDATE kunden_betroffene SET notiz=%s WHERE id=%s", (d.notiz or None, aid))
        audit(cur, user, "betroffene_geaendert", user["kunden_id"], {"status": d.status, "geprueft": d.identitaet_geprueft})
    return {"ok": True}


@kunde.post("/suche")
def suche(d: SucheIn, user: dict = Depends(require_inhaber)):
    """Was ist über diese Adresse oder Nummer gespeichert? Nur Anzahlen je Bereich, noch keine Inhalte."""
    rate_limit("betroffene-suche:" + str(user["kunden_id"]), 60, 3600)
    mail, tel = _kriterien(d)
    with tx("system") as cur:
        return {"treffer": _zaehlen(cur, user["kunden_id"], mail, tel)}


class ZurAnfrageIn(SucheIn):
    anfrage_id: str


def _json(o):
    if isinstance(o, (datetime, date)):
        return o.isoformat()
    return str(o)


@kunde.post("/auskunft")
def auskunft(d: ZurAnfrageIn, user: dict = Depends(require_inhaber)):
    """Auskunft/Datenübertragung: alle gefundenen Daten zur Person als strukturierte Datei (JSON)."""
    rate_limit("betroffene-export:" + str(user["kunden_id"]), 30, 3600)
    mail, tel = _kriterien(d)
    kid = user["kunden_id"]
    with tx("system") as cur:
        _anfrage(cur, kid, d.anfrage_id)
        daten = {}
        for t, (titel, _m, _t, spalten) in QUELLEN.items():
            w, a = _bedingung(t, mail, tel)
            cur.execute(f"SELECT {', '.join(spalten)} FROM {t} WHERE kunden_id=%s AND {w} ORDER BY erstellt_am" if "erstellt_am" in spalten else f"SELECT {', '.join(spalten)} FROM {t} WHERE kunden_id=%s AND {w}", [kid] + a)
            zeilen = cur.fetchall()
            if t == "shop_bestellungen" and zeilen:
                cur.execute(f"""SELECT b.ref, p.name, p.farbe_name, p.wunschtext, p.menge, p.einzelpreis_cent FROM shop_positionen p JOIN shop_bestellungen b ON b.id = p.bestellung_id
                                WHERE p.kunden_id=%s AND p.bestellung_id IN (SELECT id FROM shop_bestellungen WHERE kunden_id=%s AND {w})""", [kid, kid] + a)
                daten["shop_positionen"] = {"titel": "Bestellte Artikel", "daten": cur.fetchall()}
            if zeilen:
                daten[t] = {"titel": titel, "daten": zeilen}
        audit(cur, user, "betroffene_auskunft", kid, {"bereiche": len(daten)})
        cur.execute("UPDATE kunden_betroffene SET status=CASE WHEN status='neu' THEN 'in_arbeit' ELSE status END WHERE id=%s", (d.anfrage_id,))
    import json
    return json.loads(json.dumps({"erstellt": datetime.now().isoformat(timespec="seconds"), "hinweis": "Auskunft nach Art. 15 DSGVO zu den im Portal gespeicherten Daten. Nicht enthalten: Daten außerhalb des Portals (Mail-Postfach, Papier, Kasse).",
                                  "bereiche": daten}, default=_json, ensure_ascii=False))


class LoeschIn(ZurAnfrageIn):
    bestaetigt: bool = False


@kunde.post("/loeschen")
def loeschen(d: LoeschIn, user: dict = Depends(require_inhaber)):
    """Löschung: Daten werden anonymisiert (Name, Kontakt, Texte überschrieben), Beträge und Referenzen bleiben für die Buchführung. Bestellungen jünger als die
    Aufbewahrungsfrist bleiben vollständig erhalten und werden gemeldet."""
    if not d.bestaetigt:
        raise HTTPException(400, "Bitte die Löschung ausdrücklich bestätigen. Sie kann nicht rückgängig gemacht werden.")
    rate_limit("betroffene-loeschen:" + str(user["kunden_id"]), 30, 3600)
    mail, tel = _kriterien(d)
    kid = user["kunden_id"]
    ergebnis = {"anonymisiert": {}, "geloescht": {}, "aufbewahrt": {}}
    with tx("system") as cur:
        _anfrage(cur, kid, d.anfrage_id)
        for t, spalten in ANONYM.items():
            w, a = _bedingung(t, mail, tel)
            extra = ""
            if t == "shop_bestellungen":
                frist = f"erstellt_am < now() - interval '{AUFBEWAHRUNG_JAHRE} years'"
                extra = " AND " + frist
                cur.execute(f"SELECT count(*) AS n FROM shop_bestellungen WHERE kunden_id=%s AND {w} AND NOT ({frist})", [kid] + a)
                n = cur.fetchone()["n"]
                if n:
                    ergebnis["aufbewahrt"][t] = n
                cur.execute(f"UPDATE shop_positionen SET wunschtext=%s WHERE kunden_id=%s AND wunschtext IS NOT NULL AND bestellung_id IN (SELECT id FROM shop_bestellungen WHERE kunden_id=%s AND {w}{extra})", [ZIEL, kid, kid] + a)
            cols = ", ".join(f"{c}=CASE WHEN {c} IS NULL THEN NULL ELSE %s END" for c in spalten)
            if t == "shop_bestellungen":
                cols += ", adresse=NULL"
            cur.execute(f"UPDATE {t} SET {cols} WHERE kunden_id=%s AND {w}{extra}", [ZIEL] * len(spalten) + [kid] + a)
            if cur.rowcount:
                ergebnis["anonymisiert"][t] = cur.rowcount
        for t in LOESCHEN:
            w, a = _bedingung(t, mail, tel)
            cur.execute(f"DELETE FROM {t} WHERE kunden_id=%s AND {w}", [kid] + a)
            if cur.rowcount:
                ergebnis["geloescht"][t] = cur.rowcount
        cur.execute("UPDATE kunden_betroffene SET status='erledigt', erledigt_am=current_date WHERE id=%s AND status IN ('neu','in_arbeit')", (d.anfrage_id,))
        audit(cur, user, "betroffene_geloescht", kid, {"anonymisiert": sum(ergebnis["anonymisiert"].values()), "geloescht": sum(ergebnis["geloescht"].values())})
    return {"ok": True, **ergebnis, "aufbewahrung_jahre": AUFBEWAHRUNG_JAHRE}
