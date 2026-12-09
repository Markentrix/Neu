"""Website-Dienste: Gutschein-Codes (erzeugen, per Mail senden) und Gutschein von Hand anlegen (Kauf per Mail, Telefon oder im Laden).
Anfragen, Zahlungslink und Storno stehen in routes_sitedienste.py."""
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import sitedienste as sd
from .db import tx
from .routes_sitedienste import CODE_RE, _gutschein_holen
from .security import EMAIL_RE, audit, rate_limit, require_inhaber

kunde = APIRouter(prefix="/api/kunde/website-dienste")

CODE_ZEICHEN = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"      # ohne 0, O, 1, I: gut ablesbar


def _neuer_code(cur, kid) -> str:
    """Zufälliger Code, nicht zu erraten (wichtig, sobald Gutscheine im Shop eingelöst werden können). Form XXXX-XXXX-XXXX."""
    for _ in range(20):
        code = "-".join("".join(secrets.choice(CODE_ZEICHEN) for _ in range(4)) for _ in range(3))
        cur.execute("SELECT 1 FROM website_gutscheine WHERE kunden_id=%s AND lower(code)=lower(%s)", (kid, code))
        if not cur.fetchone():
            return code
    raise HTTPException(500, "Bitte noch einmal versuchen.")


@kunde.get("/gutscheine/code-vorschlag")
def k_gutschein_code_vorschlag(user: dict = Depends(require_inhaber)):
    with tx("system") as cur:
        return {"code": _neuer_code(cur, user["kunden_id"])}


