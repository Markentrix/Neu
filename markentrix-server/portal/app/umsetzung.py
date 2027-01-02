"""A04: Übergabe vom Abschluss an die Umsetzung. Ergänzt die Setter→Closer-Übergabe (kunden_uebergabe bleibt unverändert und verknüpft) um einen
Projektverantwortlichen, offene Rückfragen mit sichtbarem Empfänger und einen Status. Bestehende Admin-Rechte bilden den Projektverantwortlichen ab (keine neue Rolle).
Provisionsansprüche werden hier nie berührt."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .db import tx
from .security import audit, require_admin, require_vertrieb

router = APIRouter(prefix="/api/admin")
vertrieb_router = APIRouter(prefix="/api/vertrieb")
FELDER = ("ziel", "zusagen", "sonder", "termine", "unterlagen", "risiken", "ansprechpartner")


def _id(x) -> str:
    try:
        return str(uuid.UUID(str(x)))
    except ValueError:
        raise HTTPException(404, "Nicht gefunden.")


def aktueller(cur, kid, auftrag=None, sperre: bool = False) -> dict | None:
    """B09: Die Umsetzung eines Auftrags. Ohne Angabe: der jüngste noch nicht abgeschlossene Auftrag, sonst der jüngste."""
    fuer = " FOR UPDATE" if sperre else ""
    if auftrag:
        cur.execute("SELECT * FROM umsetzungsuebergaben WHERE id=%s AND kunden_id=%s" + fuer, (_id(auftrag), str(kid)))
        return cur.fetchone()
    cur.execute("SELECT * FROM umsetzungsuebergaben WHERE kunden_id=%s ORDER BY (status='abgeschlossen'), auftrag_nr DESC LIMIT 1" + fuer, (str(kid),))
    return cur.fetchone()


def _zeile(cur, kid, auftrag=None, sperre: bool = True) -> dict:
    u = aktueller(cur, kid, auftrag, sperre)
    if not u:
        raise HTTPException(404, "Zuerst die Umsetzungsübergabe anlegen.")
    return u


def kandidaten(cur, kid) -> list[dict]:
    cur.execute("SELECT * FROM umsetzungsuebergaben WHERE kunden_id=%s ORDER BY auftrag_nr", (str(kid),))
    return cur.fetchall()


def fuer_buchung(cur, b: dict) -> dict | None:
    """Q6: Der Auftrag, zu dem eine Leistung gehört. Nur eine ausdrückliche Zuordnung an der Buchung (und nur innerhalb desselben Kunden) oder ein eindeutiger Bestand
    (der Kunde hat genau einen Auftrag) gilt. Bei mehreren Aufträgen ohne Zuordnung gibt es KEINEN Ersatz (nicht der „neueste“ oder „erste offene“): Ergebnis None, die Zuordnung ist zu klären."""
    if b.get("umsetzung_id"):
        cur.execute("SELECT * FROM umsetzungsuebergaben WHERE id=%s AND kunden_id=%s", (str(b["umsetzung_id"]), str(b["kunden_id"])))
        r = cur.fetchone()
        if r:
            return r
    k = kandidaten(cur, b["kunden_id"])
    return k[0] if len(k) == 1 else None


def unzugeordnet(cur) -> list[dict]:
    """Q6: Aktive Leistungen ohne gültige Zuordnung, bei denen der Kunde mehrere Aufträge hat (kein eindeutiger Bestand)."""
    cur.execute("""SELECT b.id, b.kunden_id, k.firma, p.name AS produkt FROM buchungen b JOIN kunden k ON k.id=b.kunden_id JOIN produkte p ON p.code=b.produkt_code
                   WHERE b.status IN ('beauftragt','in_einrichtung','aktiv','pausiert') AND k.status IN ('onboarding','aktiv','pausiert')
                     AND (SELECT count(*) FROM umsetzungsuebergaben u WHERE u.kunden_id=b.kunden_id) > 1
                     AND NOT EXISTS (SELECT 1 FROM umsetzungsuebergaben u WHERE u.id=b.umsetzung_id AND u.kunden_id=b.kunden_id)""")
    return cur.fetchall()


def darf_verantworten(cur, benutzer_id) -> dict | None:
    """B10 (Entscheidung Inhaber): Nur aktive Administratoren mit vollem Zugriff (ohne Rechte-Einschränkung) können Projektverantwortliche sein."""
    cur.execute("SELECT id, name, email FROM benutzer WHERE id=%s AND rolle='admin' AND aktiv AND admin_rechte IS NULL", (str(benutzer_id),))
    return cur.fetchone()


def verwaist(cur) -> list[dict]:
    """B10: Aufträge, deren Verantwortlicher nicht mehr aktiv oder nicht mehr voll berechtigt ist."""
    cur.execute("""SELECT u.id, u.kunden_id, k.firma, u.auftrag_nr, u.titel, u.verantwortlich_name FROM umsetzungsuebergaben u JOIN kunden k ON k.id=u.kunden_id
                   LEFT JOIN benutzer b ON b.id=u.verantwortlich_id
                   WHERE u.status<>'abgeschlossen' AND u.verantwortlich_id IS NOT NULL AND (b.id IS NULL OR NOT b.aktiv OR b.rolle<>'admin' OR b.admin_rechte IS NOT NULL)""")
    return cur.fetchall()


def anlegen(cur, kid, lead_id=None, titel: str | None = None, neu: bool = False) -> dict:
    """Legt die Umsetzungsübergabe eines Auftrags an. Ohne `neu` idempotent (gibt den aktuellen Auftrag zurück); mit `neu` (ausdrücklich, mit Titel) entsteht ein weiterer Auftrag desselben Kunden.
    Füllt nur aus, was in der Vertriebsübergabe und im angenommenen Angebot wirklich steht."""
    cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("umsetzung:" + str(kid),))
    vorhanden = aktueller(cur, kid)
    if vorhanden and not neu:
        return vorhanden
    nr = 1
    if vorhanden:
        cur.execute("SELECT max(auftrag_nr) AS n FROM umsetzungsuebergaben WHERE kunden_id=%s", (str(kid),))
        nr = cur.fetchone()["n"] + 1
    cur.execute("SELECT lead_id, inhalt FROM kunden_uebergabe WHERE kunden_id=%s", (str(kid),))
    ue = cur.fetchone()
    inh = (ue and ue["inhalt"]) or {}
    lead = lead_id or (ue and ue["lead_id"])
    ziel = " – ".join(x for x in (inh.get("ziel"), inh.get("ziel_nach")) if x) or None
    ansprech = " · ".join(x for x in (inh.get("ansprechpartner"), inh.get("telefon"), inh.get("email")) if x) or None
    zusagen = None
    if lead:
        cur.execute("SELECT angebot_inhalt FROM belege WHERE lead_id=%s AND art='angebot' AND status='angenommen' ORDER BY angenommen_am DESC NULLS LAST LIMIT 1", (str(lead),))
        a = cur.fetchone()
        zusagen = ((a and a["angebot_inhalt"]) or {}).get("zusage") or None
    if nr > 1:       # weiterer Auftrag: Angaben des ersten Auftrags nicht blind übernehmen
        ziel = zusagen = None
    cur.execute("""INSERT INTO umsetzungsuebergaben (kunden_id, lead_id, ziel, zusagen, termine, ansprechpartner, auftrag_nr, titel) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                   RETURNING *""", (str(kid), str(lead) if lead else None, ziel, zusagen, inh.get("termin") or None, ansprech, nr, (titel or "").strip() or None))
    return cur.fetchone()


def _fehlt(u: dict) -> list[str]:
    namen = {"ziel": "Zielsetzung des Kunden", "zusagen": "Bestätigte Zusagen", "unterlagen": "Vorhandene Unterlagen", "ansprechpartner": "Ansprechpartner beim Kunden"}
    return [n for f, n in namen.items() if not (u.get(f) or "").strip()]


def _antwort(cur, kid: str, auftrag=None) -> dict:
    u = aktueller(cur, kid, auftrag)
    cur.execute("SELECT id, auftrag_nr, titel, status, verantwortlich_name FROM umsetzungsuebergaben WHERE kunden_id=%s ORDER BY auftrag_nr", (kid,))
    auftraege = cur.fetchall()
    rf = []
    if u:
        cur.execute("SELECT * FROM umsetzung_rueckfragen WHERE auftrag_id=%s ORDER BY gestellt_am DESC", (u["id"],))
        rf = cur.fetchall()
    cur.execute("SELECT lead_id, inhalt->>'setter' AS setter, inhalt->>'closer' AS closer FROM kunden_uebergabe WHERE kunden_id=%s", (kid,))
    vorher = cur.fetchone()
    if not u:
        return {"vorhanden": False, "hinweis": "Für diesen Kunden wurde keine Umsetzungsübergabe angelegt."}
    offen = [r for r in rf if r["status"] == "offen"]
    naechste = ("Verantwortlichen benennen: „Übernehmen“ oder „Zuweisen“." if not u["verantwortlich_id"] else
                ("Offene Rückfragen beantworten lassen." if offen else ("Umsetzung führen." if u["status"] != "abgeschlossen" else "Abgeschlossen.")))
    return {"vorhanden": True, "auftraege": auftraege, "uebergabe": u, "fehlende_angaben": _fehlt(u), "rueckfragen": rf, "offene_rueckfragen": len(offen),
            "vertriebsuebergabe": vorher, "naechste_aktion": naechste}


@router.get("/kunden/{kid}/umsetzung")
def umsetzung_lesen(kid: str, auftrag: str | None = None, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return _antwort(cur, _id(kid), auftrag)


class NeuerAuftragIn(BaseModel):
    titel: str | None = Field(default=None, max_length=200)
    neu: bool = False


@router.post("/kunden/{kid}/umsetzung/anlegen")
def umsetzung_anlegen(kid: str, data: NeuerAuftragIn | None = None, user: dict = Depends(require_admin)):
    """Ohne Angaben: legt die Umsetzung an, falls noch keine da ist. Mit `titel` und `neu`: weiterer (auch paralleler) Auftrag desselben Kunden."""
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
        if not cur.fetchone():
            raise HTTPException(404, "Kunde nicht gefunden.")
        d = data or NeuerAuftragIn()
        if d.neu and not (d.titel or "").strip():
            raise HTTPException(400, "Für einen weiteren Auftrag bitte einen Titel angeben (z. B. „Relaunch Website“).")
        u = anlegen(cur, kid, titel=d.titel, neu=d.neu)
        audit(cur, user, "umsetzung_angelegt", kid, {"auftrag": u["auftrag_nr"], "neu": d.neu})
        return _antwort(cur, kid, str(u["id"]))


class UebergabeIn(BaseModel):
    ziel: str | None = Field(default=None, max_length=2000)
    zusagen: str | None = Field(default=None, max_length=2000)
    sonder: str | None = Field(default=None, max_length=2000)
    termine: str | None = Field(default=None, max_length=1000)
    unterlagen: str | None = Field(default=None, max_length=2000)
    risiken: str | None = Field(default=None, max_length=2000)
    ansprechpartner: str | None = Field(default=None, max_length=500)


@router.put("/kunden/{kid}/umsetzung")
def umsetzung_bearbeiten(kid: str, data: UebergabeIn, auftrag: str | None = None, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        u = _zeile(cur, kid, auftrag)
        gesetzt = data.model_dump(exclude_unset=True)
        for f, w in gesetzt.items():
            cur.execute(f"UPDATE umsetzungsuebergaben SET {f}=%s, geaendert_am=now() WHERE id=%s", ((w or "").strip() or None, u["id"]))
        audit(cur, user, "umsetzung_bearbeitet", kid, {"felder": sorted(gesetzt), "auftrag": u["auftrag_nr"]})
        return _antwort(cur, kid, str(u["id"]))


@router.post("/kunden/{kid}/umsetzung/uebernehmen")
def umsetzung_uebernehmen(kid: str, auftrag: str | None = None, user: dict = Depends(require_admin)):
    """Der angemeldete Mitarbeiter wird Projektverantwortlicher (auch als Vertretung für einen Ausgefallenen). Nur mit vollem Zugriff (B10). Protokolliert den bisherigen Verantwortlichen."""
    kid = _id(kid)
    with tx("admin") as cur:
        u = _zeile(cur, kid, auftrag)
        if u["status"] == "abgeschlossen":
            raise HTTPException(409, "Die Umsetzung ist abgeschlossen.")
        if not darf_verantworten(cur, user["id"]):
            raise HTTPException(403, "Projektverantwortlich können nur Administratoren mit vollem Zugriff sein.")
        if u["verantwortlich_id"] and str(u["verantwortlich_id"]) == str(user["id"]):
            return {"ok": True, **_antwort(cur, kid, str(u["id"]))}
        _verantwortung_setzen(cur, u, kid, user["id"], user.get("name") or user["email"], user["email"])
        audit(cur, user, "umsetzung_uebernommen", kid, {"vorher": u["verantwortlich_name"], "auftrag": u["auftrag_nr"]})
        return {"ok": True, **_antwort(cur, kid, str(u["id"]))}


def _verantwortung_setzen(cur, u: dict, kid: str, benutzer_id, name: str, von: str) -> None:
    """Setzt den Verantwortlichen dieses Auftrags und zieht dessen offene Leistungsaufgaben nach (nur Aufgaben der Leistungen dieses Auftrags)."""
    cur.execute("UPDATE umsetzungsuebergaben SET verantwortlich_id=%s, verantwortlich_name=%s, status=CASE WHEN status IN ('offen','rueckfrage') THEN 'uebernommen' ELSE status END, uebernommen_am=now(), uebernommen_von=%s, geaendert_am=now() WHERE id=%s",
                (benutzer_id, name, von, u["id"]))
    cur.execute("""UPDATE aufgaben SET zustaendig=%s WHERE kunden_id=%s AND status='offen' AND (zustaendig IS NULL OR zustaendig=%s)
                   AND buchung_id IN (SELECT id FROM buchungen WHERE kunden_id=%s AND (umsetzung_id=%s OR (umsetzung_id IS NULL AND %s)))""",
                (name, kid, u["verantwortlich_name"] or "", kid, u["id"], u["auftrag_nr"] == 1))


class ZuweisenIn(BaseModel):
    benutzer_id: str


@router.post("/kunden/{kid}/umsetzung/zuweisen")
def umsetzung_zuweisen(kid: str, data: ZuweisenIn, auftrag: str | None = None, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        b = darf_verantworten(cur, _id(data.benutzer_id))
        if not b:
            raise HTTPException(400, "Projektverantwortlich können nur aktive Administratoren mit vollem Zugriff sein.")
        u = _zeile(cur, kid, auftrag)
        if u["status"] == "abgeschlossen":
            raise HTTPException(409, "Die Umsetzung ist abgeschlossen.")
        name = b["name"] or b["email"]
        _verantwortung_setzen(cur, u, kid, b["id"], name, user["email"])
        audit(cur, user, "umsetzung_zugewiesen", kid, {"an": name, "vorher": u["verantwortlich_name"], "auftrag": u["auftrag_nr"]})
        return {"ok": True, **_antwort(cur, kid, str(u["id"]))}


class RueckfrageIn(BaseModel):
    frage: str = Field(min_length=3, max_length=2000)
    an_typ: str = Field(pattern="^(closer|setter|admin)$")


@router.post("/kunden/{kid}/umsetzung/rueckfragen")
def rueckfrage_stellen(kid: str, data: RueckfrageIn, auftrag: str | None = None, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        u = _zeile(cur, kid, auftrag)
        cur.execute("""SELECT c.name AS closer, s.name AS setter FROM kunden k LEFT JOIN vertriebspartner c ON c.id=k.closer_id LEFT JOIN vertriebspartner s ON s.id=k.vertriebspartner_id WHERE k.id=%s""", (kid,))
        p = cur.fetchone()
        an = {"closer": p["closer"], "setter": p["setter"], "admin": "Inhaber/Verwaltung"}[data.an_typ]
        if not an:
            raise HTTPException(400, "Für diesen Kunden ist kein " + ("Closer" if data.an_typ == "closer" else "Setter") + " hinterlegt. Bitte an die Verwaltung richten.")
        cur.execute("INSERT INTO umsetzung_rueckfragen (kunden_id, auftrag_id, frage, an_typ, an_name, gestellt_von) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id", (kid, u["id"], data.frage.strip(), data.an_typ, an, user["email"]))
        rid = cur.fetchone()["id"]
        cur.execute("UPDATE umsetzungsuebergaben SET status=CASE WHEN status='abgeschlossen' THEN status ELSE 'rueckfrage' END, geaendert_am=now() WHERE id=%s", (u["id"],))
        audit(cur, user, "umsetzung_rueckfrage", kid, {"an": an, "auftrag": u["auftrag_nr"]})
        return {"ok": True, "id": rid, **_antwort(cur, kid, str(u["id"]))}


class AntwortIn(BaseModel):
    antwort: str = Field(min_length=2, max_length=2000)


def _beantworten(cur, kid: str, rid: str, text: str, von: str) -> None:
    cur.execute("UPDATE umsetzung_rueckfragen SET status='beantwortet', antwort=%s, beantwortet_von=%s, beantwortet_am=now() WHERE id=%s AND kunden_id=%s AND status='offen' RETURNING auftrag_id", (text.strip(), von, rid, kid))
    r = cur.fetchone()
    if not r:
        raise HTTPException(409, "Diese Rückfrage ist schon beantwortet oder existiert nicht.")
    cur.execute("SELECT count(*) AS n FROM umsetzung_rueckfragen WHERE auftrag_id=%s AND status='offen'", (r["auftrag_id"],))
    if cur.fetchone()["n"] == 0:
        cur.execute("UPDATE umsetzungsuebergaben SET status=CASE WHEN verantwortlich_id IS NULL THEN 'offen' ELSE 'uebernommen' END, geaendert_am=now() WHERE id=%s AND status='rueckfrage'", (r["auftrag_id"],))


@router.post("/kunden/{kid}/umsetzung/rueckfragen/{rid}/antwort")
def rueckfrage_antworten(kid: str, rid: str, data: AntwortIn, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        _beantworten(cur, kid, _id(rid), data.antwort, user["email"])
        audit(cur, user, "umsetzung_rueckfrage_beantwortet", kid, {})
        return _antwort(cur, kid)


@router.post("/kunden/{kid}/umsetzung/abschliessen")
def umsetzung_abschliessen(kid: str, auftrag: str | None = None, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        u = aktueller(cur, kid, auftrag, True)
        if not u:
            raise HTTPException(404, "Keine Umsetzungsübergabe vorhanden.")
        if u["status"] == "abgeschlossen":
            return {"ok": True, **_antwort(cur, kid, str(u["id"]))}
        cur.execute("SELECT count(*) AS n FROM umsetzung_rueckfragen WHERE auftrag_id=%s AND status='offen'", (u["id"],))
        if cur.fetchone()["n"]:
            raise HTTPException(409, "Es gibt noch offene Rückfragen.")
        if not u["verantwortlich_id"]:
            raise HTTPException(409, "Es ist noch kein Projektverantwortlicher benannt.")
        cur.execute("UPDATE umsetzungsuebergaben SET status='abgeschlossen', geaendert_am=now() WHERE id=%s", (u["id"],))
        audit(cur, user, "umsetzung_abgeschlossen", kid, {"auftrag": u["auftrag_nr"]})
        return {"ok": True, **_antwort(cur, kid, str(u["id"]))}


class WiedereroeffnenIn(BaseModel):
    grund: str = Field(min_length=10, max_length=1000)


@router.post("/kunden/{kid}/umsetzung/wiedereroeffnen")
def umsetzung_wiedereroeffnen(kid: str, data: WiedereroeffnenIn, auftrag: str | None = None, user: dict = Depends(require_admin)):
    """Ein abgeschlossener Auftrag wird nur mit Begründung wieder geöffnet; Historie (Abschluss, Rückfragen) bleibt, der Vorgang ist im Protokoll.
    Für neue Arbeit ist ein weiterer Auftrag (`anlegen` mit `neu`) der normale Weg."""
    kid = _id(kid)
    with tx("admin") as cur:
        u = aktueller(cur, kid, auftrag, True)
        if not u:
            raise HTTPException(404, "Keine Umsetzungsübergabe vorhanden.")
        if u["status"] != "abgeschlossen":
            raise HTTPException(409, "Dieser Auftrag ist nicht abgeschlossen.")
        cur.execute("UPDATE umsetzungsuebergaben SET status='uebernommen', wiedergeoeffnet_am=now(), wiedergeoeffnet_grund=%s, geaendert_am=now() WHERE id=%s", (data.grund.strip(), u["id"]))
        audit(cur, user, "umsetzung_wiedergeoeffnet", kid, {"auftrag": u["auftrag_nr"], "grund": data.grund.strip()[:300]})
        return {"ok": True, **_antwort(cur, kid, str(u["id"]))}


class LeistungIn(BaseModel):
    buchung_id: str


@router.post("/kunden/{kid}/umsetzung/leistungen")
def umsetzung_leistung_zuordnen(kid: str, data: LeistungIn, auftrag: str | None = None, user: dict = Depends(require_admin)):
    """Ordnet eine Leistung (Buchung) einem Auftrag zu; ihre offenen Aufgaben gehen an dessen Verantwortlichen."""
    kid = _id(kid)
    with tx("admin") as cur:
        u = _zeile(cur, kid, auftrag)
        cur.execute("UPDATE buchungen SET umsetzung_id=%s WHERE id=%s AND kunden_id=%s RETURNING id", (u["id"], _id(data.buchung_id), kid))
        if not cur.fetchone():
            raise HTTPException(404, "Leistung nicht gefunden.")
        if u["verantwortlich_name"]:
            cur.execute("UPDATE aufgaben SET zustaendig=%s WHERE buchung_id=%s AND status='offen' AND quelle='auto'", (u["verantwortlich_name"], _id(data.buchung_id)))
        audit(cur, user, "umsetzung_leistung_zugeordnet", kid, {"auftrag": u["auftrag_nr"], "buchung": data.buchung_id})
        return _antwort(cur, kid, str(u["id"]))


# ------------------------------------------------------------------ Vertriebsseite: Closer/Setter sehen und beantworten Rückfragen zu ihren Kunden
@vertrieb_router.get("/rueckfragen")
def vertrieb_rueckfragen(user: dict = Depends(require_vertrieb)):
    pid = user.get("vertriebspartner_id")
    with tx("admin") as cur:
        cur.execute("""SELECT r.id, r.frage, r.an_typ, r.gestellt_von, r.gestellt_am, k.firma, k.id AS kunden_id FROM umsetzung_rueckfragen r JOIN kunden k ON k.id=r.kunden_id
                       WHERE r.status='offen' AND ((r.an_typ='closer' AND k.closer_id=%s) OR (r.an_typ='setter' AND k.vertriebspartner_id=%s)) ORDER BY r.gestellt_am""", (pid, pid))
        return cur.fetchall()


@vertrieb_router.post("/rueckfragen/{rid}/antwort")
def vertrieb_antworten(rid: str, data: AntwortIn, user: dict = Depends(require_vertrieb)):
    pid = user.get("vertriebspartner_id")
    with tx("admin") as cur:
        cur.execute("""SELECT r.kunden_id FROM umsetzung_rueckfragen r JOIN kunden k ON k.id=r.kunden_id
                       WHERE r.id=%s AND ((r.an_typ='closer' AND k.closer_id=%s) OR (r.an_typ='setter' AND k.vertriebspartner_id=%s))""", (_id(rid), pid, pid))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Rückfrage nicht gefunden.")
        kid = str(r["kunden_id"])
        _beantworten(cur, kid, _id(rid), data.antwort, user["email"])
        audit(cur, user, "umsetzung_rueckfrage_beantwortet", kid, {"von": "vertrieb"})
    return {"ok": True}
