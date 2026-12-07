"""Feedback an Vertriebler („Dein Fokus diese Woche“) und der Wochenplan der ersten Wochen.
Der Admin schreibt eine kurze Notiz, der Vertriebler sieht sie auf „Heute“ mit Link zum passenden Thema. Gelesen wird sie von ihm bestätigt."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import push, rollenstart
from .db import tx
from .security import audit, require_admin, require_vertrieb

admin = APIRouter(prefix="/api/admin/vertrieb/partner")
vertrieb = APIRouter(prefix="/api/vertrieb")
THEMEN = {"leitfaden": ("Telefonleitfaden", "#leitfaden"), "uebung": ("Übungsmodus", "#uebung"), "zahlen": ("Meine Zahlen", "#uebersicht"), "spielregeln": ("Spielregeln", "#spielregeln")}
FRIST_TAGE = 14


class FeedbackIn(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    thema: str | None = None


@admin.get("/{pid}/feedback")
def liste(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("SELECT id, text, thema, erstellt_am, gelesen_am FROM vertrieb_feedback WHERE partner_id=%s ORDER BY erstellt_am DESC LIMIT 10", (pid,))
        return {"liste": cur.fetchall(), "themen": {k: v[0] for k, v in THEMEN.items()}}


@admin.post("/{pid}/feedback")
def neu(pid: str, d: FeedbackIn, user: dict = Depends(require_admin)):
    if d.thema and d.thema not in THEMEN:
        raise HTTPException(400, "Unbekanntes Thema.")
    with tx("admin") as cur:
        cur.execute("SELECT 1 FROM vertriebspartner WHERE id=%s", (pid,))
        if not cur.fetchone():
            raise HTTPException(404, "Vertriebler nicht gefunden.")
        cur.execute("INSERT INTO vertrieb_feedback (partner_id, text, thema, von) VALUES (%s,%s,%s,%s)", (pid, d.text.strip(), d.thema or None, user["email"]))
        ids = push.partner(cur, pid)
        audit(cur, user, "vertrieb_feedback", None, {"partner": pid})
    if ids:
        push.senden(ids, "Neues Feedback von Markentrix", d.text.strip()[:140], "/vertrieb#heute", "feedback")
    return {"ok": True, "zugestellt": bool(ids)}


@admin.delete("/{pid}/feedback/{fid}")
def loeschen(pid: str, fid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("DELETE FROM vertrieb_feedback WHERE id=%s AND partner_id=%s", (fid, pid))
        if cur.rowcount == 0:
            raise HTTPException(404, "Feedback nicht gefunden.")
        audit(cur, user, "vertrieb_feedback_geloescht", None, {"partner": pid})
    return {"ok": True}


@vertrieb.get("/fokus")
def fokus(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        cur.execute("""SELECT id, text, thema, erstellt_am, gelesen_am FROM vertrieb_feedback
                       WHERE partner_id=%s AND erstellt_am > now() - make_interval(days => %s) ORDER BY erstellt_am DESC LIMIT 1""", (user["vertriebspartner_id"], FRIST_TAGE))
        f = cur.fetchone()
    if not f:
        return {"fokus": None}
    t = THEMEN.get(f["thema"])
    return {"fokus": {"id": f["id"], "text": f["text"], "datum": f["erstellt_am"], "gelesen": bool(f["gelesen_am"]), "thema": t[0] if t else None, "link": t[1] if t else None}}


@vertrieb.post("/fokus/{fid}/gelesen")
def gelesen(fid: str, user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        cur.execute("UPDATE vertrieb_feedback SET gelesen_am=COALESCE(gelesen_am, now()) WHERE id=%s AND partner_id=%s", (fid, user["vertriebspartner_id"]))
    return {"ok": True}


@vertrieb.get("/startwoche")
def startwoche(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        return {"plan": rollenstart.plan(cur, user["vertriebspartner_id"])}
