"""A09: Zugänge, Domains, Werbekonten und Profile: wem gehören sie, wer darf was, wer trägt die Kosten, was passiert bei Vertragsende.
Gespeichert werden NUR Metadaten und ein Verweis auf eine vorhandene sichere Ablage. Passwörter, Schlüssel und Tokens gehören nicht hierher: Eingaben, die danach aussehen, werden abgewiesen.
Für Bestandskunden bleiben Eigentum, Berechtigung und Kosten „unbekannt“, bis jemand sie bestätigt: nichts wird geraten."""
import json
import re
import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .db import tx
from .security import audit, require_admin, require_voll

router = APIRouter(prefix="/api/admin")
_GEHEIM = re.compile(r"(passwort|password|kennwort|passwd|pwd|pin|token|api[-_ ]?key|apikey|secret|zugangscode|schl(ü|ue)ssel)\s*[:=]\s*\S+", re.I)
_LANG = re.compile(r"\b[A-Za-z0-9_\-]{32,}\b")
WESENTLICH = ("eigentuemer", "berechtigung", "bei_vertragsende")      # B16: ändern den Sachstand, auf den sich eine erledigte Übergabe bezog
ARTEN = "domain|hosting|werbekonto|unternehmensprofil|social_konto|sonstiges"


def _id(x) -> str:
    try:
        return str(uuid.UUID(str(x)))
    except ValueError:
        raise HTTPException(404, "Nicht gefunden.")


def _sauber(*texte) -> None:
    for t in texte:
        if t and (_GEHEIM.search(t) or (_LANG.search(t) and "://" not in t)):
            raise HTTPException(400, "Bitte keine Passwörter, Schlüssel oder Tokens eintragen. Hinterlegen Sie nur einen Verweis auf die sichere Ablage (z. B. Name des Tresor-Eintrags).")


class ZugangIn(BaseModel):
    art: str = Field(pattern=f"^({ARTEN})$")
    bezeichnung: str = Field(min_length=2, max_length=200)
    anbieter: str | None = Field(default=None, max_length=200)
    buchung_id: str | None = None
    eigentuemer: str = Field(default="unbekannt", pattern="^(kunde|markentrix|unbekannt)$")
    berechtigung: str = Field(default="unbekannt", pattern="^(keine|lesen|bearbeiten|inhaber|unbekannt)$")
    kostentraeger: str = Field(default="unbekannt", pattern="^(kunde|markentrix|weiterberechnet|unbekannt)$")
    verantwortlich: str | None = Field(default=None, max_length=200)
    erneuerung_am: date | None = None
    bei_vertragsende: str = Field(default="unklar", pattern="^(uebergeben|entziehen|behalten|unklar)$")
    ablage_verweis: str | None = Field(default=None, max_length=300)
    notiz: str | None = Field(default=None, max_length=1000)


def _luecken(z: dict) -> list[str]:
    l = []
    if z["eigentuemer"] == "unbekannt":
        l.append("Eigentümer nicht geklärt")
    if z["berechtigung"] == "unbekannt":
        l.append("Berechtigung von Markentrix nicht geklärt")
    if z["kostentraeger"] == "unbekannt":
        l.append("Kostenträger nicht geklärt")
    if z["bei_vertragsende"] == "unklar":
        l.append("Vorgehen bei Vertragsende nicht festgelegt")
    if not (z["verantwortlich"] or "").strip():
        l.append("Kein Verantwortlicher für Erneuerung/Betreuung")
    return l


def _plan(z: dict) -> str:
    return {"uebergeben": "Bei Vertragsende an den Kunden übergeben", "entziehen": "Bei Vertragsende Markentrix-Zugriff entziehen",
            "behalten": "Bleibt bei Markentrix (Eigentum Markentrix): Fortführung bzw. Kündigung klären", "unklar": "Vorgehen klären"}[z["bei_vertragsende"]]


def liste(cur, kid: str) -> dict:
    cur.execute("SELECT * FROM kunden_zugaenge WHERE kunden_id=%s ORDER BY art, bezeichnung", (kid,))
    zeilen = cur.fetchall()
    for z in zeilen:
        z["luecken"] = _luecken(z)
        z["uebergabeschritt"] = _plan(z)
    offen = [z for z in zeilen if z["uebergabe_status"] == "offen" and z["bei_vertragsende"] in ("uebergeben", "entziehen")]
    return {"zugaenge": zeilen, "uebergabe_offen": len(offen), "mit_luecken": sum(1 for z in zeilen if z["luecken"]),
            "hinweis": "Hier stehen nur Angaben zu Zugängen, keine Zugangsdaten."}


