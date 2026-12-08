"""Vertragslaufzeit und Preisänderung am Wartungsplan (abrechnungsplaene).
Laufzeit: Beginn + Monate. Ohne Verlängerung endet der Plan am letzten Tag der Laufzeit, mit Verlängerung beginnt automatisch die nächste Laufzeit
(außer der Kunde hat gekündigt). 60 Tage vor Ende gibt es eine Meldung. Preisänderung: nur nach Freigabe, gilt für Rechnungen, deren Zeitraum am oder nach dem Stichtag beginnt."""
import json
from datetime import date, timedelta
from decimal import Decimal

from fastapi import HTTPException

from . import push
from .belege import runden
from .db import tx

VORLAUF_TAGE = 60


def ende(plan) -> date | None:
    """Erster Tag nach der Laufzeit (None ohne Laufzeit)."""
    if plan.get("vertrag_beginn") and plan.get("laufzeit_monate"):
        from .abo import monate_addieren      # abo importiert dieses Modul
        return monate_addieren(plan["vertrag_beginn"], int(plan["laufzeit_monate"]))
    return None


def vertrag_setzen(cur, pid, beginn: date | None, laufzeit: int | None, verlaengerung: bool):
    """Setzt oder entfernt die Laufzeit. Ohne Verlängerung wird das Enddatum des Plans auf den letzten Laufzeittag gesetzt."""
    if laufzeit is None:
        cur.execute("UPDATE abrechnungsplaene SET vertrag_beginn=NULL, laufzeit_monate=NULL, verlaengerung=false, ende_erinnert_am=NULL WHERE id=%s", (pid,))
        return
    if not beginn or not 1 <= laufzeit <= 60:
        raise HTTPException(400, "Bitte Beginn und Laufzeit (1 bis 60 Monate) angeben.")
    plan = {"vertrag_beginn": beginn, "laufzeit_monate": laufzeit}
    letzter = ende(plan) - timedelta(days=1)
    cur.execute("""UPDATE abrechnungsplaene SET vertrag_beginn=%s, laufzeit_monate=%s, verlaengerung=%s, ende_erinnert_am=NULL,
                   enddatum = CASE WHEN %s THEN NULL ELSE %s END WHERE id=%s""", (beginn, laufzeit, verlaengerung, verlaengerung, letzter, pid))


def _gekuendigt(cur, kid) -> bool:
    cur.execute("SELECT 1 FROM kuendigungswuensche WHERE kunden_id=%s AND status IN ('offen','bearbeitet') AND vollzogen_am IS NULL", (kid,))
    return bool(cur.fetchone())


def taeglich(cur) -> list:
    """Verlängert Pläne mit abgelaufener Laufzeit und sammelt Meldungen für das Team (nahes Vertragsende). Gibt [(firma, titel, ende, text)] zurück."""
    heute = date.today()
    cur.execute("""SELECT p.*, k.firma FROM abrechnungsplaene p JOIN kunden k ON k.id = p.kunden_id
                   WHERE p.aktiv AND p.vertrag_beginn IS NOT NULL AND p.laufzeit_monate IS NOT NULL""")
    meldungen = []
    for p in cur.fetchall():
        e = ende(p)
        if p["verlaengerung"] and e <= heute and not _gekuendigt(cur, p["kunden_id"]):
            while e <= heute:
                p["vertrag_beginn"] = e
                e = ende(p)
            cur.execute("UPDATE abrechnungsplaene SET vertrag_beginn=%s, ende_erinnert_am=NULL WHERE id=%s", (p["vertrag_beginn"], p["id"]))
            cur.execute("INSERT INTO audit_log (kunden_id, aktion, details) VALUES (%s,'wartungsvertrag_verlaengert',%s::jsonb)", (p["kunden_id"], json.dumps({"plan": str(p["id"]), "neues_ende": str(e)})))
            meldungen.append((p["firma"], p["titel"], e, "wurde automatisch um eine Laufzeit verlängert, neues Ende"))
        elif (e - heute).days <= VORLAUF_TAGE and p["ende_erinnert_am"] != e and e > heute:
            cur.execute("UPDATE abrechnungsplaene SET ende_erinnert_am=%s WHERE id=%s", (e, p["id"]))
            meldungen.append((p["firma"], p["titel"], e, "verlängert sich automatisch, Ende der Laufzeit" if p["verlaengerung"] else "läuft aus, Ende der Laufzeit"))
    return meldungen


def lauf():
    """Täglich (aus abo.lauf): Laufzeiten prüfen und das Team benachrichtigen."""
    with tx("system") as cur:
        meldungen = taeglich(cur)
        admins = push.admins(cur) if meldungen else []
    for firma, titel, e, text in meldungen:
        push.senden(admins, "Wartungsvertrag", f"{firma}: „{titel}“ {text} {e:%d.%m.%Y}.", "/admin#kunden")


# ---------------------------------------------------------------- Preisänderung
def preis_vormerken(cur, pid, ab: date, prozent):
    if ab <= date.today():
        raise HTTPException(400, "Der Stichtag muss in der Zukunft liegen.")
    if prozent is None or Decimal(str(prozent)) == 0 or not -50 <= Decimal(str(prozent)) <= 50:
        raise HTTPException(400, "Die Änderung muss zwischen -50 % und +50 % liegen und darf nicht 0 sein.")
    cur.execute("UPDATE abrechnungsplaene SET preis_ab=%s, preis_prozent=%s, preis_freigegeben_am=NULL, preis_freigegeben_von=NULL WHERE id=%s", (ab, prozent, pid))


def preis_freigeben(cur, pid, wer: str):
    cur.execute("SELECT preis_ab, preis_prozent FROM abrechnungsplaene WHERE id=%s FOR UPDATE", (pid,))
    p = cur.fetchone()
    if not p or not p["preis_ab"]:
        raise HTTPException(400, "Es ist keine Preisänderung vorgemerkt.")
    if p["preis_ab"] <= date.today():
        raise HTTPException(400, "Der Stichtag liegt nicht mehr in der Zukunft. Bitte die Änderung neu vormerken.")
    cur.execute("UPDATE abrechnungsplaene SET preis_freigegeben_am=now(), preis_freigegeben_von=%s WHERE id=%s", (wer, pid))


def preis_entfernen(cur, pid):
    cur.execute("UPDATE abrechnungsplaene SET preis_ab=NULL, preis_prozent=NULL, preis_freigegeben_am=NULL, preis_freigegeben_von=NULL WHERE id=%s", (pid,))


def preis_anwenden(plan, pos: list) -> list:
    """Rechnet die Positionen um, wenn eine freigegebene Preisänderung für den Zeitraum gilt (sonst unverändert)."""
    if not (plan.get("preis_freigegeben_am") and plan.get("preis_ab") and plan.get("preis_prozent")) or plan["naechste_am"] < plan["preis_ab"]:
        return pos
    faktor = 1 + Decimal(str(plan["preis_prozent"])) / 100
    return [{**x, "preis_cent": runden(Decimal(x["preis_cent"]) * faktor)} for x in pos]
