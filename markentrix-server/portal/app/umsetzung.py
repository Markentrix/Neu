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


def anlegen(cur, kid, lead_id=None) -> dict:
    """Legt die Umsetzungsübergabe an (einmal je Kunde) und füllt nur aus, was in der Vertriebsübergabe und im angenommenen Angebot wirklich steht."""
    cur.execute("SELECT * FROM umsetzungsuebergaben WHERE kunden_id=%s", (str(kid),))
    vorhanden = cur.fetchone()
    if vorhanden:
        return vorhanden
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
    cur.execute("""INSERT INTO umsetzungsuebergaben (kunden_id, lead_id, ziel, zusagen, termine, ansprechpartner) VALUES (%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (kunden_id) DO NOTHING RETURNING *""", (str(kid), str(lead) if lead else None, ziel, zusagen, inh.get("termin") or None, ansprech))
    r = cur.fetchone()
    if r:
        return r
    cur.execute("SELECT * FROM umsetzungsuebergaben WHERE kunden_id=%s", (str(kid),))
    return cur.fetchone()


def _fehlt(u: dict) -> list[str]:
    namen = {"ziel": "Zielsetzung des Kunden", "zusagen": "Bestätigte Zusagen", "unterlagen": "Vorhandene Unterlagen", "ansprechpartner": "Ansprechpartner beim Kunden"}
    return [n for f, n in namen.items() if not (u.get(f) or "").strip()]


def _antwort(cur, kid: str) -> dict:
    cur.execute("SELECT * FROM umsetzungsuebergaben WHERE kunden_id=%s", (kid,))
    u = cur.fetchone()
    cur.execute("SELECT * FROM umsetzung_rueckfragen WHERE kunden_id=%s ORDER BY gestellt_am DESC", (kid,))
    rf = cur.fetchall()
    cur.execute("SELECT lead_id, inhalt->>'setter' AS setter, inhalt->>'closer' AS closer FROM kunden_uebergabe WHERE kunden_id=%s", (kid,))
    vorher = cur.fetchone()
    if not u:
        return {"vorhanden": False, "hinweis": "Für diesen Kunden wurde keine Umsetzungsübergabe angelegt."}
    offen = [r for r in rf if r["status"] == "offen"]
    naechste = ("Verantwortlichen benennen: „Übernehmen“ oder „Zuweisen“." if not u["verantwortlich_id"] else
                ("Offene Rückfragen beantworten lassen." if offen else ("Umsetzung führen." if u["status"] != "abgeschlossen" else "Abgeschlossen.")))
    return {"vorhanden": True, "uebergabe": u, "fehlende_angaben": _fehlt(u), "rueckfragen": rf, "offene_rueckfragen": len(offen),
            "vertriebsuebergabe": vorher, "naechste_aktion": naechste}