class GutscheinCodeIn(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    hinweis: str = Field(default="", max_length=600)


@kunde.post("/gutscheine/{gid}/code")
def k_gutschein_code(gid: str, data: GutscheinCodeIn, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    rate_limit("gutcode:" + str(kid), 60, 600)
    code = data.code.strip()
    if not CODE_RE.match(code):
        raise HTTPException(400, "Bitte einen Code mit 3 bis 40 Zeichen eintragen (Buchstaben, Zahlen, Bindestrich).")
    with tx("system") as cur:
        g = _gutschein_holen(cur, gid, kid)
    _code_vergeben(kid, user, g, code, data.hinweis, True)
    return {"ok": True}


def _code_vergeben(kid, user, g: dict, code: str, hinweis_text: str, mailen: bool) -> bool:
    """Setzt den Code, berechnet die Gültigkeit, schickt (wenn gewünscht und möglich) die Mail und markiert den Gutschein als gesendet. True, wenn eine Mail rausging."""
    gid = str(g["id"])
    with tx("system") as cur:
        cur.execute("SELECT 1 FROM website_gutscheine WHERE kunden_id=%s AND id<>%s AND lower(code)=lower(%s) AND status='gesendet'", (kid, gid, code))
        if cur.fetchone():
            raise HTTPException(409, "Diesen Code haben Sie schon an jemand anderen gesendet. Bitte einen neuen Code wählen.")
        cur.execute("SELECT firma FROM kunden WHERE id=%s", (kid,))
        firma = cur.fetchone()["firma"]
        cur.execute("SELECT gutschein_monate FROM shop_einstellungen WHERE kunden_id=%s", (kid,))
        mon = cur.fetchone()
        monate = mon["gutschein_monate"] if mon else 36
        cur.execute("SELECT coalesce(%s::date, (current_date + make_interval(months => %s))::date) AS bis", (g["gueltig_bis"], monate))
        bis = cur.fetchone()["bis"]
    betrag = f" über {g['betrag']:.2f}".replace(".", ",") + " €" if g["betrag"] is not None else ""
    fuer = f"\nFür: {g['empfaenger']}" if g["empfaenger"] else ""
    widmung = f"\nWidmung: {g['widmung']}" if g["widmung"] else ""
    hinweis = f"\n{hinweis_text.strip()}\n" if hinweis_text.strip() else ""
    text = (f"Guten Tag {g['name']},\n\nvielen Dank, Ihre Zahlung ist bei uns eingegangen. Hier ist Ihr Gutschein{betrag}:{fuer}{widmung}\n\n"
            f"Gutschein-Code: {code}\nGültig bis: {bis.strftime('%d.%m.%Y')}\n{hinweis}\nBitte nennen Sie den Code bei Ihrem Besuch oder bei der Buchung.\n\nViele Grüße\n{firma}")
    gemailt = False
    if mailen and g["email"]:
        ok, via = sd.kundenmail(kid, g["email"], f"Ihr Gutschein bei {firma} ({g['ref']})", text, art="kontakt")
        if not ok:
            raise HTTPException(502, "Die E-Mail konnte nicht gesendet werden: " + str(via)[:200])
        gemailt = True
    with tx("system") as cur:
        cur.execute("UPDATE website_gutscheine SET status='gesendet', code=%s, gesendet_am=now(), gueltig_bis=%s WHERE id=%s AND kunden_id=%s", (code, bis, gid, kid))
        audit(cur, user, "website_gutschein_code", kid, {"ref": g["ref"], "mail": gemailt})
    return gemailt


class ManuellIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(default="", max_length=200)
    telefon: str = Field(default="", max_length=40)
    betrag: str = Field(min_length=1, max_length=20)
    empfaenger: str = Field(default="", max_length=120)
    widmung: str = Field(default="", max_length=500)
    bezahlt: bool = False
    code: str = Field(default="", max_length=40)
    mail: bool = True
    hinweis: str = Field(default="", max_length=600)


@kunde.post("/gutscheine/manuell")
def k_gutschein_manuell(data: ManuellIn, user: dict = Depends(require_inhaber)):
    """Gutschein, der nicht über die Website kam (Kauf per Mail, Telefon, im Laden). Ist er schon bezahlt, bekommt er sofort einen Code (und geht per Mail raus, wenn gewünscht
    und eine Adresse da ist). Sonst steht er wie eine Anfrage in der Liste und läuft über „Zahlungslink senden“."""
    kid = user["kunden_id"]
    rate_limit("gutmanuell:" + str(kid), 60, 600)
    email = data.email.strip().lower()
    if email and not EMAIL_RE.match(email):
        raise HTTPException(422, "Bitte eine gültige E-Mail-Adresse eintragen oder das Feld leer lassen.")
    v = sd.betrag_lesen(data.betrag)
    if v is None or not 1 <= v <= 10000:
        raise HTTPException(422, "Bitte den Betrag als Zahl eintragen, z. B. 50 oder 49,90.")
    code = data.code.strip()
    if code and not CODE_RE.match(code):
        raise HTTPException(422, "Bitte einen Code mit 3 bis 40 Zeichen eintragen (Buchstaben, Zahlen, Bindestrich) oder das Feld leer lassen.")
    if not data.bezahlt and (code or not email):
        raise HTTPException(422, "Ohne Haken „schon bezahlt“ braucht der Gutschein eine E-Mail-Adresse (für den Zahlungslink), und der Code kommt erst nach der Zahlung.")
    with tx("system") as cur:
        ref = "G" + datetime.now(sd.TZ).strftime("%y%m%d") + "-" + secrets.token_hex(2).upper()
        cur.execute("""INSERT INTO website_gutscheine (kunden_id, ref, name, email, telefon, betrag, empfaenger, widmung, herkunft)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'manuell') RETURNING *""",
                    (kid, ref, data.name.strip(), email or None, data.telefon.strip() or None, f"{v:.2f}", data.empfaenger.strip() or None, data.widmung.strip() or None))
        g = cur.fetchone()
        if data.bezahlt:
            if code:
                cur.execute("SELECT 1 FROM website_gutscheine WHERE kunden_id=%s AND id<>%s AND lower(code)=lower(%s) AND status='gesendet'", (kid, g["id"], code))
                if cur.fetchone():
                    raise HTTPException(409, "Diesen Code haben Sie schon an jemand anderen gesendet. Bitte einen neuen Code wählen.")
            else:
                code = _neuer_code(cur, kid)
        audit(cur, user, "website_gutschein_manuell", kid, {"ref": ref, "betrag": f"{v:.2f}", "bezahlt": data.bezahlt})
    gemailt = False
    if data.bezahlt:
        gemailt = _code_vergeben(kid, user, g, code, data.hinweis, data.mail)
    return {"ok": True, "ref": ref, "code": code if data.bezahlt else "", "mail": gemailt}
