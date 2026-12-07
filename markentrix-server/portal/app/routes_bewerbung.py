"""Öffentliche Bewerbungsseite für Vertriebler (/bewerbung) mit Admin-Liste. Standard: aus. Rechtliche Texte vom Anwalt prüfen lassen."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from . import einstellungen, push, zugang
from .db import tx
from .security import EMAIL_RE, audit, client_ip, rate_limit, require_admin

public = APIRouter(prefix="/api/public")
admin = APIRouter(prefix="/api/admin/bewerbungen")
AUFBEWAHRUNG_TAGE = 180


class BewerbungIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=254)
    telefon: str | None = Field(default=None, max_length=60)
    ort: str | None = Field(default=None, max_length=80)
    erfahrung: str | None = Field(default=None, max_length=1500)
    nachricht: str | None = Field(default=None, max_length=1500)
    einwilligung: bool = False
    website: str | None = Field(default=None, max_length=200)   # Honigtopf: bleibt für Menschen leer


def _aktiv(cur) -> bool:
    return bool((einstellungen.lesen(cur, "bewerbung") or {}).get("aktiv"))


@public.get("/bewerbung")
def status():
    with tx("system") as cur:
        return {"aktiv": _aktiv(cur), "aufbewahrung_tage": AUFBEWAHRUNG_TAGE}


@public.post("/bewerbung")
def senden(data: BewerbungIn, request: Request):
    rate_limit("bewerbung:" + client_ip(request), 10, 3600)
    if data.website:   # Roboter: so tun, als wäre es angekommen
        return {"ok": True}
    if not data.einwilligung:
        raise HTTPException(400, "Bitte stimmen Sie der Verarbeitung Ihrer Angaben zu.")
    if not EMAIL_RE.match(data.email.strip()):
        raise HTTPException(400, "Die E-Mail-Adresse ist ungültig.")
    with tx("system") as cur:
        if not _aktiv(cur):
            raise HTTPException(404, "Bewerbungen sind im Moment nicht möglich.")
        cur.execute("DELETE FROM vertrieb_bewerbungen WHERE status <> 'eingeladen' AND erstellt_am < now() - make_interval(days => %s)", (AUFBEWAHRUNG_TAGE,))
        cur.execute("INSERT INTO vertrieb_bewerbungen (name, email, telefon, ort, erfahrung, nachricht) VALUES (%s,%s,%s,%s,%s,%s)",
                    (data.name.strip(), data.email.strip().lower(), data.telefon, data.ort, data.erfahrung, data.nachricht))
    with tx("admin") as cur:
        push.senden(push.admins(cur), "Neue Vertriebs-Bewerbung", data.name.strip(), "/admin#vertrieb", "bewerbung")
    return {"ok": True}


@admin.get("")
def liste(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("SELECT id, name, email, telefon, ort, erfahrung, nachricht, status, erstellt_am FROM vertrieb_bewerbungen ORDER BY (status='neu') DESC, erstellt_am DESC LIMIT 200")
        zeilen = cur.fetchall()
        return {"aktiv": _aktiv(cur), "bewerbungen": zeilen, "aufbewahrung_tage": AUFBEWAHRUNG_TAGE}


@admin.put("/aktiv")
def aktiv_setzen(data: dict, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "bewerbung", {"aktiv": bool(data.get("aktiv"))})
        audit(cur, user, "bewerbung_schalter", None, {"aktiv": bool(data.get("aktiv"))})
    return {"ok": True}


@admin.post("/{bid}/einladen")
def einladen(bid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("SELECT * FROM vertrieb_bewerbungen WHERE id=%s", (bid,))
        b = cur.fetchone()
        if not b:
            raise HTTPException(404, "Bewerbung nicht gefunden.")
        if b["status"] == "eingeladen":
            raise HTTPException(409, "Diese Person wurde schon eingeladen.")
        cur.execute("INSERT INTO vertriebspartner (name, email, telefon, status) VALUES (%s,%s,%s,'aktiv') RETURNING id", (b["name"], b["email"], b["telefon"]))
        pid = cur.fetchone()["id"]
        link = zugang.link_erzeugen(cur, b["email"], b["name"], "vertrieb", partner_id=pid)
        cur.execute("UPDATE vertrieb_bewerbungen SET status='eingeladen', partner_id=%s WHERE id=%s", (pid, bid))
        audit(cur, user, "bewerbung_eingeladen", None, {"partner": str(pid)})
    return {"ok": True, "mail": zugang.per_mail(b["email"], b["name"], link, "vertrieb"), "einladungslink": link}


@admin.post("/{bid}/ablehnen")
def ablehnen(bid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("UPDATE vertrieb_bewerbungen SET status='abgelehnt' WHERE id=%s AND status='neu'", (bid,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Bewerbung nicht gefunden.")
    return {"ok": True}


@admin.delete("/{bid}")
def loeschen(bid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("DELETE FROM vertrieb_bewerbungen WHERE id=%s", (bid,))
        audit(cur, user, "bewerbung_geloescht", None, {})
    return {"ok": True}
