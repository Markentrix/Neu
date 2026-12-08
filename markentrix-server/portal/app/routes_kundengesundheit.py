"""Kunden-Gesundheit: pro aktivem Kunde ein Punktewert aus Ampel, überfälligen Rechnungen, Mail-Verlauf, letzter Anmeldung, Stammdaten und Zugangssicherheit.
Ganz oben steht, wer heute Aufmerksamkeit braucht, mit dem Grund in einem Satz. Nur lesen, es wird nichts verschickt oder geändert."""
from fastapi import APIRouter, Depends

from . import sla, stammdatencheck
from .db import tx
from .routes_kundenampel import SQL as AMPEL_SQL, bewerten
from .security import require_admin

router = APIRouter(prefix="/api/admin")

EXTRA = """
SELECT k.id,
  (SELECT count(*) FROM belege b WHERE b.kunden_id=k.id AND b.art='rechnung' AND b.status IN ('gestellt','versendet') AND b.faellig_am < current_date) AS ueberfaellig,
  (SELECT coalesce(sum(b.brutto_cent),0) FROM belege b WHERE b.kunden_id=k.id AND b.art='rechnung' AND b.status IN ('gestellt','versendet') AND b.faellig_am < current_date) AS ueberfaellig_cent,
  (SELECT max(m.zeit) FROM mail_verlauf m WHERE m.kunden_id=k.id AND m.ok AND NOT m.uebersprungen) AS letzte_mail,
  (SELECT count(*) FROM mail_verlauf m WHERE m.kunden_id=k.id AND m.art IN ('erinnerung','mahnung') AND m.ok AND m.zeit > now() - interval '30 days') AS erinnerungen_30,
  (SELECT count(*) FROM mail_verlauf m WHERE m.kunden_id=k.id AND (NOT m.ok OR m.zurueck) AND NOT m.uebersprungen AND m.zeit > now() - interval '30 days' AND lower(m.an)=lower(coalesce(k.email,''))) AS mail_fehler_30,
  (SELECT max(b.letzter_login) FROM benutzer b WHERE b.kunden_id=k.id) AS letzter_login,
  (SELECT count(*) FROM benutzer b WHERE b.kunden_id=k.id AND b.kunden_rolle='inhaber' AND b.aktiv AND NOT b.totp_aktiv AND NOT EXISTS (SELECT 1 FROM passkeys p WHERE p.benutzer_id=b.id)) AS ohne_zwei_faktor,
  (SELECT count(*) FROM aufgaben a WHERE a.kunden_id=k.id AND a.status='offen' AND a.faellig_am < current_date - 2) AS aufgaben_ueberfaellig,
  (SELECT u.punkte FROM kunden_umfragen u WHERE u.kunden_id=k.id AND u.beantwortet_am IS NOT NULL AND u.punkte IS NOT NULL ORDER BY u.beantwortet_am DESC LIMIT 1) AS umfrage_punkte,
  (SELECT count(*) FROM abnahmen ab WHERE ab.kunden_id=k.id AND ab.status='zur_abnahme' AND ab.zur_abnahme_am < now() - interval '14 days') AS abnahme_wartet,
  (SELECT count(*) FROM login_protokoll l WHERE l.kunden_id=k.id AND NOT l.ok AND l.zeit > now() - interval '7 days') AS login_fehler_7
FROM kunden k WHERE k.id = ANY(%s::uuid[])"""


