"""Verpflichtung auf Vertraulichkeit und Datenschutz für alle Vertriebler (auch Praktikanten und Testvertriebler).
Der Text ist ein Entwurf und muss vom Anwalt geprüft werden. Wer ihn ändert, erhöht die Version; dann müssen alle neu bestätigen.
Ohne Bestätigung gibt es keinen Übungsmodus und keine Abnahme des Probeanrufs. Für echte Leads wirkt sie als Startschritt (Startsperre unter Einstellungen → Spielregeln)."""
import hashlib

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from . import einstellungen
from .db import tx
from .security import audit, client_ip, rate_limit, require_admin, require_vertrieb

vertrieb = APIRouter(prefix="/api/vertrieb")
admin = APIRouter(prefix="/api/admin/pruefung")

TEXT = """Verpflichtung auf Vertraulichkeit und Datenschutz

1. Was geschützt ist: Alle Informationen, die du über das Markentrix-Portal oder von Markentrix erhältst, sind vertraulich. Dazu gehören Daten von Kunden und Leads (Namen, Telefonnummern, E-Mail-Adressen, Gesprächsnotizen), Preise, Provisionen, Angebote, Zugangsdaten, Abläufe und interne Unterlagen.

2. Nur für Markentrix: Du nutzt diese Informationen nur, um für Markentrix zu arbeiten, und nur so weit, wie es dafür nötig ist. Du gibst sie nicht an Dritte weiter, auch nicht an Familie, Freunde oder andere Auftraggeber.

3. Keine Kopien außerhalb des Portals: Du fertigst keine Listen, Screenshots, Fotos, Exporte oder Abschriften von Kunden- und Leaddaten an und speicherst sie nicht privat (kein Zettel, keine Chat-Gruppe, keine private Cloud).

4. Zugang schützen: Deine Zugangsdaten sind persönlich. Du gibst sie nicht weiter und meldest dich ab, wenn andere dein Gerät nutzen könnten.

5. Vorfälle melden: Verlust, Diebstahl, falsche Weitergabe oder der Verdacht auf einen Datenschutzvorfall melden dir sofort, spätestens innerhalb von 24 Stunden, an Markentrix.

6. Weisungen: Du verarbeitest personenbezogene Daten aus dem Portal nur auf Anweisung von Markentrix und im Rahmen der Spielregeln.

7. Ende der Zusammenarbeit: Du löschst oder gibst alle Daten und Unterlagen zurück. Die Pflicht zur Verschwiegenheit gilt auch nach dem Ende der Zusammenarbeit.

8. Folgen: Verstöße können zum sofortigen Ende der Zusammenarbeit und zu Schadensersatz führen und können auch gesetzlich geahndet werden.

Mit deiner Bestätigung erklärst du, dass du diese Verpflichtung gelesen und verstanden hast und einhältst."""


def lesen(cur) -> dict:
    e = einstellungen.lesen(cur, "verpflichtung") or {}
    return {"text": e.get("text") or TEXT, "version": int(e.get("version") or 1), "angepasst": bool(e.get("text"))}


def pruefsumme(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def bestaetigung(cur, pid, version: int | None = None):
    """Die Bestätigung der aktuellen Textfassung (oder None)."""
    v = version if version is not None else lesen(cur)["version"]
    cur.execute("SELECT name, bestaetigt_am, version FROM vertrieb_verpflichtungen WHERE partner_id=%s AND version=%s", (pid, v))
    return cur.fetchone()


def ok(cur, pid) -> bool:
    return bestaetigung(cur, pid) is not None


def pflicht(cur, pid):
    if not ok(cur, pid):
        raise HTTPException(403, "Bitte zuerst die Verpflichtung auf Vertraulichkeit und Datenschutz bestätigen (Menü „Verschwiegenheit“).")


class BestaetigenIn(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    akzeptiert: bool


@vertrieb.get("/verpflichtung")
def meine(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        v = lesen(cur)
        b = bestaetigung(cur, user["vertriebspartner_id"], v["version"])
    return {"text": v["text"], "version": v["version"], "bestaetigt": bool(b), "bestaetigt_am": b["bestaetigt_am"] if b else None, "name": b["name"] if b else None}


@vertrieb.post("/verpflichtung")
def bestaetigen(d: BestaetigenIn, request: Request, user: dict = Depends(require_vertrieb)):
    rate_limit("verpflichtung:" + str(user["vertriebspartner_id"]), 10, 3600)
    if not d.akzeptiert:
        raise HTTPException(400, "Bitte setze das Häkchen, um zu bestätigen.")
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        v = lesen(cur)
        cur.execute("SELECT name FROM vertriebspartner WHERE id=%s", (pid,))
        p = cur.fetchone()
        cur.execute("""INSERT INTO vertrieb_verpflichtungen (partner_id, partner_name, version, text_sha256, name, ip) VALUES (%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (partner_id, version) DO NOTHING""", (pid, p["name"] if p else "", v["version"], pruefsumme(v["text"]), d.name.strip(), client_ip(request)))
        audit(cur, user, "verpflichtung_bestaetigt", None, {"partner": str(pid), "version": v["version"]})
    return {"ok": True}


class TextIn(BaseModel):
    text: str = Field(min_length=100, max_length=8000)


@admin.get("/verpflichtung")
def admin_lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        v = lesen(cur)
        cur.execute("""SELECT p.id, p.name, p.status, b.bestaetigt_am, b.name AS bestaetigt_von FROM vertriebspartner p
                       LEFT JOIN vertrieb_verpflichtungen b ON b.partner_id = p.id AND b.version = %s
                       WHERE p.status IN ('aktiv','anfrage','pausiert') ORDER BY p.name""", (v["version"],))
        return {**v, "standard": TEXT, "partner": cur.fetchall()}


@admin.put("/verpflichtung")
def admin_speichern(d: TextIn, user: dict = Depends(require_admin)):
    """Ändert den Text und erhöht die Version, sobald er sich unterscheidet. Alle müssen dann neu bestätigen."""
    text = d.text.strip()
    with tx("admin") as cur:
        v = lesen(cur)
        if text == v["text"].strip():
            return {"ok": True, "version": v["version"], "geaendert": False}
        neu = v["version"] + 1
        einstellungen.schreiben(cur, "verpflichtung", {"text": text, "version": neu})
        audit(cur, user, "verpflichtung_text_geaendert", None, {"version": neu})
    return {"ok": True, "version": neu, "geaendert": True}