@router.get("/kunden/{kid}/zugaenge")
def zugaenge_lesen(kid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return liste(cur, _id(kid))


@router.post("/kunden/{kid}/zugaenge")
def zugang_neu(kid: str, data: ZugangIn, user: dict = Depends(require_admin)):
    kid = _id(kid)
    _sauber(data.bezeichnung, data.anbieter, data.ablage_verweis, data.notiz, data.verantwortlich)
    with tx("admin") as cur:
        cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
        if not cur.fetchone():
            raise HTTPException(404, "Kunde nicht gefunden.")
        if data.buchung_id:
            cur.execute("SELECT 1 FROM buchungen WHERE id=%s AND kunden_id=%s", (_id(data.buchung_id), kid))
            if not cur.fetchone():
                raise HTTPException(400, "Diese Leistung gehört nicht zu diesem Kunden.")
        cur.execute("""INSERT INTO kunden_zugaenge (kunden_id, buchung_id, art, bezeichnung, anbieter, eigentuemer, berechtigung, kostentraeger, verantwortlich, erneuerung_am, bei_vertragsende, ablage_verweis, notiz, erstellt_von)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                    (kid, data.buchung_id, data.art, data.bezeichnung.strip(), data.anbieter, data.eigentuemer, data.berechtigung, data.kostentraeger, data.verantwortlich,
                     data.erneuerung_am, data.bei_vertragsende, data.ablage_verweis, data.notiz, user["email"]))
        zid = cur.fetchone()["id"]
        audit(cur, user, "zugang_angelegt", kid, {"art": data.art, "bezeichnung": data.bezeichnung[:80]})
    return {"ok": True, "id": zid}


class ZugangPatch(BaseModel):
    bezeichnung: str | None = Field(default=None, min_length=2, max_length=200)
    anbieter: str | None = Field(default=None, max_length=200)
    eigentuemer: str | None = Field(default=None, pattern="^(kunde|markentrix|unbekannt)$")
    berechtigung: str | None = Field(default=None, pattern="^(keine|lesen|bearbeiten|inhaber|unbekannt)$")
    kostentraeger: str | None = Field(default=None, pattern="^(kunde|markentrix|weiterberechnet|unbekannt)$")
    verantwortlich: str | None = Field(default=None, max_length=200)
    erneuerung_am: date | None = None
    bei_vertragsende: str | None = Field(default=None, pattern="^(uebergeben|entziehen|behalten|unklar)$")
    ablage_verweis: str | None = Field(default=None, max_length=300)
    notiz: str | None = Field(default=None, max_length=1000)


@router.patch("/kunden/{kid}/zugaenge/{zid}")
def zugang_aendern(kid: str, zid: str, data: ZugangPatch, user: dict = Depends(require_admin)):
    kid = _id(kid)
    gesetzt = data.model_dump(exclude_unset=True)
    _sauber(*[gesetzt.get(k) for k in ("bezeichnung", "anbieter", "ablage_verweis", "notiz", "verantwortlich")])
    if not gesetzt:
        return {"ok": True}
    with tx("admin") as cur:
        cur.execute("SELECT * FROM kunden_zugaenge WHERE id=%s AND kunden_id=%s FOR UPDATE", (_id(zid), kid))
        alt = cur.fetchone()
        if not alt:
            raise HTTPException(404, "Eintrag nicht gefunden.")
        for f, w in gesetzt.items():
            cur.execute(f"UPDATE kunden_zugaenge SET {f}=%s, geaendert_am=now() WHERE id=%s", (w, alt["id"]))
        wesentlich = sorted(f for f in WESENTLICH if f in gesetzt and gesetzt[f] != alt[f])
        if wesentlich and alt["uebergabe_status"] == "erledigt":       # B16: die frühere Erledigung galt für den früheren Sachstand
            nachweis = {"status": "erledigt", "bei_vertragsende": alt["bei_vertragsende"], "eigentuemer": alt["eigentuemer"], "berechtigung": alt["berechtigung"], "art": alt["erledigt_art"],
                        "nachweis": alt["erledigt_nachweis"], "erledigt_am": str(alt["erledigt_am"]), "erledigt_von": alt["erledigt_von"], "ersetzt_durch_aenderung_von": user["email"], "geaenderte_felder": wesentlich}
            cur.execute("""UPDATE kunden_zugaenge SET uebergabe_status='offen', erledigt_am=NULL, erledigt_von=NULL, erledigt_art=NULL, erledigt_nachweis=NULL, wieder_geoeffnet_am=now(),
                           uebergabe_nachweise = uebergabe_nachweise || %s::jsonb WHERE id=%s""", (json.dumps([nachweis], ensure_ascii=False), alt["id"]))
            audit(cur, user, "zugang_uebergabe_wieder_geoeffnet", kid, {"id": str(alt["id"]), "felder": wesentlich})
        audit(cur, user, "zugang_geaendert", kid, {"id": str(alt["id"]), "felder": sorted(gesetzt), "vorher": {k: str(alt[k]) for k in gesetzt if k in ("eigentuemer", "berechtigung", "kostentraeger", "bei_vertragsende")}})
    return {"ok": True}


class ErledigtIn(BaseModel):
    art: str = Field(default="dokumentiert", pattern="^(dokumentiert|technisch_bestaetigt)$")
    nachweis: str | None = Field(default=None, max_length=500)


@router.post("/kunden/{kid}/zugaenge/{zid}/erledigt")
def zugang_erledigt(kid: str, zid: str, data: ErledigtIn | None = None, user: dict = Depends(require_admin)):
    """Übergabe bzw. Entzug ist durchgeführt (Nachweis mit Person und Zeit). `dokumentiert` = Übergabe ist dokumentiert/mit dem Kunden bestätigt; `technisch_bestaetigt` = ein Mitarbeiter bestätigt,
    dass der Zugriff tatsächlich entzogen bzw. übertragen wurde. Das System prüft den technischen Entzug nicht selbst."""
    data = data or ErledigtIn()
    _sauber(data.nachweis)
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT bei_vertragsende, uebergabe_status FROM kunden_zugaenge WHERE id=%s AND kunden_id=%s FOR UPDATE", (_id(zid), kid))
        z = cur.fetchone()
        if not z:
            raise HTTPException(404, "Eintrag nicht gefunden.")
        if z["bei_vertragsende"] in ("unklar",):
            raise HTTPException(409, "Zuerst festlegen, was bei Vertragsende mit diesem Zugang passiert.")
        if z["uebergabe_status"] == "erledigt":
            return {"ok": True, "schon_erledigt": True}
        cur.execute("UPDATE kunden_zugaenge SET uebergabe_status='erledigt', erledigt_am=now(), erledigt_von=%s, erledigt_art=%s, erledigt_nachweis=%s, geaendert_am=now() WHERE id=%s",
                    (user["email"], data.art, (data.nachweis or "").strip() or None, _id(zid)))
        audit(cur, user, "zugang_uebergeben", kid, {"id": zid, "art": data.art})
    return {"ok": True}


@router.delete("/kunden/{kid}/zugaenge/{zid}")
def zugang_loeschen(kid: str, zid: str, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("DELETE FROM kunden_zugaenge WHERE id=%s AND kunden_id=%s RETURNING art, bezeichnung", (_id(zid), kid))
        z = cur.fetchone()
        if not z:
            raise HTTPException(404, "Eintrag nicht gefunden.")
        audit(cur, user, "zugang_entfernt", kid, {"art": z["art"], "bezeichnung": z["bezeichnung"][:80]})
    return {"ok": True}


@router.post("/kunden/{kid}/zugaenge/aus-websites")
def zugaenge_aus_websites(kid: str, user: dict = Depends(require_admin)):
    """Legt für vorhandene Websites der Kundin bzw. des Kunden je einen Domain-Eintrag an. Eigentum, Berechtigung und Kosten bleiben „unbekannt“. Wiederholung erzeugt keine Dubletten."""
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT domain FROM websites WHERE kunden_id=%s AND art='live' AND domain IS NOT NULL", (kid,))
        neu = 0
        for w in cur.fetchall():
            cur.execute("SELECT 1 FROM kunden_zugaenge WHERE kunden_id=%s AND art='domain' AND lower(bezeichnung)=lower(%s)", (kid, w["domain"]))
            if cur.fetchone():
                continue
            cur.execute("INSERT INTO kunden_zugaenge (kunden_id, art, bezeichnung, erstellt_von) VALUES (%s,'domain',%s,%s)", (kid, w["domain"], user["email"]))
            neu += 1
        if neu:
            audit(cur, user, "zugaenge_aus_websites", kid, {"neu": neu})
    return {"ok": True, "neu": neu}


class AusnahmeIn(BaseModel):
    begruendung: str = Field(min_length=10, max_length=500)


@router.post("/kunden/{kid}/zugaenge/{zid}/loeschausnahme")
def zugang_loeschausnahme(kid: str, zid: str, data: AusnahmeIn, user: dict = Depends(require_voll)):
    """Begründete Ausnahme: Dieser Zugang blockiert die Kundenlöschung nicht mehr, obwohl Eigentum bzw. Vorgehen ungeklärt oder Übergabe/Entzug offen sind (nur Volladmin, mit Audit).
    Es wird kein externes Konto gesperrt oder gelöscht; es werden keine Zugangsdaten gespeichert."""
    _sauber(data.begruendung)
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("UPDATE kunden_zugaenge SET loeschausnahme_grund=%s, loeschausnahme_von=%s, loeschausnahme_am=now(), geaendert_am=now() WHERE id=%s AND kunden_id=%s RETURNING bezeichnung",
                    (data.begruendung.strip(), user["email"], _id(zid), kid))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Eintrag nicht gefunden.")
        audit(cur, user, "zugang_loeschausnahme", kid, {"id": zid, "bezeichnung": r["bezeichnung"][:80], "grund": data.begruendung.strip()[:200]})
    return {"ok": True}