def bewerten_gesamt(k: dict, a: dict, e: dict) -> dict:
    """Gibt {punkte, stufe, gruende} zurück. Je höher die Punkte, desto dringender; die Gewichte stehen hier an einer Stelle."""
    punkte, gruende = 0, []
    if a["rot"]:
        punkte += 40; gruende.append(a["rot"][0].split(".")[0])
    if a["gelb"]:
        punkte += 10 * min(len(a["gelb"]), 3); gruende.append(a["gelb"][0].rstrip("."))
    if e["ueberfaellig"]:
        punkte += 30; gruende.append(f"{e['ueberfaellig']} Rechnung(en) überfällig")
    if e["aufgaben_ueberfaellig"]:
        punkte += 15; gruende.append(f"{e['aufgaben_ueberfaellig']} Aufgabe(n) seit über 2 Tagen überfällig")
    if e["mail_fehler_30"]:
        punkte += 20; gruende.append("Mails an die hinterlegte Adresse kommen nicht an")
    if e["erinnerungen_30"] >= 3:
        punkte += 10; gruende.append(f"{e['erinnerungen_30']} Erinnerungen/Mahnungen in 30 Tagen")
    if e["letzter_login"] is None and k["status"] == "aktiv":
        punkte += 10; gruende.append("hat sich noch nie angemeldet")
    elif e["tage_seit_login"] is not None and e["tage_seit_login"] > 60:
        punkte += 10; gruende.append(f"seit {e['tage_seit_login']} Tagen nicht angemeldet")
    if e["login_fehler_7"] >= 3:
        punkte += 15; gruende.append(f"{e['login_fehler_7']} fehlgeschlagene Anmeldungen in 7 Tagen")
    if e.get("umfrage_punkte") is not None and e["umfrage_punkte"] <= 6:
        punkte += 20; gruende.append(f"letzte Umfrage nur {e['umfrage_punkte']} von 10")
    if e.get("sla_rot"):
        punkte += 15; gruende.append(f"{e['sla_rot']} Anfrage(n) über der Reaktionsfrist")
    if e.get("abnahme_wartet"):
        punkte += 10; gruende.append("Abnahme wartet seit über 14 Tagen auf den Kunden")
    if e["ohne_zwei_faktor"]:
        punkte += 5; gruende.append("Inhaber ohne Zwei-Faktor-Anmeldung")
    s = e["stamm"]
    if s["ok"] < s["gesamt"]:
        punkte += 5 * min(s["gesamt"] - s["ok"], 3); gruende.append(f"Stammdaten unvollständig ({s['ok']}/{s['gesamt']})")
    return {"punkte": punkte, "stufe": "rot" if punkte >= 40 else ("gelb" if punkte >= 15 else "gruen"), "gruende": gruende}


@router.get("/kunden-gesundheit")
def gesundheit(user: dict = Depends(require_admin)):
    with tx("system") as cur:
        cur.execute(AMPEL_SQL)
        ampel = {str(r["id"]): r for r in cur.fetchall()}
        ids = list(ampel)
        cur.execute("SELECT * FROM kunden WHERE id = ANY(%s::uuid[])", (ids,))
        kunden = {str(r["id"]): r for r in cur.fetchall()}
        cur.execute(EXTRA, (ids,))
        extra = {str(r["id"]): r for r in cur.fetchall()}
        cur.execute("SELECT id, extract(day FROM now() - max_login)::int AS t FROM (SELECT k.id, (SELECT max(b.letzter_login) FROM benutzer b WHERE b.kunden_id=k.id) AS max_login FROM kunden k WHERE k.id = ANY(%s::uuid[])) x", (ids,))
        tage = {str(r["id"]): r["t"] for r in cur.fetchall()}
        sla_rot: dict = {}
        for r in sla.offene(cur):
            if r["ampel"] == "rot":
                sla_rot[str(r["kunden_id"])] = sla_rot.get(str(r["kunden_id"]), 0) + 1
    out = []
    for kid, a in ampel.items():
        k, e = kunden[kid], dict(extra[kid])
        e["tage_seit_login"] = tage.get(kid)
        e["sla_rot"] = sla_rot.get(kid, 0)
        e["stamm"] = stammdatencheck.pruefen(k, e["mail_fehler_30"])
        b = bewerten_gesamt(k, bewerten(a), e)
        out.append({"id": kid, "firma": k["firma"], "kundennummer": k["kundennummer"], "status": k["status"], **b, "stammdaten_ok": e["stamm"]["ok"], "stammdaten_gesamt": e["stamm"]["gesamt"],
                    "ueberfaellig": e["ueberfaellig"], "erinnerungen_30": e["erinnerungen_30"], "letzte_mail": e["letzte_mail"], "letzter_login": e["letzter_login"]})
    out.sort(key=lambda x: (-x["punkte"], x["firma"].lower()))
    return {"kunden": out, "summe": {s: sum(1 for x in out if x["stufe"] == s) for s in ("rot", "gelb", "gruen")}}
