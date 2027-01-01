"""B07: Voraussetzungen von Leistungsaufgaben sind prüfbar. Vorgänger-Aufgabe (je Buchung) und, wo die Vorlage es verlangt, ein Beleg (gültige Kundenfreigabe, Qualitätsprüfung).
Kein eigenes Statusmodell: „blockiert/bereit/erledigt“ wird aus den vorhandenen Daten berechnet. Eine Ausnahme braucht Begründung und wird protokolliert.
Wird eine Voraussetzung nachträglich wieder ungültig, bleibt die erledigte Aufgabe erledigt, erscheint aber als „Voraussetzung entfallen“ (Blockaden, Lage)."""
from fastapi import APIRouter, Depends, HTTPException

from . import freigabestand
from .db import tx
from .qualitaet import pruefstatus
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin")
ART_QUALITAET = {"website": "website"}     # Kategorie -> Art der Qualitätsprüfung, die für „pruefung“ gilt


def _vorlage(cur, a: dict) -> dict | None:
    if not a.get("buchung_id") or not a.get("vorlage_schluessel"):
        return None
    cur.execute("SELECT v.vorgaenger, v.braucht, p.kategorie FROM buchungen b JOIN produkte p ON p.code=b.produkt_code JOIN leistung_vorlagen v ON v.kategorie=p.kategorie AND v.schluessel=%s WHERE b.id=%s",
                (a["vorlage_schluessel"], a["buchung_id"]))
    return cur.fetchone()


def offene_voraussetzungen(cur, a: dict) -> list[dict]:
    """Was vor dem Abschluss dieser Aufgabe noch fehlt (leer = bereit). Jeder Eintrag: {art, text}."""
    v = _vorlage(cur, a)
    if not v:
        return []
    fehlt = []
    if v["vorgaenger"]:
        cur.execute("SELECT titel, status FROM aufgaben WHERE buchung_id=%s AND vorlage_schluessel=%s AND status<>'abgebrochen' ORDER BY erstellt_am LIMIT 1", (a["buchung_id"], v["vorgaenger"]))
        r = cur.fetchone()
        if not r:      # E04: ein verlangter, aber nicht vorhandener (oder abgebrochener) Vorgänger gilt nie als erfüllt
            fehlt.append({"art": "vorgaenger", "text": "Die verlangte Vorgängeraufgabe fehlt oder wurde abgebrochen. Erst klären oder mit Begründung eine Ausnahme festhalten."})
        elif r["status"] != "erledigt":
            fehlt.append({"art": "vorgaenger", "text": f"Vorgängeraufgabe „{r['titel']}“ ist noch nicht erledigt."})
    if v["braucht"] == "freigabe":
        if not any(freigabestand.gueltig(cur, fid)[0] for fid in freigabestand.fuer_leistung(cur, a["kunden_id"], a["buchung_id"])):
            fehlt.append({"art": "freigabe", "text": "Für diese Leistung liegt keine gültige (nicht überholte) Kundenfreigabe vor."})
    elif v["braucht"] == "pruefung":
        art = ART_QUALITAET.get(v["kategorie"], "website")
        if pruefstatus(cur, a["kunden_id"], art, a["buchung_id"]) not in ("bestanden", "ausnahme"):
            fehlt.append({"art": "pruefung", "text": "Die Qualitätsprüfung ist nicht bestanden."})
    return fehlt


def vor_abschluss(cur, a: dict, ausnahme_grund: str | None, user: dict) -> None:
    """Wirft 409, wenn Voraussetzungen fehlen und keine begründete Ausnahme vorliegt. Eine Ausnahme wird an der Aufgabe festgehalten und protokolliert."""
    fehlt = offene_voraussetzungen(cur, a)
    if not fehlt:
        return
    g = (ausnahme_grund or "").strip()
    if len(g) < 10:
        raise HTTPException(409, "Noch nicht abschließbar: " + " ".join(f["text"] for f in fehlt) + " Nur mit ausdrücklicher Begründung (Ausnahme, mind. 10 Zeichen) möglich.")
    cur.execute("UPDATE aufgaben SET ausnahme_grund=%s, ausnahme_von=%s, ausnahme_am=now() WHERE id=%s", (g, user["email"], a["id"]))
    audit(cur, user, "aufgabe_ausnahme", a["kunden_id"], {"aufgabe": str(a["id"]), "fehlt": [f["art"] for f in fehlt], "grund": g[:300]})


def zustand(cur, a: dict) -> dict:
    fehlt = offene_voraussetzungen(cur, a)
    if a["status"] == "erledigt":
        z = "erledigt" if not fehlt or a.get("ausnahme_grund") else "voraussetzung_entfallen"
    else:
        z = "blockiert" if fehlt else "bereit"
    return {"id": a["id"], "titel": a["titel"], "zustand": z, "offene_voraussetzungen": fehlt, "ausnahme": a.get("ausnahme_grund")}


def entfallen(cur) -> list[dict]:
    """Erledigte Leistungsaufgaben, deren Voraussetzung seitdem ungültig wurde (ohne begründete Ausnahme)."""
    cur.execute("""SELECT a.*, k.firma FROM aufgaben a JOIN kunden k ON k.id=a.kunden_id WHERE a.status='erledigt' AND a.vorlage_schluessel IS NOT NULL AND a.ausnahme_grund IS NULL
                   AND a.erledigt_am > now() - interval '180 days' AND k.status IN ('onboarding','aktiv','pausiert') LIMIT 500""")
    out = []
    for a in cur.fetchall():
        f = offene_voraussetzungen(cur, a)
        if f:
            out.append({"kunden_id": a["kunden_id"], "firma": a["firma"], "aufgabe": a["id"], "titel": a["titel"], "fehlt": f})
    return out


@router.get("/kunden/{kid}/aufgaben-lage")
def aufgaben_lage(kid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("SELECT * FROM aufgaben WHERE kunden_id=%s AND vorlage_schluessel IS NOT NULL AND status<>'abgebrochen' ORDER BY faellig_am NULLS LAST, erstellt_am", (kid,))
        return [zustand(cur, a) for a in cur.fetchall()]
