"""Erinnerungs-Automatik für Vertriebler im Start (Standard aus, Einstellungen → Erinnerungen an Vertriebler).
Wer die Startschritte nicht abgeschlossen hat und eine Weile nichts im Portal tut, bekommt freundliche Erinnerungen in Stufen (Glocke und Push, optional Mail).
Reagiert er, beginnt die Zählung von vorn. Reagiert er nach der letzten Stufe immer noch nicht, wird der Admin informiert. Pro Person höchstens eine Meldung pro Tag."""
import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import einstellungen, mailer, push
from .db import tx
from .anrufzeiten import TZ
from .security import audit, require_admin

admin = APIRouter(prefix="/api/admin/einstellungen")
SPERRE_STUNDEN = 20
STANDARD = {"aktiv": False, "per_mail": False, "eskalation_tage": 7, "stufen": [
    {"tag": 2, "text": "Hallo {vorname}, eine kurze Erinnerung: Dir fehlt noch {offen}. Das dauert nur ein paar Minuten. Alles findest du unter „So geht’s“."},
    {"tag": 5, "text": "Hallo {vorname}, wir möchten sicher sein, dass bei dir alles klappt. Offen ist noch {offen}. Melde dich gern bei uns, wenn etwas unklar ist."}]}


class StufeIn(BaseModel):
    tag: int = Field(ge=1, le=30)
    text: str = Field(min_length=1, max_length=400)


class ErinnerungenIn(BaseModel):
    aktiv: bool = False
    per_mail: bool = False
    eskalation_tage: int = Field(default=7, ge=1, le=60)
    stufen: list[StufeIn] = Field(min_length=1, max_length=4)


def lesen(cur) -> dict:
    d = einstellungen.lesen(cur, "erinnerungen") or {}
    return {**STANDARD, **{k: d[k] for k in STANDARD if k in d}}


def text_fuer(vorlage: str, name: str, offen: list[str]) -> str:
    vorname = (name or "").split(" ")[0] or "du"
    liste = "; ".join(offen[:3]) if offen else "nichts"
    return vorlage.replace("{vorname}", vorname).replace("{offen}", liste)


def lauf(cfg=None, jetzt=None):
    """Werktags zwischen 9 und 12 Uhr. Wirft nie nach außen (der Job-Läufer fängt Fehler)."""
    from .routes_vertragportal import einarbeitung   # verzögert: Routenmodul, hier nur zum Lesen
    jetzt = jetzt or datetime.now(TZ)
    if jetzt.weekday() >= 5 or not 9 <= jetzt.hour < 12:
        return
    with tx("system") as cur:
        c = lesen(cur)
        if not c["aktiv"]:
            return
        cur.execute("""SELECT v.id, v.name, v.email, v.erinnert_stufe,
              (v.erinnert_am IS NOT NULL AND v.erinnert_am > now() - make_interval(hours => %s)) AS frisch,
              extract(epoch FROM now() - greatest(coalesce((SELECT max(b.letzter_login) FROM benutzer b WHERE b.vertriebspartner_id=v.id), v.erstellt_am),
                    coalesce((SELECT max(a.zeit) FROM lead_aktivitaeten a JOIN leads l ON l.id=a.lead_id WHERE l.vertriebspartner_id=v.id), v.erstellt_am), v.erstellt_am)) / 86400 AS leerlauf
            FROM vertriebspartner v WHERE v.status='aktiv'
              AND EXISTS (SELECT 1 FROM benutzer b WHERE b.vertriebspartner_id=v.id AND b.aktiv AND b.passwort_hash IS NOT NULL)""", (SPERRE_STUNDEN,))
        todo = []
        for p in cur.fetchall():
            offen = [x["text"] for x in einarbeitung(cur, p["id"]) if not x["erledigt"]]
            if not offen:
                if p["erinnert_stufe"]:
                    cur.execute("UPDATE vertriebspartner SET erinnert_stufe=0 WHERE id=%s", (p["id"],))
                continue
            stufen = c["stufen"]
            if p["leerlauf"] < stufen[0]["tag"]:
                if p["erinnert_stufe"]:   # er hat reagiert: Zählung von vorn
                    cur.execute("UPDATE vertriebspartner SET erinnert_stufe=0 WHERE id=%s", (p["id"],))
                continue
            if p["frisch"]:
                continue
            n = p["erinnert_stufe"]
            if n < len(stufen) and p["leerlauf"] >= stufen[n]["tag"]:
                todo.append(("stufe", p, offen, n))
            elif n == len(stufen) and p["leerlauf"] >= c["eskalation_tage"]:
                todo.append(("admin", p, offen, n))
        for art, p, offen, n in todo:
            ids = push.partner(cur, p["id"])
            cur.execute("UPDATE vertriebspartner SET erinnert_stufe=%s, erinnert_am=now() WHERE id=%s", (n + 1, p["id"]))   # zuerst markieren: kein Doppelversand
            p["ids"], p["admins"] = ids, push.admins(cur)
    for art, p, offen, n in todo:
        if art == "stufe":
            text = text_fuer(c["stufen"][n]["text"], p["name"], offen)
            push.senden(p["ids"], "Kleine Erinnerung von Markentrix", text, "/vertrieb#willkommen", "erinnerung")
            if c["per_mail"] and p["email"] and mailer.konfiguriert():
                mailer.senden(p["email"], "Kleine Erinnerung von Markentrix", text + "\n\nDein Markentrix-Team\nDieser Text wurde mit KI-Unterstützung vorbereitet.")
        else:
            push.senden(p["admins"], "Vertriebler reagiert nicht", f"{p['name']} hat seit {int(p['leerlauf'])} Tagen nichts im Portal getan. Bitte melde dich persönlich.", "/admin#partner/" + str(p["id"]), "erinnerung_admin")


@admin.get("/erinnerungen")
def lesen_route(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return {**lesen(cur), "standard": STANDARD}


@admin.put("/erinnerungen")
def speichern(data: ErinnerungenIn, user: dict = Depends(require_admin)):
    tage = [s.tag for s in data.stufen]
    if tage != sorted(set(tage)):
        raise HTTPException(400, "Die Stufen müssen aufsteigend nach Tagen geordnet sein, jeder Tag nur einmal.")
    if data.eskalation_tage <= tage[-1]:
        raise HTTPException(400, "Die Meldung an dich muss nach der letzten Stufe kommen.")
    if any(re.search(r"http://", s.text) for s in data.stufen):
        raise HTTPException(400, "Links müssen mit https:// beginnen.")
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "erinnerungen", {"aktiv": data.aktiv, "per_mail": data.per_mail, "eskalation_tage": data.eskalation_tage, "stufen": [s.model_dump() for s in data.stufen]})
        audit(cur, user, "einstellungen_erinnerungen", None, {"aktiv": data.aktiv, "stufen": len(data.stufen)})
    return {"ok": True}
