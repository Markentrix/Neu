"""Bankverbindung für die Provision: Der Vertriebler trägt Kontoinhaber und IBAN selbst im Portal ein. Die IBAN liegt verschlüsselt in der Datenbank
(Schlüssel aus PORTAL_SECRET), der Vertriebler sieht sie nur gekürzt. Der Admin kann sie für die Auszahlung einsehen (jeder Abruf steht im Protokoll).
Handelsvertretervertrag anfordern: Ist noch kein Vertrag bereitgestellt, kann der Vertriebler ihn mit einem Klick anfordern; das Team bekommt Mail und Aufgabe.
Das Portal zahlt nichts aus."""
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import einstellungen, mailer
from .db import tx
from .routes_zusammenarbeit import admin_empfaenger
from .security import audit, rate_limit, require_admin, require_vertrieb, require_voll

vertrieb = APIRouter(prefix="/api/vertrieb")
admin = APIRouter(prefix="/api/admin/vertrieb/partner")

# Länge je Land (nur SEPA-Länder, in denen unsere Vertriebler realistisch Konten haben); unbekannte Länder werden abgelehnt
LAENGE = {"DE": 22, "AT": 20, "CH": 21, "LI": 21, "LU": 20, "NL": 18, "BE": 16, "FR": 27, "IT": 27, "ES": 24, "PL": 28, "DK": 18, "CZ": 24}


def iban_pruefen(roh: str) -> str:
    """Gibt die IBAN ohne Leerzeichen in Großbuchstaben zurück oder wirft 422. Prüft Länge und Prüfziffer (Modulo 97)."""
    i = "".join((roh or "").split()).upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{10,30}", i):
        raise HTTPException(422, "Das sieht nicht wie eine IBAN aus. Beispiel: DE89 3704 0044 0532 0130 00")
    if LAENGE.get(i[:2]) != len(i):
        raise HTTPException(422, "Die IBAN hat nicht die richtige Länge für dieses Land.")
    umgestellt = i[4:] + i[:4]
    zahl = "".join(str(int(c, 36)) for c in umgestellt)
    if int(zahl) % 97 != 1:
        raise HTTPException(422, "Die Prüfziffer der IBAN stimmt nicht. Bitte Tippfehler prüfen.")
    return i


def gekuerzt(i: str) -> str:
    """DE89 •••• •••• •••• ••30 00 → nur Land, Prüfziffer und die letzten vier Stellen."""
    return f"{i[:4]} •••• •••• {i[-4:]}"


class BankIn(BaseModel):
    kontoinhaber: str = Field(min_length=2, max_length=100)
    iban: str = Field(min_length=15, max_length=42)


