"""Q5: Annahme eines Zusatzangebots eines Bestandskunden (Kundenportal, Angebotslink, Teamerfassung) führt über dieselbe Logik in die Umsetzung.
Aus einem Angebot lassen sich Leistungen nicht verlässlich ableiten (Positionen tragen keinen Produktcode). Deshalb entsteht ein verbindlicher Übernahmeschritt mit Zuständigem, Frist und
überprüfbarem Abschluss: vorhandener oder neuer Auftrag samt zugeordneten Leistungen – oder „keine Umsetzung nötig“ mit Begründung. Es werden keine heutigen Katalogwerte eingesetzt."""
import hashlib
import json
from datetime import date, timedelta

from fastapi import HTTPException

from .security import audit

FRIST_TAGE = 3      # interne Bearbeitungsfrist für die Übernahme (keine Kundenzusage)


def angebot_stand(b: dict) -> str:
    roh = json.dumps([b.get("nummer"), b.get("positionen"), b.get("netto_cent"), b.get("brutto_cent")], sort_keys=True, default=str)
    return hashlib.sha256(roh.encode()).hexdigest()[:32]


def _zustaendig(cur, kid, von: str | None) -> str | None:
    cur.execute("SELECT verantwortlich_name FROM umsetzungsuebergaben WHERE kunden_id=%s AND status<>'abgeschlossen'", (kid,))
    z = [r["verantwortlich_name"] for r in cur.fetchall() if r["verantwortlich_name"]]
    if len(set(z)) == 1:
        return z[0]
    if von and "@" in von:
        return von
    cur.execute("SELECT coalesce(name, email) AS n FROM benutzer WHERE rolle='admin' AND aktiv AND admin_rechte IS NULL ORDER BY erstellt_am LIMIT 1")
    r = cur.fetchone()
    return r["n"] if r else None


def anlegen(cur, beleg_id, kanal: str, von: str | None = None) -> dict | None:
    """Idempotent und parallelsicher (UNIQUE je Angebot): gleicher Schritt für alle Annahmekanäle. Nur für Angebote an bestehende Kunden."""
    cur.execute("SELECT id, nummer, kunden_id, positionen, netto_cent, brutto_cent, lead_id FROM belege WHERE id=%s AND art='angebot'", (beleg_id,))
    b = cur.fetchone()
    if not b or not b["kunden_id"] or b["lead_id"]:
        return None
    cur.execute("""INSERT INTO angebot_uebernahmen (kunden_id, beleg_id, angebot_nummer, angebot_stand, kanal, angenommen_von, zustaendig, frist)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (beleg_id) DO NOTHING RETURNING *""",
                (b["kunden_id"], b["id"], b["nummer"], angebot_stand(b), kanal, von, _zustaendig(cur, b["kunden_id"], von), date.today() + timedelta(days=FRIST_TAGE)))
    r = cur.fetchone()
    if r:
        audit(cur, None, "angebot_uebernahme_angelegt", str(b["kunden_id"]), {"angebot": b["nummer"], "kanal": kanal})
    return r


def abschliessen(cur, user: dict, uid: str, entscheidung: str, auftrag_id: str | None, buchung_ids: list[str], begruendung: str, titel: str | None = None) -> dict:
    from . import umsetzung
    cur.execute("SELECT * FROM angebot_uebernahmen WHERE id=%s FOR UPDATE", (uid,))
    u = cur.fetchone()
    if not u:
        raise HTTPException(404, "Übernahme nicht gefunden.")
    if u["status"] == "abgeschlossen":
        return {"ok": True, "schon_abgeschlossen": True, "entscheidung": u["entscheidung"]}
    begruendung = (begruendung or "").strip()
    if entscheidung == "keine_umsetzung":
        if len(begruendung) < 10:
            raise HTTPException(400, "Bitte begründen, warum keine Umsetzung nötig ist (mindestens 10 Zeichen).")
        auftrag, ids = None, []
    elif entscheidung in ("bestehender_auftrag", "neuer_auftrag"):
        if not buchung_ids:
            raise HTTPException(400, "Bitte mindestens eine Leistung (Buchung) auswählen, die zu diesem Angebot gehört.")
        cur.execute("SELECT id FROM buchungen WHERE kunden_id=%s AND id = ANY(%s::uuid[])", (u["kunden_id"], buchung_ids))
        ids = [str(r["id"]) for r in cur.fetchall()]
        if len(ids) != len(set(buchung_ids)):
            raise HTTPException(400, "Eine Leistung gehört nicht zu diesem Kunden.")
        if entscheidung == "bestehender_auftrag":
            auftrag = umsetzung.aktueller(cur, u["kunden_id"], auftrag_id) if auftrag_id else None
            if not auftrag:
                raise HTTPException(400, "Bitte den Auftrag dieses Kunden auswählen.")
        else:
            auftrag = umsetzung.anlegen(cur, u["kunden_id"], None, (titel or f"Zusatzauftrag {u['angebot_nummer']}")[:200], neu=True)
        cur.execute("UPDATE buchungen SET umsetzung_id=%s WHERE kunden_id=%s AND id = ANY(%s::uuid[])", (auftrag["id"], u["kunden_id"], ids))
        if auftrag["verantwortlich_name"]:
            cur.execute("UPDATE aufgaben SET zustaendig=%s WHERE buchung_id = ANY(%s::uuid[]) AND status='offen' AND quelle='auto'", (auftrag["verantwortlich_name"], ids))
    else:
        raise HTTPException(400, "Entscheidung nicht zulässig.")
    cur.execute("""UPDATE angebot_uebernahmen SET status='abgeschlossen', entscheidung=%s, auftrag_id=%s, buchung_ids=%s::uuid[], begruendung=%s, abgeschlossen_von=%s, abgeschlossen_am=now() WHERE id=%s""",
                (entscheidung, auftrag["id"] if auftrag else None, ids, begruendung or None, user["email"], uid))
    audit(cur, user, "angebot_uebernahme_abgeschlossen", str(u["kunden_id"]), {"angebot": u["angebot_nummer"], "entscheidung": entscheidung, "auftrag": str(auftrag["id"]) if auftrag else None, "buchungen": ids})
    return {"ok": True, "entscheidung": entscheidung, "auftrag_id": str(auftrag["id"]) if auftrag else None, "buchungen": ids}
