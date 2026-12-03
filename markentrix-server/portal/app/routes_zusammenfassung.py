"""Zusammenfassung Erstgespräch je Lead: Entwurf aus dem Gesprächsbogen, bearbeiten, als PDF ansehen und per E-Mail an den Lead senden.
Admin: jeder Lead. Vertriebler: nur eigene Leads. Gesendet wird nur auf ausdrücklichen Klick, nie automatisch."""
import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from . import mailer, rechtstexte, zusammenfassung as zf
from .db import tx
from .routes_leadangebot import BLOCKIERT
from .routes_vertrieb import eigener_lead
from .security import EMAIL_RE, audit, rate_limit, require_admin, require_vertrieb

admin = APIRouter(prefix="/api/admin/leads")
vertrieb = APIRouter(prefix="/api/vertrieb/leads")


def _id(v: str) -> str:
    try:
        return str(uuid.UUID(str(v)))
    except ValueError:
        raise HTTPException(404, "Nicht gefunden.")


def _lead_admin(cur, lid):
    cur.execute("SELECT * FROM leads WHERE id=%s", (lid,))
    l = cur.fetchone()
    if not l:
        raise HTTPException(404, "Lead nicht gefunden.")
    return l


def _termin(cur, lid) -> str:
    """Nächster gebuchter Termin des Leads als Text („Freitag, 04.12.2026, 10:00 Uhr“)."""
    cur.execute("""SELECT start AT TIME ZONE 'Europe/Berlin' AS lokal FROM gespraechstermine WHERE lead_id=%s AND status='gebucht' AND start > now() ORDER BY start LIMIT 1""", (lid,))
    r = cur.fetchone()
    if not r:
        return ""
    tage = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
    t = r["lokal"]
    return f"{tage[t.weekday()]}, {t:%d.%m.%Y}, {t:%H:%M} Uhr"


def _lesen(cur, l) -> dict:
    lid = str(l["id"])
    cur.execute("SELECT inhalt, geaendert_am FROM lead_zusammenfassungen WHERE lead_id=%s AND status='entwurf'", (lid,))
    e = cur.fetchone()
    cur.execute("SELECT id, gesendet_am, gesendet_an, gesendet_von FROM lead_zusammenfassungen WHERE lead_id=%s AND status='gesendet' ORDER BY gesendet_am DESC", (lid,))
    gesendet = [{"id": str(x["id"]), "gesendet_am": x["gesendet_am"].isoformat(), "an": x["gesendet_an"], "von": x["gesendet_von"]} for x in cur.fetchall()]
    return {"entwurf": e["inhalt"] if e else None, "geaendert_am": e["geaendert_am"].isoformat() if e else None, "gesendet": gesendet,
            "email": l.get("email") or "", "gesperrt": l["status"] in BLOCKIERT, "mail_eingerichtet": mailer.konfiguriert(),
            "offene_platzhalter": zf.platzhalter(e["inhalt"]) if e else []}


def _neu_aus_bogen(cur, l, user) -> dict:
    cur.execute("SELECT antworten FROM lead_gespraechsbogen WHERE lead_id=%s", (str(l["id"]),))
    r = cur.fetchone()
    inh = zf.entwurf(l, (r["antworten"] if r else {}) or {}, _termin(cur, str(l["id"])))
    cur.execute("""INSERT INTO lead_zusammenfassungen (lead_id, inhalt) VALUES (%s,%s::jsonb)
                   ON CONFLICT (lead_id) WHERE status='entwurf' DO UPDATE SET inhalt=EXCLUDED.inhalt, geaendert_am=now()""", (str(l["id"]), json.dumps(inh)))
    audit(cur, user, "lead_zusammenfassung_entwurf", None, {"id": str(l["id"])})
    return inh


def _speichern(cur, l, roh: dict, user) -> dict:
    inh = zf.pruefen(roh)
    cur.execute("""INSERT INTO lead_zusammenfassungen (lead_id, inhalt) VALUES (%s,%s::jsonb)
                   ON CONFLICT (lead_id) WHERE status='entwurf' DO UPDATE SET inhalt=EXCLUDED.inhalt, geaendert_am=now()""", (str(l["id"]), json.dumps(inh)))
    return {"ok": True, "offene_platzhalter": zf.platzhalter(inh)}


def _entwurf_pdf(cur, l) -> tuple[bytes, str]:
    cur.execute("SELECT inhalt FROM lead_zusammenfassungen WHERE lead_id=%s AND status='entwurf'", (str(l["id"]),))
    e = cur.fetchone()
    if not e:
        raise HTTPException(404, "Es gibt noch keinen Entwurf.")
    return zf.pdf_bauen(e["inhalt"], l, rechtstexte.firma(cur)), "Zusammenfassung-Erstgespraech.pdf"


class SendenIn(BaseModel):
    an: str = Field(default="", max_length=254)