@router.get("/kunden/{kid}/umsetzung")
def umsetzung_lesen(kid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return _antwort(cur, _id(kid))


@router.post("/kunden/{kid}/umsetzung/anlegen")
def umsetzung_anlegen(kid: str, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
        if not cur.fetchone():
            raise HTTPException(404, "Kunde nicht gefunden.")
        anlegen(cur, kid)
        audit(cur, user, "umsetzung_angelegt", kid, {})
        return _antwort(cur, kid)


class UebergabeIn(BaseModel):
    ziel: str | None = Field(default=None, max_length=2000)
    zusagen: str | None = Field(default=None, max_length=2000)
    sonder: str | None = Field(default=None, max_length=2000)
    termine: str | None = Field(default=None, max_length=1000)
    unterlagen: str | None = Field(default=None, max_length=2000)
    risiken: str | None = Field(default=None, max_length=2000)
    ansprechpartner: str | None = Field(default=None, max_length=500)


@router.put("/kunden/{kid}/umsetzung")
def umsetzung_bearbeiten(kid: str, data: UebergabeIn, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT 1 FROM umsetzungsuebergaben WHERE kunden_id=%s FOR UPDATE", (kid,))
        if not cur.fetchone():
            raise HTTPException(404, "Zuerst die Umsetzungsübergabe anlegen.")
        gesetzt = data.model_dump(exclude_unset=True)
        for f, w in gesetzt.items():
            cur.execute(f"UPDATE umsetzungsuebergaben SET {f}=%s, geaendert_am=now() WHERE kunden_id=%s", ((w or "").strip() or None, kid))
        audit(cur, user, "umsetzung_bearbeitet", kid, {"felder": sorted(gesetzt)})
        return _antwort(cur, kid)


@router.post("/kunden/{kid}/umsetzung/uebernehmen")
def umsetzung_uebernehmen(kid: str, user: dict = Depends(require_admin)):
    """Der angemeldete Mitarbeiter wird Projektverantwortlicher (auch als Vertretung für einen Ausgefallenen). Protokolliert den bisherigen Verantwortlichen."""
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT verantwortlich_id, verantwortlich_name, status FROM umsetzungsuebergaben WHERE kunden_id=%s FOR UPDATE", (kid,))
        u = cur.fetchone()
        if not u:
            raise HTTPException(404, "Zuerst die Umsetzungsübergabe anlegen.")
        if u["status"] == "abgeschlossen":
            raise HTTPException(409, "Die Umsetzung ist abgeschlossen.")
        if u["verantwortlich_id"] and str(u["verantwortlich_id"]) == str(user["id"]):
            return {"ok": True, **_antwort(cur, kid)}
        cur.execute("UPDATE umsetzungsuebergaben SET verantwortlich_id=%s, verantwortlich_name=%s, status=CASE WHEN status IN ('offen','rueckfrage') THEN 'uebernommen' ELSE status END, uebernommen_am=now(), uebernommen_von=%s, geaendert_am=now() WHERE kunden_id=%s",
                    (user["id"], user.get("name") or user["email"], user["email"], kid))
        cur.execute("UPDATE aufgaben SET zustaendig=%s WHERE kunden_id=%s AND status='offen' AND buchung_id IS NOT NULL AND (zustaendig IS NULL OR zustaendig=%s)",
                    (user.get("name") or user["email"], kid, u["verantwortlich_name"] or ""))
        audit(cur, user, "umsetzung_uebernommen", kid, {"vorher": u["verantwortlich_name"]})
        return {"ok": True, **_antwort(cur, kid)}


class ZuweisenIn(BaseModel):
    benutzer_id: str


@router.post("/kunden/{kid}/umsetzung/zuweisen")
def umsetzung_zuweisen(kid: str, data: ZuweisenIn, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT id, name, email FROM benutzer WHERE id=%s AND rolle='admin' AND aktiv", (_id(data.benutzer_id),))
        b = cur.fetchone()
        if not b:
            raise HTTPException(400, "Diesen aktiven Mitarbeiter gibt es nicht.")
        cur.execute("SELECT verantwortlich_name, status FROM umsetzungsuebergaben WHERE kunden_id=%s FOR UPDATE", (kid,))
        u = cur.fetchone()
        if not u:
            raise HTTPException(404, "Zuerst die Umsetzungsübergabe anlegen.")
        if u["status"] == "abgeschlossen":
            raise HTTPException(409, "Die Umsetzung ist abgeschlossen.")
        name = b["name"] or b["email"]
        cur.execute("UPDATE umsetzungsuebergaben SET verantwortlich_id=%s, verantwortlich_name=%s, status=CASE WHEN status IN ('offen','rueckfrage') THEN 'uebernommen' ELSE status END, uebernommen_am=now(), uebernommen_von=%s, geaendert_am=now() WHERE kunden_id=%s",
                    (b["id"], name, user["email"], kid))
        cur.execute("UPDATE aufgaben SET zustaendig=%s WHERE kunden_id=%s AND status='offen' AND buchung_id IS NOT NULL AND (zustaendig IS NULL OR zustaendig=%s)", (name, kid, u["verantwortlich_name"] or ""))
        audit(cur, user, "umsetzung_zugewiesen", kid, {"an": name, "vorher": u["verantwortlich_name"]})
        return {"ok": True, **_antwort(cur, kid)}


class RueckfrageIn(BaseModel):
    frage: str = Field(min_length=3, max_length=2000)
    an_typ: str = Field(pattern="^(closer|setter|admin)$")


@router.post("/kunden/{kid}/umsetzung/rueckfragen")
def rueckfrage_stellen(kid: str, data: RueckfrageIn, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT 1 FROM umsetzungsuebergaben WHERE kunden_id=%s FOR UPDATE", (kid,))
        if not cur.fetchone():
            raise HTTPException(404, "Zuerst die Umsetzungsübergabe anlegen.")
        cur.execute("""SELECT c.name AS closer, s.name AS setter FROM kunden k LEFT JOIN vertriebspartner c ON c.id=k.closer_id LEFT JOIN vertriebspartner s ON s.id=k.vertriebspartner_id WHERE k.id=%s""", (kid,))
        p = cur.fetchone()
        an = {"closer": p["closer"], "setter": p["setter"], "admin": "Inhaber/Verwaltung"}[data.an_typ]
        if not an:
            raise HTTPException(400, "Für diesen Kunden ist kein " + ("Closer" if data.an_typ == "closer" else "Setter") + " hinterlegt. Bitte an die Verwaltung richten.")
        cur.execute("INSERT INTO umsetzung_rueckfragen (kunden_id, frage, an_typ, an_name, gestellt_von) VALUES (%s,%s,%s,%s,%s) RETURNING id", (kid, data.frage.strip(), data.an_typ, an, user["email"]))
        rid = cur.fetchone()["id"]
        cur.execute("UPDATE umsetzungsuebergaben SET status=CASE WHEN status='abgeschlossen' THEN status ELSE 'rueckfrage' END, geaendert_am=now() WHERE kunden_id=%s", (kid,))
        audit(cur, user, "umsetzung_rueckfrage", kid, {"an": an})
        return {"ok": True, "id": rid, **_antwort(cur, kid)}


class AntwortIn(BaseModel):
    antwort: str = Field(min_length=2, max_length=2000)


def _beantworten(cur, kid: str, rid: str, text: str, von: str) -> None:
    cur.execute("UPDATE umsetzung_rueckfragen SET status='beantwortet', antwort=%s, beantwortet_von=%s, beantwortet_am=now() WHERE id=%s AND kunden_id=%s AND status='offen' RETURNING id", (text.strip(), von, rid, kid))
    if not cur.fetchone():
        raise HTTPException(409, "Diese Rückfrage ist schon beantwortet oder existiert nicht.")
    cur.execute("SELECT count(*) AS n FROM umsetzung_rueckfragen WHERE kunden_id=%s AND status='offen'", (kid,))
    if cur.fetchone()["n"] == 0:
        cur.execute("UPDATE umsetzungsuebergaben SET status=CASE WHEN verantwortlich_id IS NULL THEN 'offen' ELSE 'uebernommen' END, geaendert_am=now() WHERE kunden_id=%s AND status='rueckfrage'", (kid,))


@router.post("/kunden/{kid}/umsetzung/rueckfragen/{rid}/antwort")
def rueckfrage_antworten(kid: str, rid: str, data: AntwortIn, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT 1 FROM umsetzungsuebergaben WHERE kunden_id=%s FOR UPDATE", (kid,))
        _beantworten(cur, kid, _id(rid), data.antwort, user["email"])
        audit(cur, user, "umsetzung_rueckfrage_beantwortet", kid, {})
        return _antwort(cur, kid)


@router.post("/kunden/{kid}/umsetzung/abschliessen")
def umsetzung_abschliessen(kid: str, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT verantwortlich_id, status FROM umsetzungsuebergaben WHERE kunden_id=%s FOR UPDATE", (kid,))
        u = cur.fetchone()
        if not u:
            raise HTTPException(404, "Keine Umsetzungsübergabe vorhanden.")
        if u["status"] == "abgeschlossen":
            return {"ok": True, **_antwort(cur, kid)}
        cur.execute("SELECT count(*) AS n FROM umsetzung_rueckfragen WHERE kunden_id=%s AND status='offen'", (kid,))
        if cur.fetchone()["n"]:
            raise HTTPException(409, "Es gibt noch offene Rückfragen.")
        if not u["verantwortlich_id"]:
            raise HTTPException(409, "Es ist noch kein Projektverantwortlicher benannt.")
        cur.execute("UPDATE umsetzungsuebergaben SET status='abgeschlossen', geaendert_am=now() WHERE kunden_id=%s", (kid,))
        audit(cur, user, "umsetzung_abgeschlossen", kid, {})
        return {"ok": True, **_antwort(cur, kid)}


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
        cur.execute("SELECT 1 FROM umsetzungsuebergaben WHERE kunden_id=%s FOR UPDATE", (kid,))
        _beantworten(cur, kid, _id(rid), data.antwort, user["email"])
        audit(cur, user, "umsetzung_rueckfrage_beantwortet", kid, {"von": "vertrieb"})
    return {"ok": True}
