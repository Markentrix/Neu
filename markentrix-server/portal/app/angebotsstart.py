"""Start aus einem angenommenen Angebot: legt alles Folgende als Entwurf bzw. inaktiv an, damit nichts ungeprüft rausgeht.
Anzahlungsrechnung = Entwurf, Wartungsplan = inaktiv (erst nach Prüfung einschalten), Kundenzugang und Erinnerung = Aufgaben für den Admin."""
import json

from fastapi import HTTPException

from . import belege, planvertrag, teilrechnung


def monatliche_positionen(angebot) -> list:
    return [p for p in angebot["positionen"] if p.get("monatlich")]


def vorschau(cur, angebot) -> dict:
    mon = monatliche_positionen(angebot)
    u = teilrechnung.uebersicht(cur, angebot) if angebot["status"] == "angenommen" and angebot["kunden_id"] else None
    cur.execute("SELECT count(*) AS n FROM abrechnungsplaene WHERE kunden_id=%s AND aktiv", (angebot["kunden_id"],)) if angebot["kunden_id"] else None
    plaene = cur.fetchone()["n"] if angebot["kunden_id"] else 0
    return {"angenommen": angebot["status"] == "angenommen", "kunde": bool(angebot["kunden_id"]), "uebersicht": u,
            "monatlich": [{"text": p.get("text"), "menge": p.get("menge"), "preis_cent": p.get("preis_cent")} for p in mon], "aktive_plaene": plaene}


def starten(cur, angebot, user_email: str, anzahlung_prozent=None, plan=None, aufgaben=None) -> dict:
    """plan = {titel, intervall_monate, beginn, laufzeit_monate, verlaengerung}; aufgaben = Liste {titel, faellig_am}."""
    if angebot["art"] != "angebot" or angebot["status"] != "angenommen" or not angebot["kunden_id"]:
        raise HTTPException(400, "Der Start geht nur bei einem angenommenen Angebot, das zu einem Kunden gehört.")
    erg = {"anzahlung_id": None, "plan_id": None, "aufgaben": 0}
    if anzahlung_prozent:
        erg["anzahlung_id"] = teilrechnung.entwurf(cur, angebot, "anzahlung", anzahlung_prozent, None, "")
    if plan:
        mon = monatliche_positionen(angebot)
        if not mon:
            raise HTTPException(400, "Das Angebot enthält keine monatlichen Positionen für einen Wartungsplan.")
        if plan["intervall_monate"] not in (1, 3, 6, 12):
            raise HTTPException(400, "Intervall: 1, 3, 6 oder 12 Monate.")
        pos = []
        for p in belege.positionen_pruefen(mon):   # Monatspreis mal Intervall, wie beim Plan aus Buchungen
            q = {**p, "monatlich": False}
            q["preis_cent"] = int(p["preis_cent"]) * plan["intervall_monate"]
            q["einheit"] = f"{plan['intervall_monate']} Monat(e)" if plan["intervall_monate"] > 1 else p.get("einheit") or "Monat"
            pos.append(q)
        cur.execute("""INSERT INTO abrechnungsplaene (kunden_id, titel, intervall_monate, aus_buchungen, positionen, naechste_am, aktiv, auto_senden)
                       VALUES (%s,%s,%s,false,%s::jsonb,%s,false,false) RETURNING id""",
                    (angebot["kunden_id"], plan["titel"].strip()[:200] or "Wartung", plan["intervall_monate"], json.dumps(pos), plan["beginn"]))
        erg["plan_id"] = str(cur.fetchone()["id"])
        if plan.get("laufzeit_monate"):
            planvertrag.vertrag_setzen(cur, erg["plan_id"], plan["beginn"], plan["laufzeit_monate"], bool(plan.get("verlaengerung")))
    for a in aufgaben or []:
        cur.execute("INSERT INTO aufgaben (kunden_id, titel, beschreibung, zustaendig, faellig_am, quelle) VALUES (%s,%s,%s,%s,%s,'manuell')",
                    (angebot["kunden_id"], a["titel"].strip()[:200], f"Aus dem Start von Angebot {angebot['nummer']}.", user_email, a.get("faellig_am")))
        erg["aufgaben"] += 1
    return erg
