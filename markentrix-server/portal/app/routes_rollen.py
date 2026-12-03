"""Setter, Closer, Vertriebsleiter: Einstellungen (Admin), Closer zuteilen, Übergabe-Übersicht, Team des Leiters."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import rollen, uebergabe
from .db import tx
from .routes_vertrieb import eigener_lead
from .security import audit, require_admin, require_vertrieb

admin = APIRouter(prefix="/api/admin")
vertrieb = APIRouter(prefix="/api/vertrieb")


def _uuid(v: str) -> str:
    try:
        return str(uuid.UUID(str(v)))
    except ValueError:
        raise HTTPException(404, "Nicht gefunden.")


@admin.get("/vertrieb/rollen-einstellung")
def einstellung_lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return {**rollen.einstellung(cur), "rollen": rollen.ROLLEN_TEXT}


class RollenIn(BaseModel):
    aufteilung_aktiv: bool = False
    setter_anteil: float = Field(default=25, ge=0, le=100)
    leiter_aktiv: bool = False
    leiter_prozent: float = Field(default=5, ge=0, le=100)


@admin.put("/vertrieb/rollen-einstellung")
def einstellung_setzen(data: RollenIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        rollen.speichern(cur, data.aufteilung_aktiv, data.setter_anteil, data.leiter_aktiv, data.leiter_prozent)
        audit(cur, user, "vertrieb_rollen_einstellung", None, data.model_dump())
    return {"ok": True}


class CloserIn(BaseModel):
    closer_id: str | None = None


@admin.put("/leads/{lid}/closer")
def closer_zuteilen(lid: str, data: CloserIn, user: dict = Depends(require_admin)):
    lid = _uuid(lid)
    with tx("admin") as cur:
        cur.execute("SELECT id, vertriebspartner_id, kunden_id FROM leads WHERE id=%s", (lid,))
        l = cur.fetchone()
        if not l:
            raise HTTPException(404, "Lead nicht gefunden.")
        name = None
        if data.closer_id:
            cid = _uuid(data.closer_id)
            cur.execute("SELECT name, status, unterrolle FROM vertriebspartner WHERE id=%s", (cid,))
            c = cur.fetchone()
            if not c or c["status"] != "aktiv":
                raise HTTPException(400, "Der Closer muss ein aktiver Vertriebler sein.")
            if c["unterrolle"] == "setter":
                raise HTTPException(400, "Dieser Vertriebler ist als Setter angelegt. Bitte zuerst die Rolle auf „Closer“ oder „Setter und Closer“ stellen.")
            if str(l["vertriebspartner_id"] or "") == cid:
                raise HTTPException(400, "Setter und Closer sind dieselbe Person. Dann ist keine Zuteilung nötig.")
            name = c["name"]
            cur.execute("UPDATE leads SET closer_id=%s, closer_zugeteilt_am=now() WHERE id=%s", (cid, lid))
        else:
            cur.execute("UPDATE leads SET closer_id=NULL, closer_zugeteilt_am=NULL WHERE id=%s", (lid,))
        if l["kunden_id"]:
            cur.execute("UPDATE kunden SET closer_id=%s WHERE id=%s", (data.closer_id or None, l["kunden_id"]))
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,%s)", (lid, f"Closer zugeteilt: {name}" if name else "Closer-Zuteilung aufgehoben", user["email"]))
        audit(cur, user, "lead_closer", None, {"lead": lid, "closer": data.closer_id})
    return {"ok": True}


@admin.get("/leads/{lid}/uebergabe")
def uebergabe_admin(lid: str, user: dict = Depends(require_admin)):
    lid = _uuid(lid)
    with tx("admin") as cur:
        cur.execute("SELECT 1 FROM leads WHERE id=%s", (lid,))
        if not cur.fetchone():
            raise HTTPException(404, "Lead nicht gefunden.")
        return uebergabe.uebersicht(cur, lid)


@admin.get("/kunden/{kid}/uebergabe")
def uebergabe_kunde(kid: str, user: dict = Depends(require_admin)):
    kid = _uuid(kid)
    with tx("admin") as cur:
        cur.execute("SELECT inhalt, erstellt_am FROM kunden_uebergabe WHERE kunden_id=%s", (kid,))
        r = cur.fetchone()
    return {"uebergabe": r["inhalt"] if r else None, "erstellt_am": r["erstellt_am"].isoformat() if r else None}


@vertrieb.get("/leads/{lid}/uebergabe")
def uebergabe_vertrieb(lid: str, user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        l = eigener_lead(cur, lid, user["vertriebspartner_id"])
        return uebergabe.uebersicht(cur, l["id"])


@vertrieb.get("/rolle")
def meine_rolle(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        cur.execute("SELECT unterrolle FROM vertriebspartner WHERE id=%s", (user["vertriebspartner_id"],))
        r = cur.fetchone()
    u = r["unterrolle"] if r else "beides"
    return {"unterrolle": u, "text": rollen.ROLLEN_TEXT.get(u, u), "leiter": u == "leiter"}


@vertrieb.get("/team")
def team(user: dict = Depends(require_vertrieb)):
    """Für den Vertriebsleiter: die von ihm angeworbenen Vertriebler und seine Leiter-Provision."""
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        cur.execute("SELECT unterrolle FROM vertriebspartner WHERE id=%s", (pid,))
        r = cur.fetchone()
        if not r or r["unterrolle"] != "leiter":
            raise HTTPException(403, "Nur für den Vertriebsleiter.")
        cur.execute("""SELECT v.id, v.name, v.status, v.unterrolle,
                       (SELECT count(*) FROM leads l WHERE l.vertriebspartner_id=v.id AND l.status NOT IN ('gewonnen','verloren','tot','gesperrt')) AS offene_leads,
                       (SELECT count(*) FROM kunden k WHERE k.vertriebspartner_id=v.id OR k.closer_id=v.id) AS kunden
                       FROM vertriebspartner v WHERE v.angeworben_von=%s ORDER BY lower(v.name)""", (pid,))
        mitglieder = cur.fetchall()
        cur.execute("""SELECT coalesce(sum(betrag_cent),0)::bigint AS s FROM provisionen WHERE vertriebspartner_id=%s AND art='leiter' AND status<>'storniert'""", (pid,))
        s = cur.fetchone()["s"]
        e = rollen.einstellung(cur)
    return {"mitglieder": mitglieder, "leiter_provision_cent": s, "leiter_aktiv": e["leiter_aktiv"], "leiter_prozent": e["leiter_prozent"]}
