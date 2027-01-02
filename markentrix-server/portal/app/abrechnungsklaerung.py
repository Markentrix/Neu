"""Q3/Q4: Abrechnungsfälle mit verbindlicher Klärung.
 - nachberechnung: Der Leistungszeitraum liegt schon in der Vergangenheit. Ein historischer Vertragsstand (Preise, Rabatte, Staffeln je Periode) ist nicht gespeichert;
   deshalb wird nie automatisch nachberechnet, sondern nach Entscheidung eines Verantwortlichen (nachberechnen oder bewusst überspringen, jeweils mit Begründung).
 - planende: Eine Leistung endet, der Plan hat feste Positionen. Ab Wirksamkeit wird dieser Plan nicht mehr automatisch abgerechnet, bis die Änderung geklärt ist
   (angepasst / beendet / bewusst unverändert). Andere Pläne laufen weiter. Das Abhaken einer allgemeinen Aufgabe gibt den Plan nicht frei."""
import hashlib
import json
from datetime import date

from fastapi import HTTPException


def plan_stand(plan: dict) -> str:
    """Fingerabdruck dessen, was eine Planänderung ausmacht (Positionen, Enddatum, aktiv, Intervall)."""
    roh = json.dumps([plan.get("positionen"), str(plan.get("enddatum")), bool(plan.get("aktiv")), plan.get("intervall_monate")], sort_keys=True, default=str)
    return hashlib.sha256(roh.encode()).hexdigest()[:32]


def planende_anlegen(cur, b: dict, plan: dict, ende: date, zustaendig: str | None) -> bool:
    cur.execute("""INSERT INTO abrechnung_klaerungen (kunden_id, plan_id, art, buchung_id, wirksam_ab, grund, zustaendig, frist, plan_stand)
                   VALUES (%s,%s,'planende',%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id""",
                (b["kunden_id"], plan["id"], b["id"], ende,
                 f"Leistung „{b['produkt_name']}“ endet am {ende:%d.%m.%Y}; der Plan „{plan['titel']}“ hat feste Positionen und wird nicht automatisch angepasst.",
                 zustaendig, ende, plan_stand(plan)))
    return cur.fetchone() is not None


def sperre_planende(cur, plan_id, periode_ende: date) -> str | None:
    """Offene Klärung, die die Abrechnung dieses Zeitraums verhindert (Zeitraum reicht über das Leistungsende hinaus)."""
    cur.execute("SELECT grund FROM abrechnung_klaerungen WHERE plan_id=%s AND art='planende' AND status='offen' AND wirksam_ab < %s ORDER BY wirksam_ab LIMIT 1", (plan_id, periode_ende))
    r = cur.fetchone()
    return r["grund"] if r else None


def nachberechnung_stand(cur, plan: dict, start: date, zustaendig: str | None = None) -> dict:
    """Legt die Klärung für einen bereits vergangenen Zeitraum an (einmalig) und liefert ihren Stand."""
    cur.execute("""INSERT INTO abrechnung_klaerungen (kunden_id, plan_id, art, periode_start, grund, zustaendig, frist)
                   VALUES (%s,%s,'nachberechnung',%s,%s,%s,NULL) ON CONFLICT DO NOTHING""",
                (plan["kunden_id"], plan["id"], start,
                 f"Der Zeitraum ab {start:%d.%m.%Y} liegt in der Vergangenheit. Der damalige Vertragsstand (Leistungen, Preise, Rabatte, Staffeln) ist nicht gespeichert; eine Nachberechnung braucht eine Prüfung.",
                 zustaendig))
    cur.execute("SELECT * FROM abrechnung_klaerungen WHERE plan_id=%s AND art='nachberechnung' AND periode_start=%s", (plan["id"], start))
    return cur.fetchone()


def entscheiden(cur, user: dict, kid: str, entscheidung: str, begruendung: str) -> dict:
    """Entscheidung zu einer offenen Klärung. Rückgabe: Ergebnis inkl. ggf. erzeugter Rechnung. Aufrufer hält die Transaktion."""
    from . import abo
    begruendung = (begruendung or "").strip()
    if len(begruendung) < 10:
        raise HTTPException(400, "Bitte eine nachvollziehbare Begründung (mindestens 10 Zeichen) angeben.")
    cur.execute("SELECT * FROM abrechnung_klaerungen WHERE id=%s FOR UPDATE", (kid,))
    k = cur.fetchone()
    if not k:
        raise HTTPException(404, "Klärung nicht gefunden.")
    if k["status"] == "geklaert":
        return {"ok": True, "schon_geklaert": True, "entscheidung": k["entscheidung"]}
    erlaubt = {"nachberechnung": ("nachberechnet", "uebersprungen"), "planende": ("angepasst", "beendet", "unveraendert")}[k["art"]]
    if entscheidung not in erlaubt:
        raise HTTPException(400, "Entscheidung nicht zulässig. Möglich: " + ", ".join(erlaubt) + ".")
    cur.execute("SELECT * FROM abrechnungsplaene WHERE id=%s FOR UPDATE", (k["plan_id"],))
    plan = cur.fetchone()
    if not plan:
        raise HTTPException(404, "Plan nicht gefunden.")
    if k["art"] == "planende":
        if entscheidung == "angepasst" and plan_stand(plan) == k["plan_stand"]:
            raise HTTPException(409, "Der Plan wurde seit der Meldung nicht verändert. Bitte zuerst Positionen anpassen oder „unverändert“ mit Begründung wählen.")
        if entscheidung == "beendet" and plan["aktiv"] and not (plan["enddatum"] and plan["enddatum"] <= k["wirksam_ab"]):
            raise HTTPException(409, "Der Plan läuft noch ohne Enddatum bis zum Leistungsende. Bitte Plan beenden oder ein Enddatum setzen.")
    cur.execute("UPDATE abrechnung_klaerungen SET status='geklaert', entscheidung=%s, begruendung=%s, geklaert_von=%s, geklaert_am=now() WHERE id=%s",
                (entscheidung, begruendung[:1000], user["email"], kid))
    from .security import audit
    audit(cur, user, "abrechnung_klaerung", str(k["kunden_id"]), {"klaerung": str(kid), "art": k["art"], "entscheidung": entscheidung, "plan": str(k["plan_id"])})
    rechnung = None
    if k["art"] == "nachberechnung" and entscheidung == "nachberechnet" and plan["naechste_am"] == k["periode_start"]:
        rechnung = abo.erzeugen(cur, plan)
    elif k["art"] == "nachberechnung" and entscheidung == "uebersprungen" and plan["naechste_am"] == k["periode_start"]:
        cur.execute("UPDATE abrechnungsplaene SET naechste_am=%s WHERE id=%s", (abo.monate_addieren(k["periode_start"], plan["intervall_monate"]), plan["id"]))
    return {"ok": True, "entscheidung": entscheidung, "rechnung": rechnung}