def _senden(cur, l, data: SendenIn, user) -> dict:
    if l["status"] in BLOCKIERT:
        raise HTTPException(409, "An diesen Lead darf nichts gesendet werden (gesperrt oder verloren).")
    an = (data.an or l.get("email") or "").strip()
    if not EMAIL_RE.match(an):
        raise HTTPException(422, "Bitte eine gültige E-Mail-Adresse angeben.")
    if not mailer.konfiguriert():
        raise HTTPException(409, "Der Mail-Versand ist noch nicht eingerichtet (Admin → Einstellungen → E-Mail).")
    cur.execute("SELECT id, inhalt FROM lead_zusammenfassungen WHERE lead_id=%s AND status='entwurf' FOR UPDATE", (str(l["id"]),))
    e = cur.fetchone()
    if not e:
        raise HTTPException(404, "Es gibt noch keinen Entwurf.")
    offen = zf.platzhalter(e["inhalt"])
    if offen:
        raise HTTPException(409, f"Es gibt noch {len(offen)} ausfüllbare Stelle(n) in ⟦…⟧. Bitte zuerst ausfüllen oder löschen: {offen[0]}")
    f = rechtstexte.firma(cur)
    daten = zf.pdf_bauen(e["inhalt"], l, f)
    name = (l.get("ansprechpartner") or "").strip()
    text = (f"{'Guten Tag ' + name + ',' if name else 'Guten Tag,'}\n\nvielen Dank für das Gespräch. Wie besprochen finden Sie die Zusammenfassung im Anhang."
            "\n\nWenn Sie Fragen haben oder etwas ergänzen möchten, antworten Sie einfach auf diese E-Mail." + mailer.SIGNATUR)
    ok, grund = mailer.senden(an, f"Zusammenfassung unseres Gesprächs, {l['firma']}", text, ("Zusammenfassung-Erstgespraech.pdf", daten, "application/pdf"), lead_id=str(l["id"]), art="zusammenfassung")
    if not ok:
        raise HTTPException(502, "Die E-Mail konnte nicht gesendet werden: " + (grund or "Unbekannter Fehler"))
    cur.execute("UPDATE lead_zusammenfassungen SET status='gesendet', pdf=%s, gesendet_am=now(), gesendet_an=%s, gesendet_von=%s, geaendert_am=now() WHERE id=%s",
                (daten, an, user["email"], e["id"]))
    cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,%s,%s,%s)", (str(l["id"]), "mail_gesendet", f"Zusammenfassung Erstgespräch per E-Mail an {an} gesendet", user["email"]))
    audit(cur, user, "lead_zusammenfassung_gesendet", None, {"id": str(l["id"]), "an": an})
    return {"ok": True, "an": an}


def _alt_pdf(cur, l, zid) -> Response:
    cur.execute("SELECT pdf FROM lead_zusammenfassungen WHERE id=%s AND lead_id=%s AND status='gesendet'", (_id(zid), str(l["id"])))
    r = cur.fetchone()
    if not r or not r["pdf"]:
        raise HTTPException(404, "Nicht gefunden.")
    return Response(bytes(r["pdf"]), media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="Zusammenfassung-Erstgespraech.pdf"'})


def _pdf_antwort(daten: bytes, name: str) -> Response:
    return Response(daten, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"', "Cache-Control": "no-store"})


def _paar(router, holen, dep):
    """Gleiche Routen für Admin und Vertrieb; `holen(cur, lid, user)` liefert den Lead oder wirft 404."""
    @router.get("/{lid}/zusammenfassung")
    def lesen(lid: str, user: dict = Depends(dep)):
        with tx("system") as cur:
            return _lesen(cur, holen(cur, _id(lid), user))

    @router.post("/{lid}/zusammenfassung/entwurf")
    def entwurf_neu(lid: str, user: dict = Depends(dep)):
        with tx("system") as cur:
            l = holen(cur, _id(lid), user)
            _neu_aus_bogen(cur, l, user)
            return _lesen(cur, l)

    @router.put("/{lid}/zusammenfassung")
    def speichern(lid: str, daten: dict, user: dict = Depends(dep)):
        with tx("system") as cur:
            return _speichern(cur, holen(cur, _id(lid), user), daten, user)

    @router.get("/{lid}/zusammenfassung/pdf")
    def vorschau(lid: str, user: dict = Depends(dep)):
        with tx("system") as cur:
            return _pdf_antwort(*_entwurf_pdf(cur, holen(cur, _id(lid), user)))

    @router.get("/{lid}/zusammenfassung/{zid}/pdf")
    def gesendet_pdf(lid: str, zid: str, user: dict = Depends(dep)):
        with tx("system") as cur:
            return _alt_pdf(cur, holen(cur, _id(lid), user), zid)

    @router.delete("/{lid}/zusammenfassung")
    def entwurf_weg(lid: str, user: dict = Depends(dep)):
        with tx("system") as cur:
            l = holen(cur, _id(lid), user)
            cur.execute("DELETE FROM lead_zusammenfassungen WHERE lead_id=%s AND status='entwurf'", (str(l["id"]),))
        return {"ok": True}

    @router.post("/{lid}/zusammenfassung/senden")
    def senden(lid: str, data: SendenIn, user: dict = Depends(dep)):
        rate_limit("zusammenfassung:" + user["email"], 20, 3600)
        with tx("system") as cur:
            return _senden(cur, holen(cur, _id(lid), user), data, user)


_paar(admin, lambda cur, lid, user: _lead_admin(cur, lid), require_admin)
_paar(vertrieb, lambda cur, lid, user: eigener_lead(cur, lid, user["vertriebspartner_id"]), require_vertrieb)
