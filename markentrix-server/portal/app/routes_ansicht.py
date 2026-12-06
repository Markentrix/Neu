"""„Ansicht als“: Der Admin sieht das Portal genau so, wie es ein Kunde oder ein Vertriebler sieht (Aufbau, Menüs, Module, Daten).
Nur lesen: Jede Änderung ist gesperrt (security.current_user). Die Sitzung läuft nach 30 Minuten ab. Start und Ende stehen im Protokoll.
Der Admin-Zugang bleibt im Cookie „mk_zurueck“ erhalten, damit „Ansicht beenden“ ihn ohne neue Anmeldung zurückholt."""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from . import config
from .db import tx
from .security import COOKIE, audit, client_ip, new_token, require_voll, token_hash, current_user

router = APIRouter(prefix="/api")
ZURUECK = "mk_zurueck"
MINUTEN = 30


class AnsichtIn(BaseModel):
    kunden_id: str | None = None
    vertriebspartner_id: str | None = None


@router.post("/admin/ansicht")
def starten(d: AnsichtIn, request: Request, response: Response, admin: dict = Depends(require_voll)):
    if bool(d.kunden_id) == bool(d.vertriebspartner_id):
        raise HTTPException(400, "Bitte entweder einen Kunden oder einen Vertriebler angeben.")
    admin_token = request.cookies.get(COOKIE)
    with tx("system") as cur:
        if d.kunden_id:
            wo, wert, ziel = "kunden_id = %s AND rolle = 'kunde' AND kunden_rolle = 'inhaber'", d.kunden_id, "/app"
        else:
            wo, wert, ziel = ("vertriebspartner_id = %s AND rolle = 'vertrieb' AND NOT EXISTS (SELECT 1 FROM vertriebspartner p WHERE p.id = vertriebspartner_id AND p.status = 'beendet')",
                              d.vertriebspartner_id, "/vertrieb")
        try:
            cur.execute(f"SELECT id, email, name, kunden_id FROM benutzer WHERE {wo} AND aktiv AND (zugang_bis IS NULL OR zugang_bis >= current_date) ORDER BY erstellt_am LIMIT 1", (wert,))
        except Exception:  # noqa: BLE001 - ungültige ID
            raise HTTPException(404, "Nicht gefunden.")
        z = cur.fetchone()
        if not z:
            raise HTTPException(404, "Dafür gibt es keinen aktiven Zugang, den man ansehen könnte. Bitte zuerst einen Zugang anlegen oder freigeben.")
        tok = new_token()
        cur.execute("INSERT INTO sitzungen (token_hash, benutzer_id, ablauf, ip, ansicht_von) VALUES (%s,%s,now()+make_interval(mins=>%s),%s,%s)",
                    (token_hash(tok), z["id"], MINUTEN, client_ip(request), admin["id"]))
        audit(cur, admin, "ansicht_start", z["kunden_id"], {"ziel_benutzer": str(z["id"]), "ziel": z["name"] or z["email"]})
    flags = dict(httponly=True, secure=config.COOKIE_SECURE, samesite="lax", path="/", max_age=(MINUTEN + 5) * 60)
    if admin_token:
        response.set_cookie(ZURUECK, admin_token, **flags)
    response.set_cookie(COOKIE, tok, **flags)
    return {"ziel": ziel, "name": z["name"] or z["email"]}


@router.post("/ansicht/beenden")
def beenden(request: Request, response: Response, user: dict = Depends(current_user)):
    if not user.get("ansicht_von"):
        raise HTTPException(400, "Es läuft keine Ansicht.")
    with tx("system") as cur:
        cur.execute("DELETE FROM sitzungen WHERE token_hash = %s", (token_hash(request.cookies.get(COOKIE) or ""),))
        zurueck = request.cookies.get(ZURUECK)
        ok = False
        if zurueck:
            cur.execute("SELECT 1 FROM sitzungen WHERE token_hash = %s AND benutzer_id = %s AND ablauf > now() AND ansicht_von IS NULL", (token_hash(zurueck), user["ansicht_von"]))
            ok = cur.fetchone() is not None
        audit(cur, {"id": user["ansicht_von"]}, "ansicht_ende", user["kunden_id"], {"ziel_benutzer": str(user["id"])})
    if ok:
        response.set_cookie(COOKIE, zurueck, httponly=True, secure=config.COOKIE_SECURE, samesite="lax", path="/", max_age=config.SESSION_HOURS * 3600)
    else:
        response.delete_cookie(COOKIE, path="/")
    response.delete_cookie(ZURUECK, path="/")
    return {"ziel": "/admin" if ok else "/login"}
