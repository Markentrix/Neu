"""A07: Qualitätsprüfung vor Veröffentlichung bzw. Auslieferung, angepasst an die gebuchte Leistung. Automatisch prüfbare Punkte (aus vorhandenen Daten) sind getrennt von
menschlicher Kontrolle. Automatische Punkte sind Hinweise und keine rechtliche oder fachliche Zertifizierung; Tracking-, Einwilligungs- und Rechtsgrundlagen werden hier nicht geprüft
oder bestätigt. Eine Ausnahme braucht Begründung und vollen Admin-Zugriff und wird protokolliert."""
import json
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import freigabestand
from .db import tx
from .security import audit, require_admin, require_voll

router = APIRouter(prefix="/api/admin")
HINWEIS = "Automatische Prüfpunkte sind Hinweise aus vorhandenen Daten, keine rechtliche oder fachliche Zertifizierung. Rechtliche Fragen (z. B. Einwilligung, Tracking) prüft der Anwalt."

# (Schlüssel, Text, automatisch, Pflicht)
PUNKTE = {
    "website": [("freigabe", "Kunde hat den geprüften Stand freigegeben", True, True), ("domain", "Domain-Prüfung meldet keinen Fehler", True, False),
                ("mobil", "Mobile Darstellung geprüft", False, True), ("formulare", "Formulare senden und kommen an", False, True), ("links", "Links und Kontaktangaben stimmen", False, True),
                ("umfang", "Vereinbarte Funktionen sind enthalten (Abgleich mit dem bestätigten Umfang)", False, True)],
    "anzeigen": [("freigabe", "Kunde hat Motiv und Text freigegeben", True, True), ("zielseite", "Zielseite erreichbar und passend", False, True), ("motiv", "Motiv und Text geprüft", False, True),
                 ("ziel", "Zielsetzung und Budget mit dem Kunden geklärt", False, True)],
    "druck": [("freigabe", "Kunde hat die finale Version freigegeben", True, True), ("datei", "Finale Datei liegt vor und ist die freigegebene Version", False, True), ("format", "Format und Beschnitt geprüft", False, True)],
    "betreuung": [("einrichtung", "Vereinbarte Einrichtung ist erfolgt", False, True), ("uebergabe", "Übergabe ist nachvollziehbar dokumentiert", False, True)],
    "sonstiges": [("kontrolle", "Ergebnis geprüft", False, True)],
}


def _id(x) -> str:
    try:
        return str(uuid.UUID(str(x)))
    except ValueError:
        raise HTTPException(404, "Nicht gefunden.")


def _auto(cur, p: dict, q: dict, punkt: dict) -> tuple[str, str]:
    """Wertet einen automatischen Punkt aus den vorhandenen Daten aus: (status, Begründung)."""
    if punkt["schluessel"] == "freigabe":
        if not q["freigabe_id"]:
            return "nicht_ok", "Keine Kundenfreigabe verknüpft."
        ok, grund = freigabestand.gueltig(cur, q["freigabe_id"])
        return ("ok", grund) if ok else ("nicht_ok", grund)
    if punkt["schluessel"] == "domain":
        cur.execute("SELECT ok FROM domain_pruefung WHERE kunden_id=%s ORDER BY geprueft_am DESC LIMIT 1", (q["kunden_id"],))
        r = cur.fetchone()
        if not r:
            return "offen", "Noch keine Domain-Prüfung vorhanden."
        return ("ok", "Domain-Prüfung ohne Fehler.") if r["ok"] else ("nicht_ok", "Die Domain-Prüfung meldet Probleme.")
    return "offen", ""


def _frisch(cur, q: dict) -> list[dict]:
    """Automatische Punkte neu auswerten, menschliche Punkte unverändert lassen."""
    aus = []
    for p in q["punkte"]:
        p = dict(p)
        if p.get("art") == "auto":
            st, grund = _auto(cur, p, q, p)
            p["status"], p["notiz"] = st, grund
        aus.append(p)
    return aus


def offene(q: dict) -> list[str]:
    return [p["text"] + (f" ({p['notiz']})" if p.get("notiz") and p.get("art") == "auto" else "") for p in q["punkte"] if p.get("pflicht") and p.get("status") not in ("ok", "entfaellt")]


