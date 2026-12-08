"""Go-live-Checkliste und Abnahmeprotokoll: Admin legt an und hakt ab, Kunde (Inhaber) bestätigt im Portal."""
import json

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from psycopg import errors
from pydantic import BaseModel, Field

from . import abnahme, mailer, push
from .db import tx
from .routes_zusammenarbeit import admin_empfaenger
from .security import audit, client_ip, rate_limit, require_admin, require_inhaber, require_kunde

admin = APIRouter(prefix="/api/admin")
kunde = APIRouter(prefix="/api/kunde")
SPALTEN = "id, kunden_id, beleg_id, titel, projektart, punkte, status, zur_abnahme_am, abgenommen_am, abgenommen_von, maengel, erstellt_am"


def _holen(cur, aid, sperre=False):
    try:
        cur.execute(f"SELECT {SPALTEN} FROM abnahmen WHERE id=%s" + (" FOR UPDATE" if sperre else ""), (aid,))
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Nicht gefunden.")
    a = cur.fetchone()
    if not a:
        raise HTTPException(404, "Nicht gefunden.")
    return a


# ---------------------------------------------------------------- Admin
class NeuIn(BaseModel):
    titel: str = Field(min_length=1, max_length=200)
    projektart: str = Field(default="website", pattern="^(website|ki|sonstiges)$")
    beleg_id: str | None = None


@admin.get("/kunden/{kid}/abnahmen")
def liste(kid: str, user: dict = Depends(require_admin)):
    try:
        with tx("admin") as cur:
            cur.execute("SELECT id, titel, projektart, status, abgenommen_am, abgenommen_von, erstellt_am, punkte FROM abnahmen WHERE kunden_id=%s ORDER BY erstellt_am DESC", (kid,))
            z = cur.fetchall()
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Kunde nicht gefunden.")
    for a in z:
        a["offen"] = abnahme.offene(a.pop("punkte"))
    return z


@admin.post("/kunden/{kid}/abnahmen")
def neu(kid: str, data: NeuIn, user: dict = Depends(require_admin)):
    try:
        with tx("admin") as cur:
            cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
            if not cur.fetchone():
                raise HTTPException(404, "Kunde nicht gefunden.")
            cur.execute("INSERT INTO abnahmen (kunden_id, beleg_id, titel, projektart, punkte, erstellt_von) VALUES (%s,%s,%s,%s,%s::jsonb,%s) RETURNING id",
                        (kid, data.beleg_id or None, data.titel.strip(), data.projektart, json.dumps(abnahme.vorlage(data.projektart)), user["email"]))
            aid = cur.fetchone()["id"]
            audit(cur, user, "abnahme_angelegt", kid, {"titel": data.titel})
    except (errors.InvalidTextRepresentation, errors.ForeignKeyViolation):
        raise HTTPException(404, "Kunde oder Angebot nicht gefunden.")
    return {"id": str(aid)}