@vertrieb.get("/bankverbindung")
def lesen(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        cur.execute("SELECT iban_enc IS NOT NULL AS da, iban_ende, kontoinhaber, iban_am, vertrag_erforderlich FROM vertriebspartner WHERE id=%s", (user["vertriebspartner_id"],))
        p = cur.fetchone()
    return {"hinterlegt": bool(p["da"]), "iban_ende": p["iban_ende"], "kontoinhaber": p["kontoinhaber"], "am": p["iban_am"], "provision": bool(p["vertrag_erforderlich"])}


@vertrieb.put("/bankverbindung")
def speichern(data: BankIn, user: dict = Depends(require_vertrieb)):
    rate_limit("iban:" + str(user["vertriebspartner_id"]), 10, 600)
    i = iban_pruefen(data.iban)
    with tx("system") as cur:
        cur.execute("""UPDATE vertriebspartner SET iban_enc=%s, iban_ende=%s, kontoinhaber=%s, iban_am=now(), iban_hinterlegt=true WHERE id=%s""",
                    (einstellungen.verschluesseln(i), i[-4:], " ".join(data.kontoinhaber.split()), user["vertriebspartner_id"]))
        audit(cur, user, "bankverbindung_gespeichert", None, {"land": i[:2], "ende": i[-4:]})
    return {"ok": True, "gekuerzt": gekuerzt(i)}


@vertrieb.delete("/bankverbindung")
def loeschen(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        cur.execute("UPDATE vertriebspartner SET iban_enc=NULL, iban_ende=NULL, kontoinhaber=NULL, iban_am=NULL, iban_hinterlegt=false WHERE id=%s", (user["vertriebspartner_id"],))
        audit(cur, user, "bankverbindung_geloescht", None, {})
    return {"ok": True}


@admin.get("/{pid}/bankverbindung")
def admin_lesen(pid: str, user: dict = Depends(require_admin)):
    """Nur gekürzt: ob eine IBAN da ist, wann und für wen."""
    with tx("admin") as cur:
        cur.execute("SELECT iban_enc IS NOT NULL AS da, iban_ende, kontoinhaber, iban_am FROM vertriebspartner WHERE id::text=%s", (pid,))
        p = cur.fetchone()
    if not p:
        raise HTTPException(404, "Nicht gefunden.")
    return {"hinterlegt": bool(p["da"]), "iban_ende": p["iban_ende"], "kontoinhaber": p["kontoinhaber"], "am": p["iban_am"]}


@admin.post("/{pid}/bankverbindung/anzeigen")
def admin_anzeigen(pid: str, user: dict = Depends(require_voll)):
    """Volle IBAN für die Auszahlung. Jeder Abruf wird protokolliert."""
    with tx("admin") as cur:
        cur.execute("SELECT iban_enc, kontoinhaber, name FROM vertriebspartner WHERE id::text=%s", (pid,))
        p = cur.fetchone()
        if not p or not p["iban_enc"]:
            raise HTTPException(404, "Keine IBAN hinterlegt.")
        i = einstellungen.entschluesseln(p["iban_enc"])
        if not i:
            raise HTTPException(500, "Die IBAN lässt sich nicht entschlüsseln (PORTAL_SECRET geändert?).")
        audit(cur, user, "bankverbindung_eingesehen", None, {"partner": pid})
    return {"iban": " ".join(i[k:k + 4] for k in range(0, len(i), 4)), "kontoinhaber": p["kontoinhaber"] or p["name"]}


# ---------------------------------------------------------------- Vertrag anfordern
@vertrieb.post("/vertrag/anfordern")
def vertrag_anfordern(user: dict = Depends(require_vertrieb)):
    """Der Vertriebler bittet um den Handelsvertretervertrag. Nur wenn keiner bereitliegt und er noch nichts bestätigt hat."""
    rate_limit("vertrag:" + str(user["vertriebspartner_id"]), 3, 3600)
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        cur.execute("SELECT name, email, vereinbarung_am, vertrag_erforderlich, vertrag_angefordert_am FROM vertriebspartner WHERE id=%s", (pid,))
        p = cur.fetchone()
        cur.execute("SELECT 1 FROM vertragsdokumente WHERE partner_id=%s AND art='handelsvertreter' AND (gesendet_am IS NOT NULL OR datei IS NOT NULL) LIMIT 1", (pid,))
        liegt = cur.fetchone()
        if p["vereinbarung_am"] or liegt or not p["vertrag_erforderlich"]:
            raise HTTPException(409, "Für dich ist kein weiterer Vertrag nötig oder er liegt schon bereit.")
        if p["vertrag_angefordert_am"]:
            return {"ok": True, "schon": True}
        cur.execute("UPDATE vertriebspartner SET vertrag_angefordert_am=now() WHERE id=%s", (pid,))
        cur.execute("INSERT INTO aufgaben (titel, beschreibung, quelle, auto_schluessel) VALUES (%s,%s,'auto',%s) ON CONFLICT (auto_schluessel) DO NOTHING",
                    (f"Handelsvertretervertrag für {p['name']} bereitstellen", f"{p['name']} ({p['email']}) hat den Vertrag im Portal angefordert. Admin → Vertrieb → {p['name']} → Handelsvertretervertrag senden.", f"vertrag-angefordert-{pid}"))
        an = admin_empfaenger(cur)
        audit(cur, user, "vertrag_angefordert", None, {})
    if an:
        mailer.senden(an, f"Vertrag angefordert: {p['name']}", f"{p['name']} ({p['email']}) hat den Handelsvertretervertrag im Portal angefordert.\n\nBitte im Admin unter Vertrieb beim Partner den Vertrag senden. Danach erscheint er beim Vertriebler unter „Mein Vertrag“.\n\nMarkentrix-Portal")
    return {"ok": True}
