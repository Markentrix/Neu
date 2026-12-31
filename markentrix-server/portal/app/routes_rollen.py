"""Setter, Closer, Vertriebsleiter: Einstellungen (Admin), Closer zuteilen, Übergabe-Übersicht, Team des Leiters."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import closerablauf, config, mailer, push, rollen, terminpruefung, uebergabe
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
    uebersteuern: bool = False          # N07: nur Admin; bewusst trotz Terminkonflikt zuteilen (Begründung Pflicht, wird protokolliert)
    grund: str | None = None


@admin.put("/leads/{lid}/closer")
def closer_zuteilen(lid: str, data: CloserIn, user: dict = Depends(require_admin)):
    lid = _uuid(lid)
    with tx("admin") as cur:
        cur.execute("SELECT id, vertriebspartner_id, kunden_id FROM leads WHERE id=%s", (lid,))
        l = cur.fetchone()
        if not l:
            raise HTTPException(404, "Lead nicht gefunden.")
        name, meldung = None, None
        if data.closer_id:
            cid = _uuid(data.closer_id)
            cur.execute("SELECT name, status, unterrolle, email FROM vertriebspartner WHERE id=%s", (cid,))
            c = cur.fetchone()
            if not c or c["status"] != "aktiv":
                raise HTTPException(400, "Der Closer muss ein aktiver Vertriebler sein.")
            if c["unterrolle"] == "setter":
                raise HTTPException(400, "Dieser Vertriebler ist als Setter angelegt. Bitte zuerst die Rolle auf „Closer“ oder „Setter und Closer“ stellen.")
            if str(l["vertriebspartner_id"] or "") == cid:
                raise HTTPException(400, "Setter und Closer sind dieselbe Person. Dann ist keine Zuteilung nötig.")
            name = c["name"]
            ueber = terminpruefung.pruefen(cur, lid, cid, data.uebersteuern, data.grund)
            if ueber:
                terminpruefung.uebersteuert_protokollieren(cur, lid, ueber, data.grund, user["email"])
                audit(cur, user, "termin_pruefung_uebersteuert", None, {"lead": lid, "closer": cid, "grund": data.grund.strip(), "konflikte": ueber})
            cur.execute("UPDATE leads SET closer_id=%s, closer_zugeteilt_am=now(), closer_gesehen_am=NULL, uebergabe_erinnert=false, uebergabe_status=NULL, uebergabe_rueckfrage=NULL WHERE id=%s", (cid, lid))
            cur.execute("SELECT firma FROM leads WHERE id=%s", (lid,))
            firma = cur.fetchone()["firma"]
            meldung = (push.partner(cur, cid), push.partner(cur, l["vertriebspartner_id"]) if l["vertriebspartner_id"] else [], firma, c["email"], name)
        else:
            cur.execute("UPDATE leads SET closer_id=NULL, closer_zugeteilt_am=NULL WHERE id=%s", (lid,))
        closerablauf.termin_zuordnen(cur, lid)
        if l["kunden_id"]:
            cur.execute("UPDATE kunden SET closer_id=%s WHERE id=%s", (data.closer_id or None, l["kunden_id"]))
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,%s)", (lid, f"Closer zugeteilt: {name}" if name else "Closer-Zuteilung aufgehoben", user["email"]))
        audit(cur, user, "lead_closer", None, {"lead": lid, "closer": data.closer_id})
    if meldung:   # der Closer erfährt es sofort (Push und Mail), der Setter ebenfalls
        push.senden(meldung[0], "Neuer Lead für dich", f"{meldung[2]}: Du bist als Closer zugeteilt. Übergabe und Gesprächstermin stehen im Lead.", f"/vertrieb#lead/{lid}", f"closer-{lid}")
        push.senden(meldung[1], "Closer zugeteilt", f"{meldung[2]}: {meldung[4]} übernimmt das Gespräch.", f"/vertrieb#lead/{lid}", f"closer-{lid}")
        if meldung[3]:
            mailer.senden(meldung[3], f"Neuer Lead für dich: {meldung[2]}", f"Hallo {meldung[4]},\n\nDir wurde der Lead „{meldung[2]}“ als Closer zugeteilt. Die Übergabe mit allen Infos und den Gesprächstermin findest du im Portal:\n{config.BASE_URL}/vertrieb#lead/{lid}\n\nViele Grüße\nDein Markentrix-Team")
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