class NeuIn(BaseModel):
    art: str = Field(pattern="^(website|anzeigen|druck|betreuung|sonstiges)$")
    titel: str = Field(min_length=2, max_length=200)
    buchung_id: str | None = None
    freigabe_id: str | None = None


@router.post("/kunden/{kid}/qualitaet")
def qualitaet_neu(kid: str, data: NeuIn, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
        if not cur.fetchone():
            raise HTTPException(404, "Kunde nicht gefunden.")
        if data.freigabe_id:
            cur.execute("SELECT 1 FROM kundenfreigaben WHERE id=%s AND kunden_id=%s", (_id(data.freigabe_id), kid))
            if not cur.fetchone():
                raise HTTPException(400, "Diese Freigabe gehört nicht zu diesem Kunden.")
        if data.buchung_id:
            cur.execute("SELECT 1 FROM buchungen WHERE id=%s AND kunden_id=%s", (_id(data.buchung_id), kid))
            if not cur.fetchone():
                raise HTTPException(400, "Diese Leistung gehört nicht zu diesem Kunden.")
        if data.freigabe_id and data.buchung_id:       # E03: Freigabe und Leistung müssen zusammenpassen
            cur.execute("SELECT buchung_id FROM kundenfreigaben WHERE id=%s", (_id(data.freigabe_id),))
            fb = cur.fetchone()["buchung_id"]
            if fb and str(fb) != str(data.buchung_id):
                raise HTTPException(400, "Diese Freigabe gehört zu einer anderen Leistung des Kunden.")
        cur.execute("SELECT id FROM qualitaetspruefungen WHERE kunden_id=%s AND art=%s AND status='offen' AND coalesce(buchung_id::text,'')=coalesce(%s,'')", (kid, data.art, data.buchung_id))
        vorh = cur.fetchone()
        if vorh:
            return {"ok": True, "id": vorh["id"], "vorhanden": True}     # keine zweite offene Prüfung für dieselbe Leistung
        if any(a and k == "freigabe" for k, _t, a, _pf in PUNKTE[data.art]) and not data.freigabe_id:
            cur.execute("SELECT count(*) AS n FROM kundenfreigaben WHERE kunden_id=%s AND status='freigegeben'", (kid,))
            if cur.fetchone()["n"]:
                raise HTTPException(400, "Bitte die Kundenfreigabe wählen, auf die sich die Prüfung bezieht. Sonst kann der Punkt „Freigabe“ nie erfüllt werden.")
        punkte = [{"schluessel": k, "text": t, "art": "auto" if a else "mensch", "pflicht": pf, "status": "offen", "notiz": ""} for k, t, a, pf in PUNKTE[data.art]]
        cur.execute("""INSERT INTO qualitaetspruefungen (kunden_id, buchung_id, freigabe_id, art, titel, punkte, erstellt_von) VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s) RETURNING id""",
                    (kid, data.buchung_id, data.freigabe_id, data.art, data.titel.strip(), json.dumps(punkte, ensure_ascii=False), user["email"]))
        qid = cur.fetchone()["id"]
        audit(cur, user, "qualitaet_angelegt", kid, {"art": data.art})
    return {"ok": True, "id": qid, "vorhanden": False}


class VerknuepfungIn(BaseModel):
    buchung_id: str | None = None
    freigabe_id: str | None = None


@router.put("/kunden/{kid}/qualitaet/{qid}/verknuepfung")
def verknuepfen(kid: str, qid: str, data: VerknuepfungIn, user: dict = Depends(require_admin)):
    """B05 Korrekturweg: Leistung und Freigabe einer noch offenen Prüfung nachträglich setzen oder ändern (nur eigene Kundendaten, Historie im Protokoll)."""
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT * FROM qualitaetspruefungen WHERE id=%s AND kunden_id=%s FOR UPDATE", (_id(qid), kid))
        q = cur.fetchone()
        if not q:
            raise HTTPException(404, "Prüfung nicht gefunden.")
        if q["status"] != "offen":
            raise HTTPException(409, "Abgeschlossene Prüfungen bleiben unverändert. Bitte eine neue Prüfung anlegen.")
        if data.freigabe_id:
            cur.execute("SELECT 1 FROM kundenfreigaben WHERE id=%s AND kunden_id=%s", (_id(data.freigabe_id), kid))
            if not cur.fetchone():
                raise HTTPException(400, "Diese Freigabe gehört nicht zu diesem Kunden.")
        if data.buchung_id:
            cur.execute("SELECT 1 FROM buchungen WHERE id=%s AND kunden_id=%s", (_id(data.buchung_id), kid))
            if not cur.fetchone():
                raise HTTPException(400, "Diese Leistung gehört nicht zu diesem Kunden.")
        if data.freigabe_id and data.buchung_id:       # E03: Freigabe und Leistung müssen zusammenpassen
            cur.execute("SELECT buchung_id FROM kundenfreigaben WHERE id=%s", (_id(data.freigabe_id),))
            fb = cur.fetchone()["buchung_id"]
            if fb and str(fb) != str(data.buchung_id):
                raise HTTPException(400, "Diese Freigabe gehört zu einer anderen Leistung des Kunden.")
        cur.execute("UPDATE qualitaetspruefungen SET buchung_id=%s, freigabe_id=%s, geaendert_am=now() WHERE id=%s", (data.buchung_id, data.freigabe_id, q["id"]))
        audit(cur, user, "qualitaet_verknuepft", kid, {"vorher": {"buchung": str(q["buchung_id"]), "freigabe": str(q["freigabe_id"])}, "nachher": {"buchung": data.buchung_id, "freigabe": data.freigabe_id}})
    return {"ok": True}


@router.get("/kunden/{kid}/qualitaet/optionen")
def optionen(kid: str, user: dict = Depends(require_admin)):
    """Auswahl für die Oberfläche: Leistungen und Kundenfreigaben (mit Status, Version, Gültigkeit) dieses Kunden."""
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT b.id, p.name, b.status FROM buchungen b JOIN produkte p ON p.code=b.produkt_code WHERE b.kunden_id=%s ORDER BY b.erstellt_am DESC", (kid,))
        leistungen = cur.fetchall()
        cur.execute("SELECT id, titel, art, status, version, angefragt_am, entschieden_am FROM kundenfreigaben WHERE kunden_id=%s ORDER BY angefragt_am DESC LIMIT 50", (kid,))
        fr = cur.fetchall()
        for f in fr:
            f["gueltig"] = freigabestand.gueltig(cur, f["id"])[0] if f["status"] == "freigegeben" else False
        return {"leistungen": leistungen, "freigaben": fr}


@router.get("/kunden/{kid}/qualitaet")
def qualitaet_liste(kid: str, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT * FROM qualitaetspruefungen WHERE kunden_id=%s ORDER BY erstellt_am DESC", (kid,))
        zeilen = cur.fetchall()
        for q in zeilen:
            if q["status"] == "offen":
                q["punkte"] = _frisch(cur, q)          # Anzeige: automatische Punkte immer aktuell
            q["offene_punkte"] = offene(q) if q["status"] == "offen" else []
            q["gueltigkeit"] = gueltigkeit(cur, q)
            q["hinweis"] = HINWEIS
        return zeilen


class PunktIn(BaseModel):
    schluessel: str
    status: str = Field(pattern="^(offen|ok|nicht_ok|entfaellt)$")
    notiz: str | None = Field(default=None, max_length=1000)


@router.put("/kunden/{kid}/qualitaet/{qid}/punkt")
def punkt_setzen(kid: str, qid: str, data: PunktIn, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT * FROM qualitaetspruefungen WHERE id=%s AND kunden_id=%s FOR UPDATE", (_id(qid), kid))
        q = cur.fetchone()
        if not q:
            raise HTTPException(404, "Prüfung nicht gefunden.")
        if q["status"] != "offen":
            raise HTTPException(409, "Diese Prüfung ist abgeschlossen.")
        punkte = q["punkte"]
        for p in punkte:
            if p["schluessel"] == data.schluessel:
                if p["art"] == "auto":
                    raise HTTPException(400, "Dieser Punkt wird automatisch aus vorhandenen Daten ermittelt. Bei Bedarf bitte die Ursache beheben.")
                if data.status == "entfaellt" and len((data.notiz or "").strip()) < 5:
                    raise HTTPException(400, "„Entfällt“ braucht eine kurze Begründung.")
                p.update({"status": data.status, "notiz": (data.notiz or "").strip(), "von": user["email"]})
                break
        else:
            raise HTTPException(404, "Prüfpunkt nicht gefunden.")
        cur.execute("UPDATE qualitaetspruefungen SET punkte=%s::jsonb, geaendert_am=now() WHERE id=%s", (json.dumps(punkte, ensure_ascii=False), q["id"]))
        audit(cur, user, "qualitaet_punkt", kid, {"punkt": data.schluessel, "status": data.status})
    return {"ok": True}


@router.post("/kunden/{kid}/qualitaet/{qid}/abschliessen")
def abschliessen(kid: str, qid: str, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT * FROM qualitaetspruefungen WHERE id=%s AND kunden_id=%s FOR UPDATE", (_id(qid), kid))
        q = cur.fetchone()
        if not q:
            raise HTTPException(404, "Prüfung nicht gefunden.")
        if q["status"] != "offen":
            return {"ok": True, "status": q["status"], "schon_abgeschlossen": True}
        q["punkte"] = _frisch(cur, q)
        fehlt = offene(q)
        if fehlt:
            raise HTTPException(409, "Noch nicht bestanden. Offen: " + "; ".join(fehlt))
        h = None
        if q["freigabe_id"]:
            h = freigabestand.aktuell(cur, q["freigabe_id"])[1]
        cur.execute("UPDATE qualitaetspruefungen SET status='bestanden', punkte=%s::jsonb, freigabe_stand_hash=%s, abgeschlossen_von=%s, abgeschlossen_am=now(), geaendert_am=now() WHERE id=%s",
                    (json.dumps(q["punkte"], ensure_ascii=False), h, user["email"], q["id"]))
        audit(cur, user, "qualitaet_bestanden", kid, {"art": q["art"]})
    return {"ok": True, "status": "bestanden"}


class AusnahmeIn(BaseModel):
    grund: str = Field(min_length=10, max_length=1000)


@router.post("/kunden/{kid}/qualitaet/{qid}/ausnahme")
def ausnahme(kid: str, qid: str, data: AusnahmeIn, user: dict = Depends(require_voll)):
    """Veröffentlichung trotz offener Punkte: nur mit vollem Admin-Zugriff und schriftlicher Begründung. Die offenen Punkte bleiben sichtbar festgehalten."""
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT * FROM qualitaetspruefungen WHERE id=%s AND kunden_id=%s FOR UPDATE", (_id(qid), kid))
        q = cur.fetchone()
        if not q:
            raise HTTPException(404, "Prüfung nicht gefunden.")
        if q["status"] != "offen":
            raise HTTPException(409, "Diese Prüfung ist schon abgeschlossen.")
        q["punkte"] = _frisch(cur, q)
        fehlt = offene(q)
        cur.execute("UPDATE qualitaetspruefungen SET status='ausnahme', punkte=%s::jsonb, ausnahme_grund=%s, ausnahme_von=%s, ausnahme_am=now(), geaendert_am=now() WHERE id=%s",
                    (json.dumps(q["punkte"], ensure_ascii=False), data.grund.strip(), user["email"], q["id"]))
        audit(cur, user, "qualitaet_ausnahme", kid, {"art": q["art"], "offen": fehlt, "grund": data.grund.strip()[:300]})
    return {"ok": True, "status": "ausnahme", "offene_punkte": fehlt}


def gueltigkeit(cur, q: dict) -> dict:
    """B14: Historischer Abschluss und heutige Verwendbarkeit getrennt. 'bestanden' bleibt in der Historie stehen; verwendbar ist die Prüfung nur, solange die Freigabe, auf der sie beruht,
    noch für den heutigen Stand gilt. Eine Prüfung mit Ausnahme gilt als bewusste Entscheidung und bleibt verwendbar."""
    if q["status"] == "offen":
        return {"verwendbar": False, "grund": "Die Prüfung ist noch nicht abgeschlossen."}
    if q["status"] == "ausnahme":
        return {"verwendbar": True, "grund": "Mit begründeter Ausnahme abgeschlossen."}
    if not q["freigabe_id"]:
        return {"verwendbar": True, "grund": "Bestanden (ohne verknüpfte Freigabe)."}
    ok, grund = freigabestand.gueltig(cur, q["freigabe_id"])
    if not ok:
        return {"verwendbar": False, "grund": "Überholt: " + grund}
    if q["freigabe_stand_hash"] and freigabestand.aktuell(cur, q["freigabe_id"])[1] != q["freigabe_stand_hash"] and not _altstand(cur, q):
        return {"verwendbar": False, "grund": "Der Stand hat sich seit der Prüfung geändert. Neue Prüfung erforderlich."}
    return {"verwendbar": True, "grund": "Bestanden, Freigabe gilt für den heutigen Stand."}


def _altstand(cur, q: dict) -> bool:
    """Prüfungen aus der Zeit vor der Bindung an die Demo-Dateien: Stand ohne Demo-Anteil vergleichen."""
    s, _ = freigabestand.aktuell(cur, q["freigabe_id"])
    s.pop("demo", None)
    return freigabestand.pruefsumme(s) == q["freigabe_stand_hash"]


def pruefstatus(cur, kid, art: str, bid=None) -> str:
    """Für Anzeigen: 'bestanden' | 'ausnahme' | 'ueberholt' | 'offen' | 'fehlt' (letzte Prüfung dieser Art; 'bestanden' nur, wenn sie heute noch verwendbar ist).
    Mit `bid` (E03) zählen nur Prüfungen dieser Leistung; eine Prüfung ohne Leistung nur, wenn der Kunde in der Kategorie genau eine laufende Leistung hat."""
    if bid:
        cur.execute("""SELECT * FROM qualitaetspruefungen q WHERE kunden_id=%s AND art=%s AND (buchung_id=%s OR (buchung_id IS NULL AND (
                         SELECT count(*) FROM buchungen b2 JOIN produkte p2 ON p2.code=b2.produkt_code WHERE b2.kunden_id=q.kunden_id AND b2.status NOT IN ('gekuendigt','beendet')
                           AND p2.kategorie=(SELECT p1.kategorie FROM buchungen b1 JOIN produkte p1 ON p1.code=b1.produkt_code WHERE b1.id=%s))=1))
                       ORDER BY erstellt_am DESC LIMIT 1""", (str(kid), art, str(bid), str(bid)))
    else:
        cur.execute("SELECT * FROM qualitaetspruefungen WHERE kunden_id=%s AND art=%s ORDER BY erstellt_am DESC LIMIT 1", (str(kid), art))
    q = cur.fetchone()
    if not q:
        return "fehlt"
    if q["status"] == "bestanden" and not gueltigkeit(cur, q)["verwendbar"]:
        return "ueberholt"
    return q["status"]


def veroeffentlichung_erlaubt(cur, kid) -> tuple[bool, str]:
    """B14 am Veröffentlichungspunkt: Darf die Website dieses Kunden jetzt live gehen? Sperrt nur, wo der neue Ablauf gilt: es gibt eine Website-Prüfung (dann muss die letzte verwendbar sein)
    oder einen laufenden, nicht abgeschlossenen Auftrag mit Website-Leistung in Einrichtung (dann muss überhaupt eine Prüfung vorliegen). Normale Aktualisierungen bestehender Kunden bleiben frei."""
    st = pruefstatus(cur, kid, "website")
    if st in ("bestanden", "ausnahme"):
        return True, ""
    if st == "ueberholt":
        return False, "Die Qualitätsprüfung ist überholt (Stand nach der Prüfung geändert). Bitte neu prüfen."
    if st == "offen":
        return False, "Die Qualitätsprüfung für die Website ist noch offen."
    cur.execute("""SELECT 1 FROM buchungen b JOIN produkte p ON p.code=b.produkt_code WHERE b.kunden_id=%s AND p.kategorie='website' AND b.status IN ('beauftragt','in_einrichtung')
                   AND EXISTS (SELECT 1 FROM umsetzungsuebergaben u WHERE u.kunden_id=b.kunden_id AND u.status<>'abgeschlossen') LIMIT 1""", (str(kid),))
    if cur.fetchone():
        return False, "Für die Website in Einrichtung liegt noch keine Qualitätsprüfung vor."
    return True, ""