@admin.get("/abnahmen/{aid}")
def holen(aid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return _holen(cur, aid)


class PunkteIn(BaseModel):
    titel: str | None = Field(default=None, min_length=1, max_length=200)
    punkte: list[dict] = Field(max_length=40)


@admin.put("/abnahmen/{aid}")
def aendern(aid: str, data: PunkteIn, user: dict = Depends(require_admin)):
    punkte = abnahme.punkte_pruefen(data.punkte)
    with tx("admin") as cur:
        a = _holen(cur, aid, True)
        if a["status"] not in ("entwurf", "mit_maengeln"):
            raise HTTPException(400, "Die Checkliste ist schon beim Kunden oder abgenommen und kann nicht mehr geändert werden. Bei Bedarf erst „Zurücknehmen“.")
        cur.execute("UPDATE abnahmen SET punkte=%s::jsonb, titel=COALESCE(%s, titel), geaendert_am=now() WHERE id=%s", (json.dumps(punkte), data.titel and data.titel.strip(), aid))
    return {"ok": True, "offen": abnahme.offene(punkte)}


@admin.post("/abnahmen/{aid}/zur-abnahme")
def zur_abnahme(aid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        a = _holen(cur, aid, True)
        if a["status"] not in ("entwurf", "mit_maengeln"):
            raise HTTPException(400, "Die Abnahme ist schon beim Kunden oder abgeschlossen.")
        if abnahme.offene(a["punkte"]):
            raise HTTPException(400, f"Es sind noch {abnahme.offene(a['punkte'])} Punkte offen. Bitte erst abhaken oder auf „entfällt“ setzen.")
        cur.execute("UPDATE abnahmen SET status='zur_abnahme', zur_abnahme_am=now(), maengel=NULL, abgenommen_am=NULL, abgenommen_von=NULL, geaendert_am=now() WHERE id=%s", (aid,))
        cur.execute("SELECT ansprechpartner, email FROM kunden WHERE id=%s", (a["kunden_id"],))
        k = cur.fetchone()
        ids = push.kunde(cur, a["kunden_id"])
        audit(cur, user, "abnahme_angefragt", a["kunden_id"], {"titel": a["titel"]})
    push.senden(ids, "Bitte Abnahme bestätigen", a["titel"], "/app", tag="abnahme-" + aid)
    gesendet = False
    if (k["email"] or "").strip():
        try:
            gesendet = mailer.abnahme_bitte(k["email"].strip(), k["ansprechpartner"], a["titel"])[0]
        except Exception:  # noqa: BLE001
            gesendet = False
    return {"ok": True, "mail": gesendet}


@admin.post("/abnahmen/{aid}/zuruecknehmen")
def zuruecknehmen(aid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        a = _holen(cur, aid, True)
        if a["status"] == "abgenommen":
            raise HTTPException(400, "Eine bestätigte Abnahme bleibt als Nachweis bestehen. Für Änderungen bitte eine neue Abnahme anlegen.")
        cur.execute("UPDATE abnahmen SET status='entwurf', zur_abnahme_am=NULL, geaendert_am=now() WHERE id=%s", (aid,))
        audit(cur, user, "abnahme_zurueckgenommen", a["kunden_id"], {})
    return {"ok": True}


@admin.get("/abnahmen/{aid}/pdf")
def pdf_admin(aid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        a = _holen(cur, aid)
        daten, name = abnahme.protokoll_pdf(cur, a)
    return Response(daten, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"'})


# ---------------------------------------------------------------- Kunde
@kunde.get("/abnahmen")
def k_liste(user: dict = Depends(require_kunde)):
    with tx("kunde", user["kunden_id"]) as cur:
        cur.execute(f"SELECT {SPALTEN} FROM abnahmen WHERE status <> 'entwurf' ORDER BY erstellt_am DESC LIMIT 20")
        z = cur.fetchall()
    for a in z:
        a.pop("beleg_id", None)
    return z


class BestaetigenIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    akzeptiert: bool
    maengel: str = Field(default="", max_length=3000)
    mit_vorbehalt: bool = False


@kunde.post("/abnahmen/{aid}/bestaetigen")
def bestaetigen(aid: str, data: BestaetigenIn, request: Request, user: dict = Depends(require_inhaber)):
    rate_limit("abnahme:" + str(user["kunden_id"]), 10, 600)
    if not data.akzeptiert:
        raise HTTPException(400, "Bitte bestätigen Sie die Abnahme mit dem Häkchen, oder geben Sie unten Ihre Hinweise ein.")
    if not _gueltig(aid):
        raise HTTPException(404, "Nicht gefunden.")
    hinweis = " ".join(data.maengel.split())
    with tx("system") as cur:
        cur.execute("SELECT id FROM abnahmen WHERE id=%s AND kunden_id=%s", (aid, user["kunden_id"]))
        if not cur.fetchone():
            raise HTTPException(404, "Nicht gefunden.")
        cur.execute("""UPDATE abnahmen SET status='abgenommen', abgenommen_am=now(), abgenommen_von=%s, abgenommen_ip=%s, maengel=%s, geaendert_am=now()
                       WHERE id=%s AND status='zur_abnahme' RETURNING titel""", (data.name.strip(), client_ip(request), (hinweis if data.mit_vorbehalt else "") or None, aid))
        a = cur.fetchone()
        if not a:
            raise HTTPException(400, "Diese Abnahme ist nicht (mehr) offen.")
        cur.execute("SELECT firma FROM kunden WHERE id=%s", (user["kunden_id"],))
        firma = cur.fetchone()["firma"]
        an = admin_empfaenger(cur) or ""
        cur.execute("INSERT INTO aufgaben (kunden_id, titel, beschreibung, zustaendig, faellig_am, quelle) VALUES (%s,%s,%s,%s,current_date,'manuell')",
                    (user["kunden_id"], f"Abnahme erhalten: Schlussrechnung prüfen ({a['titel']})", f"{firma} hat „{a['titel']}“ im Portal abgenommen." + (f" Vorbehalt: {hinweis}" if data.mit_vorbehalt and hinweis else ""), an))
        admins = push.admins(cur)
        audit(cur, user, "abnahme_bestaetigt", user["kunden_id"], {"titel": a["titel"], "vorbehalt": bool(data.mit_vorbehalt and hinweis)})
    push.senden(admins, "Abnahme bestätigt", f"{firma}: {a['titel']}", "/admin", tag="abnahme-ok-" + aid)
    return {"ok": True}


class MaengelIn(BaseModel):
    maengel: str = Field(min_length=3, max_length=3000)


@kunde.post("/abnahmen/{aid}/maengel")
def maengel_melden(aid: str, data: MaengelIn, user: dict = Depends(require_inhaber)):
    rate_limit("abnahme:" + str(user["kunden_id"]), 10, 600)
    if not _gueltig(aid):
        raise HTTPException(404, "Nicht gefunden.")
    text = " ".join(data.maengel.split())
    with tx("system") as cur:
        cur.execute("UPDATE abnahmen SET status='mit_maengeln', maengel=%s, abgenommen_am=now(), abgenommen_von=%s, geaendert_am=now() WHERE id=%s AND kunden_id=%s AND status='zur_abnahme' RETURNING titel",
                    (text, user["email"], aid, user["kunden_id"]))
        a = cur.fetchone()
        if not a:
            raise HTTPException(404, "Nicht gefunden oder nicht mehr offen.")
        cur.execute("SELECT firma FROM kunden WHERE id=%s", (user["kunden_id"],))
        firma = cur.fetchone()["firma"]
        cur.execute("INSERT INTO aufgaben (kunden_id, titel, beschreibung, zustaendig, faellig_am, quelle) VALUES (%s,%s,%s,%s,current_date,'manuell')",
                    (user["kunden_id"], f"Abnahme zurückgegeben: Hinweise klären ({a['titel']})", f"{firma}: {text}", admin_empfaenger(cur) or ""))
        admins = push.admins(cur)
        audit(cur, user, "abnahme_maengel", user["kunden_id"], {"titel": a["titel"]})
    push.senden(admins, "Abnahme mit Hinweisen zurückgegeben", f"{firma}: {a['titel']}", "/admin", tag="abnahme-m-" + aid)
    return {"ok": True}


@kunde.get("/abnahmen/{aid}/pdf")
def k_pdf(aid: str, user: dict = Depends(require_kunde)):
    if not _gueltig(aid):
        raise HTTPException(404, "Nicht gefunden.")
    with tx("kunde", user["kunden_id"]) as cur:
        cur.execute(f"SELECT {SPALTEN} FROM abnahmen WHERE id=%s AND status <> 'entwurf'", (aid,))
        a = cur.fetchone()
        if not a:
            raise HTTPException(404, "Nicht gefunden.")
        daten, name = abnahme.protokoll_pdf(cur, a)
    return Response(daten, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"', "X-Content-Type-Options": "nosniff"})


def _gueltig(aid: str) -> bool:
    import uuid
    try:
        uuid.UUID(str(aid))
        return True
    except ValueError:
        return False
