"""A02/A03/A10: Verbindlicher Leistungsumfang je Buchung, Änderungsprozess, Aufgaben je gebuchter Leistung, Beendigung einzelner Leistungen.
Der Umfang wird aus Angebot bzw. Katalog nur VORGESCHLAGEN (nichts erfunden) und gilt erst nach ausdrücklicher Bestätigung. Danach ändert er sich nur über eine bestätigte Änderung.
Preise, Provisionen und Rechnungspläne ändert dieses Modul nie: Preiswirkungen einer Änderung sind Information für den Menschen, der sie im vorhandenen Preis- und Rechnungsablauf umsetzt."""
import json
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from . import abrechnungsklaerung
from .db import tx
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin")
FELDER = ("umfang", "grenzen", "zuarbeit", "zusagen")
AKTIV_STATUS = ("beauftragt", "in_einrichtung", "aktiv")


def _id(x) -> str:
    try:
        return str(uuid.UUID(str(x)))
    except ValueError:
        raise HTTPException(404, "Nicht gefunden.")


def _buchung(cur, kid: str, bid: str) -> dict:
    cur.execute("""SELECT b.*, p.name AS produkt_name, p.kategorie, p.abrechnung, p.leistungen AS katalog_leistungen
                   FROM buchungen b JOIN produkte p ON p.code = b.produkt_code WHERE b.id=%s AND b.kunden_id=%s""", (_id(bid), _id(kid)))
    b = cur.fetchone()
    if not b:
        raise HTTPException(404, "Diese Buchung gehört nicht zu diesem Kunden.")
    return b


def _inhalt(u: dict) -> dict:
    return {f: u.get(f) for f in FELDER}


# ------------------------------------------------------------------ A02: Vorschlag, Bestätigung, Historie
def _vorschlag(cur, kid: str, b: dict) -> dict:
    """Gültigen Umfang aus vorhandenen Quellen vorschlagen. Es wird nur übernommen, was dort steht."""
    cur.execute("""SELECT id, nummer, positionen, leistungen, angebot_inhalt FROM belege WHERE kunden_id=%s AND art='angebot' AND status='angenommen'
                   ORDER BY angenommen_am DESC NULLS LAST""", (kid,))
    passend = None
    for a in cur.fetchall():
        if (b["produkt_name"] or "").lower() in json.dumps(a["positionen"], ensure_ascii=False).lower():
            passend = a
            break
    umfang = grenzen = zusagen = None
    quelle, beleg = "buchung", None
    if passend:
        quelle, beleg = "angebot", passend["id"]
        zeilen = [z for z in (passend["leistungen"] or []) if isinstance(z, str) and z.strip() and not z.startswith("## ")]
        umfang = "\n".join(zeilen) or None
        ai = passend["angebot_inhalt"] or {}
        grenzen = (ai.get("nicht_enthalten") or "").strip() or None
        zusagen = (ai.get("zusage") or "").strip() or None
    if not umfang and b.get("katalog_leistungen"):
        kl = b["katalog_leistungen"]
        umfang = "\n".join(str(x) for x in kl if str(x).strip() and not str(x).startswith("## ")) if isinstance(kl, list) else None
        umfang = umfang or None
        quelle = "buchung"
    if b.get("notiz") and not zusagen:
        zusagen = None      # Buchungsnotizen sind keine bestätigten Zusagen: nicht übernehmen
    fehlt = [n for n, w in (("Leistungsumfang", umfang), ("Mengen/Grenzen", grenzen), ("Zuarbeit des Kunden", None), ("Zusätzliche Zusagen", zusagen)) if not w]
    return {"umfang": umfang, "grenzen": grenzen, "zuarbeit": None, "zusagen": zusagen, "quelle": quelle, "angebot_beleg_id": beleg,
            "pruefhinweis": "Bitte prüfen und ergänzen: " + ", ".join(fehlt) + "." if fehlt else None}


def _stand_schreiben(cur, u: dict, von: str, aenderung_id=None) -> None:
    cur.execute("UPDATE buchung_umfang_staende SET gueltig_bis=now() WHERE buchung_id=%s AND gueltig_bis IS NULL", (u["buchung_id"],))
    cur.execute("""INSERT INTO buchung_umfang_staende (buchung_id, kunden_id, version, inhalt, aenderung_id, erstellt_von) VALUES (%s,%s,%s,%s::jsonb,%s,%s)
                   ON CONFLICT (buchung_id, version) DO NOTHING""", (u["buchung_id"], u["kunden_id"], u["version"], json.dumps(_inhalt(u), ensure_ascii=False), aenderung_id, von))


@router.get("/kunden/{kid}/umfang")
def umfang_liste(kid: str, user: dict = Depends(require_admin)):
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("""SELECT b.id, b.status, b.beginn, b.ende, b.beendet_grund, b.monatlich_cent, b.projekt_cent, b.einrichtung_cent, p.name AS produkt, p.kategorie, p.abrechnung
                       FROM buchungen b JOIN produkte p ON p.code=b.produkt_code WHERE b.kunden_id=%s ORDER BY b.erstellt_am""", (kid,))
        buchungen = cur.fetchall()
        aus = []
        for b in buchungen:
            cur.execute("SELECT * FROM buchung_umfang WHERE buchung_id=%s", (b["id"],))
            u = cur.fetchone()
            cur.execute("SELECT version, inhalt, gueltig_von, gueltig_bis, aenderung_id, erstellt_von FROM buchung_umfang_staende WHERE buchung_id=%s ORDER BY version DESC", (b["id"],))
            staende = cur.fetchall()
            cur.execute("SELECT * FROM buchung_aenderungen WHERE buchung_id=%s ORDER BY erstellt_am DESC", (b["id"],))
            aend = cur.fetchall()
            cur.execute("SELECT count(*) AS n FROM aufgaben WHERE buchung_id=%s AND status='offen'", (b["id"],))
            offen = cur.fetchone()["n"]
            zustand = "fehlt" if not u else ("bestaetigt" if u["bestaetigt_am"] else ("pruefbeduerftig" if u["pruefbeduerftig"] else "entwurf"))
            aus.append({"buchung": b, "umfang": u, "zustand": zustand, "staende": staende, "aenderungen": aend, "offene_aufgaben": offen})
    return {"buchungen": aus}


@router.post("/kunden/{kid}/buchungen/{bid}/umfang/uebernehmen")
def umfang_uebernehmen(kid: str, bid: str, user: dict = Depends(require_admin)):
    """Legt den Umfang als Vorschlag (prüfbedürftig, nicht bestätigt) an. Wiederholung ändert nichts."""
    with tx("admin") as cur:
        b = _buchung(cur, kid, bid)
        cur.execute("SELECT * FROM buchung_umfang WHERE buchung_id=%s FOR UPDATE", (b["id"],))
        u = cur.fetchone()
        if u:
            return {"ok": True, "vorhanden": True, "umfang": u}
        v = _vorschlag(cur, str(b["kunden_id"]), b)
        cur.execute("""INSERT INTO buchung_umfang (buchung_id, kunden_id, umfang, grenzen, zuarbeit, zusagen, angebot_beleg_id, quelle, pruefbeduerftig, pruefhinweis)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,true,%s) ON CONFLICT (buchung_id) DO NOTHING RETURNING *""",
                    (b["id"], b["kunden_id"], v["umfang"], v["grenzen"], v["zuarbeit"], v["zusagen"], v["angebot_beleg_id"], v["quelle"], v["pruefhinweis"]))
        u = cur.fetchone()
        if not u:
            cur.execute("SELECT * FROM buchung_umfang WHERE buchung_id=%s", (b["id"],))
            return {"ok": True, "vorhanden": True, "umfang": cur.fetchone()}
        audit(cur, user, "umfang_vorgeschlagen", str(b["kunden_id"]), {"buchung": str(b["id"]), "quelle": v["quelle"]})
    return {"ok": True, "vorhanden": False, "umfang": u}


class UmfangIn(BaseModel):
    umfang: str | None = Field(default=None, max_length=4000)
    grenzen: str | None = Field(default=None, max_length=2000)
    zuarbeit: str | None = Field(default=None, max_length=2000)
    zusagen: str | None = Field(default=None, max_length=2000)


@router.put("/kunden/{kid}/buchungen/{bid}/umfang")
def umfang_entwurf(kid: str, bid: str, data: UmfangIn, user: dict = Depends(require_admin)):
    """Vorschlag bearbeiten. Ein bestätigter Umfang ist gesperrt (auch in der Datenbank): dafür gibt es Änderungen."""
    with tx("admin") as cur:
        b = _buchung(cur, kid, bid)
        cur.execute("SELECT * FROM buchung_umfang WHERE buchung_id=%s FOR UPDATE", (b["id"],))
        u = cur.fetchone()
        if not u:
            raise HTTPException(404, "Zuerst den Umfang übernehmen.")
        if u["bestaetigt_am"]:
            raise HTTPException(409, "Der Umfang ist bestätigt. Änderungen laufen über „Änderung erfassen“, damit nichts unbemerkt wechselt.")
        neu = {f: (getattr(data, f) or "").strip() or None for f in FELDER}
        cur.execute("UPDATE buchung_umfang SET umfang=%s, grenzen=%s, zuarbeit=%s, zusagen=%s, quelle='manuell', geaendert_am=now() WHERE buchung_id=%s RETURNING *",
                    (neu["umfang"], neu["grenzen"], neu["zuarbeit"], neu["zusagen"], b["id"]))
        u = cur.fetchone()
        audit(cur, user, "umfang_bearbeitet", str(b["kunden_id"]), {"buchung": str(b["id"])})
    return {"ok": True, "umfang": u}


@router.post("/kunden/{kid}/buchungen/{bid}/umfang/bestaetigen")
def umfang_bestaetigen(kid: str, bid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        b = _buchung(cur, kid, bid)
        cur.execute("SELECT * FROM buchung_umfang WHERE buchung_id=%s FOR UPDATE", (b["id"],))
        u = cur.fetchone()
        if not u:
            raise HTTPException(404, "Zuerst den Umfang übernehmen.")
        if u["bestaetigt_am"]:
            return {"ok": True, "schon_bestaetigt": True, "umfang": u}
        if not (u["umfang"] or "").strip():
            raise HTTPException(400, "Ohne beschriebene Leistungen kann der Umfang nicht bestätigt werden.")
        cur.execute("UPDATE buchung_umfang SET bestaetigt_am=now(), bestaetigt_von=%s, pruefbeduerftig=false, pruefhinweis=NULL WHERE buchung_id=%s RETURNING *", (user["email"], b["id"]))
        u = cur.fetchone()
        _stand_schreiben(cur, u, user["email"])
        audit(cur, user, "umfang_bestaetigt", str(b["kunden_id"]), {"buchung": str(b["id"]), "version": u["version"]})
    return {"ok": True, "umfang": u}


# ------------------------------------------------------------------ A02: Änderungen
class AenderungIn(BaseModel):
    art: str = Field(pattern="^(zusatz|aenderung|beendigung)$")
    beschreibung: str = Field(min_length=3, max_length=4000)
    neue_werte: dict[str, str] = Field(default_factory=dict)
    preis_einmalig_cent: int | None = Field(default=None, ge=0)
    preis_monatlich_cent: int | None = Field(default=None, ge=0)
    aufgaben_wirkung: str | None = Field(default=None, max_length=1000)
    termin_wirkung: str | None = Field(default=None, max_length=1000)
    wirksam_ab: date | None = None          # nur bei Beendigung: gewünschtes Ende (leer = sofort)


def auswirkung(cur, b: dict, a: dict) -> dict:
    """Was die Änderung für Preis, Aufgaben und Termin bedeutet: nur vorhandene Daten und die Angaben des Bearbeiters."""
    cur.execute("SELECT count(*) AS n FROM aufgaben WHERE buchung_id=%s AND status='offen'", (b["id"],))
    offen = cur.fetchone()["n"]
    return {
        "preis": {"bisher_monatlich_cent": b["monatlich_cent"], "bisher_projekt_cent": b["projekt_cent"], "neu_einmalig_cent": a.get("preis_einmalig_cent"),
                  "neu_monatlich_cent": a.get("preis_monatlich_cent"), "hinweis": "Preise werden hier nicht geändert. Zusatzpreise bitte über Angebot bzw. Buchung abbilden."},
        "aufgaben": {"offen_bei_dieser_leistung": offen, "angabe": a.get("aufgaben_wirkung") or "nicht angegeben"},
        "termin": {"beginn": b["beginn"], "ende": b["ende"], "angabe": a.get("termin_wirkung") or "nicht angegeben"},
    }


@router.post("/kunden/{kid}/buchungen/{bid}/aenderungen")
def aenderung_neu(kid: str, bid: str, data: AenderungIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        b = _buchung(cur, kid, bid)
        cur.execute("SELECT bestaetigt_am FROM buchung_umfang WHERE buchung_id=%s", (b["id"],))
        u = cur.fetchone()
        if data.art in ("zusatz", "aenderung") and not (u and u["bestaetigt_am"]):
            raise HTTPException(409, "Zuerst den ursprünglichen Umfang bestätigen. Erst dann kann eine Änderung darauf aufbauen.")
        unbekannt = [k for k in data.neue_werte if k not in FELDER]
        if unbekannt:
            raise HTTPException(400, "Unbekannte Felder: " + ", ".join(unbekannt))
        if data.art in ("zusatz", "aenderung") and not any((v or "").strip() for v in data.neue_werte.values()):
            raise HTTPException(400, "Bitte den neuen Wortlaut für mindestens ein Feld angeben (Umfang, Grenzen, Zuarbeit oder Zusagen).")
        cur.execute("""INSERT INTO buchung_aenderungen (kunden_id, buchung_id, art, beschreibung, neue_werte, preis_einmalig_cent, preis_monatlich_cent, aufgaben_wirkung, termin_wirkung, wirksam_ab, erstellt_von)
                       VALUES (%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s,%s) RETURNING *""",
                    (b["kunden_id"], b["id"], data.art, data.beschreibung.strip(), json.dumps({k: v.strip() for k, v in data.neue_werte.items() if (v or "").strip()}, ensure_ascii=False),
                     data.preis_einmalig_cent, data.preis_monatlich_cent, data.aufgaben_wirkung, data.termin_wirkung, data.wirksam_ab, user["email"]))
        a = cur.fetchone()
        audit(cur, user, "umfang_aenderung_erfasst", str(b["kunden_id"]), {"aenderung": str(a["id"]), "art": data.art})
        return {"ok": True, "aenderung": a, "auswirkung": auswirkung(cur, b, a)}


def _aenderung(cur, kid: str, aid: str) -> dict:
    cur.execute("SELECT * FROM buchung_aenderungen WHERE id=%s AND kunden_id=%s FOR UPDATE", (_id(aid), _id(kid)))
    a = cur.fetchone()
    if not a:
        raise HTTPException(404, "Änderung nicht gefunden.")
    return a


@router.post("/kunden/{kid}/aenderungen/{aid}/zur-bestaetigung")
def aenderung_zur_bestaetigung(kid: str, aid: str, bg: BackgroundTasks, user: dict = Depends(require_admin)):
    """Schickt die Änderung als Freigabe an den Kunden (vorhandene Freigabefunktion mit Version, Link und Nachweis)."""
    with tx("admin") as cur:
        a = _aenderung(cur, kid, aid)
        b = _buchung(cur, kid, str(a["buchung_id"]))
        if a["status"] != "entwurf":
            raise HTTPException(409, "Diese Änderung wurde schon weitergegeben oder abgeschlossen.")
        text = [f"Leistung: {b['produkt_name']}", f"Art: {a['art']}", "", a["beschreibung"]]
        for f, w in (a["neue_werte"] or {}).items():
            text.append(f"\nNeu ({f}):\n{w}")
        if a["preis_einmalig_cent"] is not None:
            text.append(f"\nEinmalig: {a['preis_einmalig_cent'] / 100:.2f} € netto".replace(".", ","))
        if a["preis_monatlich_cent"] is not None:
            text.append(f"Monatlich: {a['preis_monatlich_cent'] / 100:.2f} € netto".replace(".", ","))
        if a["termin_wirkung"]:
            text.append("\nTermin: " + a["termin_wirkung"])
    from . import routes_zusammenarbeit    # verzögert: Schichtregel (kein routes_* auf Modulebene)
    f = routes_zusammenarbeit.a_freigabe_neu(kid, routes_zusammenarbeit.FreigabeIn(titel=f"Änderung: {b['produkt_name']}"[:200], art="sonstiges", inhalt="\n".join(text)), bg, user)
    with tx("admin") as cur:
        a = _aenderung(cur, kid, aid)
        cur.execute("UPDATE buchung_aenderungen SET status='zur_bestaetigung', freigabe_id=%s WHERE id=%s AND status='entwurf' RETURNING id", (f["id"], a["id"]))
        if not cur.fetchone():
            raise HTTPException(409, "Die Änderung wurde inzwischen anderweitig bearbeitet.")
        audit(cur, user, "umfang_aenderung_zur_bestaetigung", kid, {"aenderung": str(a["id"]), "freigabe": str(f["id"])})
    return {"ok": True, "freigabe_id": f["id"]}


class BestaetigungIn(BaseModel):
    nachweis: str = Field(min_length=10, max_length=1000)


@router.post("/kunden/{kid}/aenderungen/{aid}/bestaetigen")
def aenderung_bestaetigen(kid: str, aid: str, data: BestaetigungIn, user: dict = Depends(require_admin)):
    """Für Vereinbarungen außerhalb des Portals (z. B. schriftlich per Mail): der Nachweis wird festgehalten."""
    with tx("admin") as cur:
        a = _aenderung(cur, kid, aid)
        if a["status"] not in ("entwurf", "zur_bestaetigung"):
            raise HTTPException(409, "Diese Änderung ist schon bestätigt, angewendet oder verworfen.")
        cur.execute("UPDATE buchung_aenderungen SET status='bestaetigt', bestaetigung_art='schriftlich_extern', bestaetigung_nachweis=%s, bestaetigt_von=%s, bestaetigt_am=now() WHERE id=%s",
                    (data.nachweis.strip(), user["email"], a["id"]))
        audit(cur, user, "umfang_aenderung_bestaetigt", kid, {"aenderung": str(a["id"]), "art": "schriftlich_extern"})
    return {"ok": True}


@router.post("/kunden/{kid}/aenderungen/{aid}/verwerfen")
def aenderung_verwerfen(kid: str, aid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        a = _aenderung(cur, kid, aid)
        if a["status"] in ("angewendet", "verworfen"):
            raise HTTPException(409, "Diese Änderung ist schon abgeschlossen.")
        cur.execute("UPDATE buchung_aenderungen SET status='verworfen' WHERE id=%s", (a["id"],))
        if a["freigabe_id"]:
            cur.execute("UPDATE kundenfreigaben SET status='zurueckgezogen' WHERE id=%s AND status='wartet'", (a["freigabe_id"],))
        audit(cur, user, "umfang_aenderung_verworfen", kid, {"aenderung": str(a["id"])})
    return {"ok": True}


SCHRITTE = {
    "preis": "Preis abbilden",
    "aufgaben": "Aufgaben anpassen",
    "termin": "Liefertermin anpassen",
}


def _schritte_anlegen(cur, a: dict, b: dict) -> list[str]:
    """B03: Die Änderung ist bestätigt und im Umfang übernommen. Was darüber hinaus umgesetzt werden muss, wird als verbindliche Aufgabe mit Verantwortlichem angelegt (keine automatische Preis-, Vertrags- oder Provisionsänderung).
    Eine Aufgabe je Auswirkung, Wiederholung erzeugt nichts doppelt (auto_schluessel)."""
    from .umsetzung import fuer_buchung   # verzögert (Zuordnung je Auftrag)
    ue = fuer_buchung(cur, b)
    zust = ue and ue["verantwortlich_name"]
    heute = heute_berlin()
    soll = []
    if a["preis_einmalig_cent"] is not None or a["preis_monatlich_cent"] is not None:
        e = "" if a["preis_einmalig_cent"] is None else f"einmalig {a['preis_einmalig_cent'] / 100:.2f} € netto".replace(".", ",")
        m = "" if a["preis_monatlich_cent"] is None else f"monatlich {a['preis_monatlich_cent'] / 100:.2f} € netto".replace(".", ",")
        soll.append(("preis", "Preis der Änderung abbilden: " + ", ".join(x for x in (e, m) if x),
                     "Den Preis im vorhandenen Weg umsetzen: zusätzliches Angebot bzw. Buchung/Rechnungsplan. Erst erledigen, wenn der Beleg bzw. die Buchung existiert (Nummer in die Aufgabenbeschreibung). "
                     "Das Provisionsmodell bleibt unverändert; Provisionen entstehen nur nach den bestehenden Regeln aus Buchungen."))
    if a["aufgaben_wirkung"]:
        soll.append(("aufgaben", "Aufgaben anpassen: " + a["aufgaben_wirkung"][:120], a["aufgaben_wirkung"]))
    if a["termin_wirkung"]:
        soll.append(("termin", "Liefertermin anpassen: " + a["termin_wirkung"][:120], a["termin_wirkung"] + "\nTermin beim Kunden bestätigen und im Projekt eintragen."))
    neu = []
    for art, titel, text in soll:
        cur.execute("""INSERT INTO aufgaben (kunden_id, titel, beschreibung, zustaendig, faellig_am, quelle, auto_schluessel, buchung_id)
                       VALUES (%s,%s,%s,%s,%s,'auto',%s,%s) ON CONFLICT (auto_schluessel) DO NOTHING RETURNING id""",
                    (b["kunden_id"], f"{titel} ({b['produkt_name']})"[:200], f"Änderung: {a['beschreibung'][:300]}\n\n{text}", zust, heute + timedelta(days=3), f"aend:{a['id']}:{art}", b["id"]))
        r = cur.fetchone()
        if r:
            neu.append(art)
    return neu


def umsetzung_fortschritt(cur, aenderung_id) -> dict:
    """Live: wie weit ist die operative Umsetzung einer angewendeten Änderung? Quelle sind die Folgeaufgaben."""
    cur.execute("SELECT id, titel, status, zustaendig, faellig_am, erledigt_von, erledigt_am, auto_schluessel FROM aufgaben WHERE auto_schluessel LIKE %s ORDER BY auto_schluessel", (f"aend:{aenderung_id}:%",))
    z = cur.fetchall()
    offen = [x for x in z if x["status"] == "offen"]
    abgebrochen = [x for x in z if x["status"] == "abgebrochen"]      # Q8: abgebrochene Schritte sind nicht erbracht
    return {"schritte": z, "offen": len(offen), "erledigt": sum(1 for x in z if x["status"] == "erledigt"), "abgebrochen": len(abgebrochen), "vollstaendig": not offen and not abgebrochen}


@router.get("/kunden/{kid}/aenderungen")
def aenderungen_liste(kid: str, user: dict = Depends(require_admin)):
    """Alle Änderungen des Kunden mit Status, Inhalt, Kundenentscheidung und Umsetzungsfortschritt."""
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("""SELECT a.*, p.name AS produkt, f.status AS freigabe_status, f.entschieden_am AS freigabe_am, f.entschieden_name AS freigabe_von, f.kommentar AS freigabe_kommentar
                       FROM buchung_aenderungen a JOIN buchungen b ON b.id=a.buchung_id JOIN produkte p ON p.code=b.produkt_code LEFT JOIN kundenfreigaben f ON f.id=a.freigabe_id
                       WHERE a.kunden_id=%s ORDER BY a.erstellt_am DESC LIMIT 100""", (kid,))
        z = cur.fetchall()
        for a in z:
            a["umsetzung"] = umsetzung_fortschritt(cur, a["id"]) if a["status"] == "angewendet" else None
            a["naechste_aktion"] = {"entwurf": "Zur Kundenbestätigung senden oder schriftlichen Nachweis erfassen", "zur_bestaetigung": "Auf Kundenentscheidung warten; bei Freigabe anwenden",
                                    "bestaetigt": "Anwenden", "angewendet": "Folgeschritte abarbeiten" if a["umsetzung"] and not a["umsetzung"]["vollstaendig"] else "Abgeschlossen", "verworfen": "–"}[a["status"]]
            if a["status"] == "zur_bestaetigung" and a["freigabe_status"] == "freigegeben":
                a["naechste_aktion"] = "Kunde hat bestätigt: jetzt anwenden"
            if a["status"] == "zur_bestaetigung" and a["freigabe_status"] in ("abgelehnt", "zurueckgezogen"):
                a["naechste_aktion"] = "Kunde hat abgelehnt: verwerfen oder überarbeiten"
        return z


@router.post("/kunden/{kid}/aenderungen/{aid}/anwenden")
def aenderung_anwenden(kid: str, aid: str, user: dict = Depends(require_admin)):
    """Übernimmt eine bestätigte Änderung in den gültigen Umfang (neue Version, alter Stand bleibt erhalten). Genau einmal."""
    with tx("admin") as cur:
        a = _aenderung(cur, kid, aid)
        if a["status"] == "angewendet":
            raise HTTPException(409, "Diese Änderung wurde schon angewendet.")
        if a["status"] == "verworfen":
            raise HTTPException(409, "Diese Änderung wurde verworfen.")
        art = a["bestaetigung_art"]
        if a["status"] != "bestaetigt":
            if a["freigabe_id"]:
                cur.execute("SELECT status, entschieden_name FROM kundenfreigaben WHERE id=%s", (a["freigabe_id"],))
                f = cur.fetchone()
                if f and f["status"] == "freigegeben":
                    art = "kundenfreigabe"
                    cur.execute("UPDATE buchung_aenderungen SET status='bestaetigt', bestaetigung_art='kundenfreigabe', bestaetigt_von=%s, bestaetigt_am=now() WHERE id=%s", (f["entschieden_name"] or "Kunde", a["id"]))
            if art != "kundenfreigabe":
                raise HTTPException(409, "Die Änderung ist noch nicht bestätigt (Kundenfreigabe oder schriftlicher Nachweis fehlt).")
        b = _buchung(cur, kid, str(a["buchung_id"]))
        cur.execute("SELECT * FROM buchung_umfang WHERE buchung_id=%s FOR UPDATE", (b["id"],))
        u = cur.fetchone()
        if a["art"] == "beendigung":
            stand = _beenden(cur, b, a["beschreibung"], a["wirksam_ab"], user)
            cur.execute("UPDATE buchung_aenderungen SET status='angewendet', angewendet_am=now(), angewendet_von=%s WHERE id=%s", (user["email"], a["id"]))
            audit(cur, user, "umfang_aenderung_angewendet", kid, {"aenderung": str(a["id"]), "art": "beendigung"})
            return {"ok": True, "beendet": stand}
        if not u or not u["bestaetigt_am"]:
            raise HTTPException(409, "Der ursprüngliche Umfang ist nicht bestätigt.")
        neu = {f: (a["neue_werte"] or {}).get(f, u[f]) for f in FELDER}
        if a["art"] == "zusatz":       # Zusatz ergänzt, ersetzt nicht
            neu = {f: ((u[f] + "\n" if u[f] else "") + (a["neue_werte"] or {}).get(f, "")).strip() if (a["neue_werte"] or {}).get(f) else u[f] for f in FELDER}
        cur.execute("SELECT set_config('mk.umfang_erlaubt', 'ja', true)")
        cur.execute("UPDATE buchung_umfang SET umfang=%s, grenzen=%s, zuarbeit=%s, zusagen=%s, version=version+1, geaendert_am=now() WHERE buchung_id=%s RETURNING *",
                    (neu["umfang"], neu["grenzen"], neu["zuarbeit"], neu["zusagen"], b["id"]))
        u = cur.fetchone()
        cur.execute("SELECT set_config('mk.umfang_erlaubt', '', true)")
        _stand_schreiben(cur, u, user["email"], a["id"])
        cur.execute("UPDATE buchung_aenderungen SET status='angewendet', angewendet_am=now(), angewendet_von=%s WHERE id=%s", (user["email"], a["id"]))
        neu_schritte = _schritte_anlegen(cur, a, b)
        audit(cur, user, "umfang_aenderung_angewendet", kid, {"aenderung": str(a["id"]), "version": u["version"], "folgeschritte": neu_schritte})
        fort = umsetzung_fortschritt(cur, a["id"])
    return {"ok": True, "umfang": u, "umsetzung": fort, "hinweis": ("Umfang übernommen. Noch offen: " + ", ".join(SCHRITTE[x["auto_schluessel"].split(":")[2]] for x in fort["schritte"] if x["status"] == "offen")) if fort["offen"] else "Umfang übernommen, keine weiteren Schritte nötig."}


# ------------------------------------------------------------------ A03: Aufgaben je gebuchter Leistung
def aufgaben_erzeugen(cur, b: dict) -> dict:
    """Erzeugt die Aufgaben der Vorlagen passend zur Kategorie der Leistung. Jede Aufgabe entsteht je Buchung genau einmal (Laufende je Monat).
    Vorlagen im Status „entwurf“ liefern Aufgaben mit dem Hinweis „Vorlage ungeprüft“."""
    if b["status"] not in AKTIV_STATUS:
        return {"erzeugt": 0, "grund": "Die Leistung ist nicht aktiv."}
    cur.execute("SELECT * FROM leistung_vorlagen WHERE kategorie=%s AND aktiv AND (produkt_code IS NULL OR produkt_code=%s) ORDER BY sortierung", (b["kategorie"], b.get("produkt_code")))
    vorlagen = cur.fetchall()
    from .umsetzung import fuer_buchung   # verzögert (Zuordnung je Auftrag)
    ue = fuer_buchung(cur, b)
    zust = ue and ue["verantwortlich_name"]
    heute = heute_berlin()
    erzeugt = 0
    for v in vorlagen:
        if v["art"] == "laufend" and b["status"] != "aktiv":
            continue
        schluessel = f"lv:{b['id']}:{v['schluessel']}" + (f":{heute:%Y-%m}" if v["art"] == "laufend" else "")
        beschr = [f"Leistung: {b['produkt_name']}"]
        if v["voraussetzung"]:
            beschr.append("Voraussetzung: " + v["voraussetzung"] + (" (wird beim Abschließen geprüft)" if v.get("vorgaenger") or v.get("braucht") else ""))
        if v["freigabe"]:
            beschr.append("Braucht Kundenfreigabe des geprüften Stands.")
        if v["abschluss"]:
            beschr.append("Abschlusskriterium: " + v["abschluss"])
        if v["status"] != "bestaetigt":
            beschr.append("Vorlage ungeprüft (Entwurf): Bitte Ablauf fachlich prüfen.")
        basis = b["beginn"] if b["beginn"] and b["beginn"] > heute else heute
        cur.execute("""INSERT INTO aufgaben (kunden_id, titel, beschreibung, zustaendig, faellig_am, quelle, auto_schluessel, buchung_id, vorlage_status, vorlage_schluessel, periode)
                       VALUES (%s,%s,%s,%s,%s,'auto',%s,%s,%s,%s,%s) ON CONFLICT (auto_schluessel) DO NOTHING RETURNING id""",
                    (b["kunden_id"], f"{v['titel']} ({b['produkt_name']})"[:200], "\n".join(beschr), zust, basis + timedelta(days=v["tage"]), schluessel, b["id"], v["status"], v["schluessel"],
                     f"{heute:%Y-%m}" if v["art"] == "laufend" else None))
        if cur.fetchone():
            erzeugt += 1
    return {"erzeugt": erzeugt, "vorlagen": len(vorlagen)}


@router.post("/kunden/{kid}/buchungen/{bid}/aufgaben-erzeugen")
def aufgaben_route(kid: str, bid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        b = _buchung(cur, kid, bid)
        r = aufgaben_erzeugen(cur, b)
        if r["erzeugt"]:
            audit(cur, user, "leistungsaufgaben_erzeugt", kid, {"buchung": str(b["id"]), "anzahl": r["erzeugt"]})
    return {"ok": True, **r}


def _monate(von: date, bis: date):
    """Alle Monate (1. Tag) von `von` bis einschließlich `bis`."""
    m = von.replace(day=1)
    while m <= bis:
        yield m
        m = date(m.year + (m.month == 12), m.month % 12 + 1, 1)


def luecken_erkennen(cur, b: dict) -> int:
    """Q9: Perioden früherer Monate, in denen eine wiederkehrende Aufgabe dieser Leistung fehlt, werden als Lücke zur Klärung festgehalten (einmalig, wiederholungssicher).
    Untergrenze: der Monat der ersten Aufgabe dieser Leistung (Nachweis, dass sie lief) und nicht vor dem Beginn; Obergrenze: Vormonat bzw. das Leistungsende.
    Ob technischer Ausfall, vereinbarte Pause oder tatsächlich ausgefallene Leistung vorliegt, ist nicht ableitbar und wird vom Verantwortlichen entschieden."""
    if b["status"] != "aktiv":
        return 0
    cur.execute("SELECT min(erstellt_am)::date AS e FROM aufgaben WHERE buchung_id=%s", (b["id"],))
    erste = (cur.fetchone() or {}).get("e")
    if not erste:
        return 0
    heute = heute_berlin()
    von = max(erste, b["beginn"] or erste).replace(day=1)
    bis = date(heute.year - (heute.month == 1), (heute.month - 2) % 12 + 1, 1)          # Vormonat
    end = b.get("ende") or b.get("ende_geplant")
    if end:
        bis = min(bis, end.replace(day=1))
    if von > bis:
        return 0
    cur.execute("SELECT * FROM leistung_vorlagen WHERE kategorie=%s AND aktiv AND art='laufend' AND (produkt_code IS NULL OR produkt_code=%s)", (b["kategorie"], b.get("produkt_code")))
    vorl = cur.fetchall()
    from .umsetzung import fuer_buchung
    ue = fuer_buchung(cur, b)
    zust = ue and ue["verantwortlich_name"]
    neu = 0
    for v in vorl:
        cur.execute("SELECT periode FROM aufgaben WHERE buchung_id=%s AND vorlage_schluessel=%s AND periode IS NOT NULL", (b["id"], v["schluessel"]))
        da = {r["periode"] for r in cur.fetchall()}
        for m in _monate(von, bis):
            per = f"{m:%Y-%m}"
            if per in da:
                continue
            cur.execute("""INSERT INTO leistung_luecken (kunden_id, buchung_id, vorlage_schluessel, periode, zustaendig) VALUES (%s,%s,%s,%s,%s)
                           ON CONFLICT DO NOTHING RETURNING id""", (b["kunden_id"], b["id"], v["schluessel"], per, zust))
            if cur.fetchone():
                neu += 1
    return neu


class LueckeIn(BaseModel):
    entscheidung: str = Field(pattern="^(nachholen|pause|ausgefallen)$")
    begruendung: str = Field(min_length=10, max_length=1000)


@router.get("/leistungsluecken")
def luecken_liste(status: str = "offen", user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("""SELECT l.*, k.firma, p.name AS produkt FROM leistung_luecken l JOIN kunden k ON k.id=l.kunden_id JOIN buchungen b ON b.id=l.buchung_id JOIN produkte p ON p.code=b.produkt_code
                       WHERE (%s='alle' OR l.status=%s) ORDER BY l.periode, k.firma LIMIT 300""", (status, status))
        return cur.fetchall()


def luecke_entscheiden(cur, user: dict, lid: str, entscheidung: str, begruendung: str) -> dict:
    cur.execute("SELECT * FROM leistung_luecken WHERE id=%s FOR UPDATE", (_id(lid),))
    l = cur.fetchone()
    if not l:
        raise HTTPException(404, "Lücke nicht gefunden.")
    if l["status"] == "geklaert":
        return {"ok": True, "schon_geklaert": True, "entscheidung": l["entscheidung"]}
    aufgabe = None
    if entscheidung == "nachholen":
        cur.execute("""SELECT b.*, p.name AS produkt_name, p.kategorie FROM buchungen b JOIN produkte p ON p.code=b.produkt_code WHERE b.id=%s""", (l["buchung_id"],))
        b = cur.fetchone()
        cur.execute("SELECT * FROM leistung_vorlagen WHERE kategorie=%s AND schluessel=%s AND (produkt_code IS NULL OR produkt_code=%s) ORDER BY produkt_code NULLS LAST LIMIT 1", (b["kategorie"], l["vorlage_schluessel"], b["produkt_code"]))
        v = cur.fetchone()
        if not v:
            raise HTTPException(409, "Die Vorlage gibt es nicht mehr; bitte „ausgefallen“ mit Begründung wählen.")
        cur.execute("""INSERT INTO aufgaben (kunden_id, titel, beschreibung, zustaendig, faellig_am, quelle, auto_schluessel, buchung_id, vorlage_status, vorlage_schluessel, periode)
                       VALUES (%s,%s,%s,%s,%s,'auto',%s,%s,%s,%s,%s) ON CONFLICT (auto_schluessel) DO NOTHING RETURNING id""",
                    (l["kunden_id"], f"{v['titel']} ({b['produkt_name']}) – Nachholung {l['periode']}"[:200],
                     f"Nachholung der Periode {l['periode']} (Lücke nach Ausfall, Begründung: {begruendung.strip()}).\nHinweis: Es gilt der heutige Vorlagenstand; der damalige Stand ist nicht gespeichert. Bitte den Umfang prüfen.",
                     l["zustaendig"], heute_berlin(), f"lv:{l['buchung_id']}:{l['vorlage_schluessel']}:{l['periode']}", l["buchung_id"], v["status"], v["schluessel"], l["periode"]))
        r = cur.fetchone()
        aufgabe = str(r["id"]) if r else None
    cur.execute("UPDATE leistung_luecken SET status='geklaert', entscheidung=%s, begruendung=%s, geklaert_von=%s, geklaert_am=now() WHERE id=%s", (entscheidung, begruendung.strip(), user["email"], l["id"]))
    audit(cur, user, "leistungsluecke_geklaert", str(l["kunden_id"]), {"luecke": str(l["id"]), "periode": l["periode"], "entscheidung": entscheidung, "aufgabe": aufgabe})
    return {"ok": True, "entscheidung": entscheidung, "aufgabe": aufgabe}


@router.post("/leistungsluecken/{lid}/entscheiden")
def luecke_route(lid: str, data: LueckeIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return luecke_entscheiden(cur, user, lid, data.entscheidung, data.begruendung)


STAPEL = 200


def lauf(cfg=None, limit: int = STAPEL) -> dict:
    """Hintergrundlauf (eigener Job, unabhängig von SMTP und Umfragen): erzeugt fehlende Leistungsaufgaben in begrenzten Stapeln mit Fortsetzung.
    Jede Buchung wird höchstens einmal je Berliner Tag verarbeitet (`aufgaben_lauf_am`); die nächsten Läufe setzen dort fort, bis alle dran waren. Parallelsicher (SKIP LOCKED) und wiederholbar (Dedupe über auto_schluessel).
    Neue Aufträge erhalten ihre Aufgaben spätestens mit dem nächsten Takt (1 Minute), bei mehr als einem Stapel offener Buchungen in den folgenden Takten."""
    heute = heute_berlin()
    with tx("system") as cur:
        cur.execute("""SELECT b.*, p.name AS produkt_name, p.kategorie FROM buchungen b JOIN produkte p ON p.code=b.produkt_code JOIN kunden k ON k.id=b.kunden_id
                       WHERE b.status = ANY(%s) AND k.status IN ('onboarding','aktiv') AND k.geloescht_am IS NULL AND (b.aufgaben_lauf_am IS NULL OR b.aufgaben_lauf_am < %s)
                       ORDER BY b.aufgaben_lauf_am NULLS FIRST, b.id LIMIT %s FOR UPDATE OF b SKIP LOCKED""", (list(AKTIV_STATUS), heute, limit))
        zeilen = cur.fetchall()
        erzeugt = 0
        for b in zeilen:
            erzeugt += aufgaben_erzeugen(cur, b)["erzeugt"]
            luecken_erkennen(cur, b)
            cur.execute("UPDATE buchungen SET aufgaben_lauf_am=%s WHERE id=%s", (heute, b["id"]))
        cur.execute("""SELECT count(*) AS n FROM buchungen b JOIN kunden k ON k.id=b.kunden_id
                       WHERE b.status = ANY(%s) AND k.status IN ('onboarding','aktiv') AND k.geloescht_am IS NULL AND (b.aufgaben_lauf_am IS NULL OR b.aufgaben_lauf_am < %s)""", (list(AKTIV_STATUS), heute))
        rest = cur.fetchone()["n"]
    return {"verarbeitet": len(zeilen), "aufgaben_neu": erzeugt, "noch_offen": rest}


@router.get("/leistungsvorlagen")
def vorlagen_liste(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("SELECT * FROM leistung_vorlagen ORDER BY kategorie, sortierung")
        return cur.fetchall()


class VorlageStatusIn(BaseModel):
    status: str = Field(pattern="^(entwurf|bestaetigt)$")
    aktiv: bool = True


@router.put("/leistungsvorlagen/{kategorie}/{schluessel}")
def vorlage_status(kategorie: str, schluessel: str, data: VorlageStatusIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("UPDATE leistung_vorlagen SET status=%s, aktiv=%s WHERE kategorie=%s AND schluessel=%s RETURNING kategorie", (data.status, data.aktiv, kategorie, schluessel))
        if not cur.fetchone():
            raise HTTPException(404, "Vorlage nicht gefunden.")
        audit(cur, user, "leistungsvorlage_status", None, {"kategorie": kategorie, "schluessel": schluessel, "status": data.status})
    return {"ok": True}


# ------------------------------------------------------------------ A10: einzelne Leistung beenden
BERLIN = ZoneInfo("Europe/Berlin")


def heute_berlin() -> date:
    """Tagesgrenze in der Zeitzone des Betriebs (nicht des Servers): eine Kündigung „zum 31.03.“ gilt bis zum Ende dieses Berliner Tages."""
    return datetime.now(BERLIN).date()


def _abrechnung_folge(cur, b: dict, ende: date, user_name: str | None) -> dict:
    """B02: Was bedeutet das Ende dieser Leistung für die Abrechnung? Aus Buchungen erzeugte Pläne passen sich von selbst an (die Leistung entfällt ab Wirksamkeit).
    Unabhängige Pläne mit festen Positionen kennt keine Zuordnung zur Leistung: dafür entsteht eine verbindliche Aufgabe mit Verantwortlichem. Positionen werden nie verändert."""
    cur.execute("SELECT id, titel, aus_buchungen, positionen, enddatum, aktiv, intervall_monate FROM abrechnungsplaene WHERE kunden_id=%s AND aktiv", (b["kunden_id"],))
    plaene = cur.fetchall()
    automatisch = [p["titel"] for p in plaene if p["aus_buchungen"]]
    manuell = [p for p in plaene if not p["aus_buchungen"] and p["positionen"]]
    from .umsetzung import fuer_buchung   # verzögert (Zuordnung je Auftrag)
    ue = fuer_buchung(cur, b)
    zust = (ue and ue["verantwortlich_name"]) or user_name
    aufgaben = []
    for p in manuell:
        schl = f"planende:{b['id']}:{p['id']}"
        cur.execute("""INSERT INTO aufgaben (kunden_id, titel, beschreibung, zustaendig, faellig_am, quelle, auto_schluessel, buchung_id)
                       VALUES (%s,%s,%s,%s,%s,'auto',%s,%s) ON CONFLICT (auto_schluessel) DO NOTHING RETURNING id""",
                    (b["kunden_id"], f"Rechnungsplan prüfen: {p['titel']}"[:200],
                     f"Die Leistung „{b['produkt_name']}“ endet am {ende:%d.%m.%Y}. Der Rechnungsplan „{p['titel']}“ enthält feste Positionen und wird NICHT automatisch angepasst. "
                     "Bitte prüfen, ob Positionen entfallen oder der Plan endet, und die Aufgabe erst danach erledigen.", zust, ende, schl, b["id"]))
        r = cur.fetchone()
        if r:
            aufgaben.append(str(r["id"]))
        abrechnungsklaerung.planende_anlegen(cur, b, p, ende, zust)     # sperrt den Plan ab Leistungsende, bis eine überprüfbare Entscheidung vorliegt
    return {"automatisch_angepasst": automatisch, "manuell_zu_pruefen": [p["titel"] for p in manuell], "neue_aufgaben": aufgaben}


def abrechnung_status(cur, buchung_id) -> dict:
    """Live-Zustand der Abrechnungs-Folgeschritte einer Leistung. Maßgeblich ist die Klärung des Plans (überprüfbare Entscheidung), nicht das Abhaken der allgemeinen Aufgabe."""
    cur.execute("SELECT status FROM abrechnung_klaerungen WHERE buchung_id=%s AND art='planende'", (buchung_id,))
    k = [r["status"] for r in cur.fetchall()]
    if k:
        return {"offen": sum(1 for x in k if x == "offen"), "geklaert": sum(1 for x in k if x == "geklaert"), "vollstaendig": all(x == "geklaert" for x in k)}
    cur.execute("SELECT status FROM aufgaben WHERE buchung_id=%s AND auto_schluessel LIKE 'planende:%%'", (buchung_id,))
    z = [r["status"] for r in cur.fetchall()]
    return {"offen": sum(1 for s in z if s == "offen"), "geklaert": sum(1 for s in z if s == "erledigt"), "vollstaendig": bool(z) and all(s == "erledigt" for s in z) or not z}


def _wirksam(cur, b: dict, ende: date, grund: str, user: dict | None, status: str = "beendet") -> dict:
    """Die Beendigung wird wirksam: Status, Ende, Aufgaben dieser Leistung schließen (mit Vermerk, nicht gelöscht). Idempotent."""
    neu_status = status
    cur.execute("""UPDATE buchungen SET status=%s, ende=%s, wirksam_am=now(), beendet_grund=coalesce(beendet_grund,%s), beendet_am=coalesce(beendet_am, now())
                   WHERE id=%s AND status NOT IN ('gekuendigt','beendet') RETURNING id""", (neu_status, ende, grund.strip()[:500], b["id"]))
    if not cur.fetchone():
        return {"schon_beendet": True, "status": b["status"]}
    cur.execute("""UPDATE aufgaben SET status='abgebrochen', abgebrochen_am=now(), abgebrochen_ausloeser=%s, abgebrochen_grund=%s
                   WHERE buchung_id=%s AND status='offen' AND coalesce(auto_schluessel,'') NOT LIKE 'planende:%%' RETURNING id""",
                ("Leistung beendet" + (f" von {user['email']}" if user else " (geplantes Ende erreicht)"), "Leistung beendet: " + grund.strip()[:300], b["id"]))
    abgeschlossen = len(cur.fetchall())
    audit(cur, user, "leistung_beendet", str(b["kunden_id"]), {"buchung": str(b["id"]), "ende": str(ende), "aufgaben_abgebrochen": abgeschlossen})
    return {"status": neu_status, "ende": str(ende), "aufgaben_abgebrochen": abgeschlossen}


def _beenden(cur, b: dict, grund: str, ende: date | None, user: dict) -> dict:
    """Kündigungserklärung → geplantes Ende → wirksame Beendigung. Liegt das Ende in der Zukunft, läuft die Leistung (Aufgaben, Abrechnung) unverändert bis dahin;
    der tägliche Lauf `enden_vollziehen` setzt sie am Tag nach dem Ende auf „gekündigt“. Wiederholung ist unschädlich."""
    if b["status"] in ("gekuendigt", "beendet"):
        return {"schon_beendet": True, "status": b["status"]}
    heute = heute_berlin()
    ende = ende or heute
    if ende > heute:
        cur.execute("""UPDATE buchungen SET ende_geplant=%s, kuendigung_erklaert_am=coalesce(kuendigung_erklaert_am, now()), beendet_grund=%s
                       WHERE id=%s AND status NOT IN ('gekuendigt','beendet')""", (ende, grund.strip()[:500], b["id"]))
        abr = _abrechnung_folge(cur, b, ende, user.get("name") or user["email"])
        audit(cur, user, "leistung_kuendigung_erklaert", str(b["kunden_id"]), {"buchung": str(b["id"]), "ende_geplant": str(ende)})
        return {"status": b["status"], "geplant_zum": str(ende), "wirksam": False, "hinweis": "Die Leistung läuft bis zum Enddatum unverändert weiter; danach endet sie automatisch.", "abrechnung": abr}
    cur.execute("UPDATE buchungen SET kuendigung_erklaert_am=coalesce(kuendigung_erklaert_am, now()), ende_geplant=%s WHERE id=%s", (ende, b["id"]))
    r = _wirksam(cur, b, ende, grund, user)
    r["wirksam"] = True
    r["abrechnung"] = _abrechnung_folge(cur, b, ende, user.get("name") or user["email"])
    return r


def enden_vollziehen(cfg=None) -> int:
    """Täglich/bei jedem Takt: Leistungen, deren geplantes Ende vorbei ist (Berliner Datum: am Tag NACH dem Ende), werden wirksam beendet. Parallel- und wiederholungssicher."""
    n = 0
    with tx("system") as cur:
        cur.execute("""SELECT b.*, p.name AS produkt_name FROM buchungen b JOIN produkte p ON p.code=b.produkt_code
                       WHERE b.ende_geplant < %s AND b.wirksam_am IS NULL AND b.status NOT IN ('gekuendigt','beendet') ORDER BY b.ende_geplant LIMIT 200 FOR UPDATE OF b SKIP LOCKED""", (heute_berlin(),))
        for b in cur.fetchall():
            r = _wirksam(cur, b, b["ende_geplant"], b["beendet_grund"] or "Geplantes Ende erreicht", None, "gekuendigt")
            if not r.get("schon_beendet"):
                n += 1
    return n


class BeendenIn(BaseModel):
    grund: str = Field(min_length=5, max_length=500)
    ende: date | None = None
    bestaetigt: bool = False


@router.post("/kunden/{kid}/buchungen/{bid}/beenden")
def leistung_beenden(kid: str, bid: str, data: BeendenIn, user: dict = Depends(require_admin)):
    """Beendet eine einzelne Leistung. Ohne ausdrückliche Bestätigung passiert nichts außer der Vorschau. Löscht keine Daten."""
    with tx("admin") as cur:
        b = _buchung(cur, kid, bid)
        cur.execute("SELECT count(*) AS n FROM aufgaben WHERE buchung_id=%s AND status='offen'", (b["id"],))
        offen = cur.fetchone()["n"]
        cur.execute("SELECT count(*) AS n, string_agg(p.name, ', ') AS namen FROM buchungen x JOIN produkte p ON p.code=x.produkt_code WHERE x.kunden_id=%s AND x.id<>%s AND x.status = ANY(%s)", (b["kunden_id"], b["id"], list(AKTIV_STATUS) + ["pausiert"]))
        rest = cur.fetchone()
        zukunft = bool(data.ende and data.ende > heute_berlin())
        vorschau = {"leistung": b["produkt_name"], "offene_aufgaben_werden_abgeschlossen": 0 if zukunft else offen,
                    "zeitpunkt": (f"Die Leistung läuft bis {data.ende:%d.%m.%Y} unverändert weiter und endet danach automatisch." if zukunft else "Die Beendigung wird sofort wirksam."), "andere_leistungen_bleiben": rest["namen"] or "keine",
                    "monatliche_abrechnung": "Die Leistung entfällt aus künftigen Wartungsrechnungen, die aus Buchungen erzeugt werden. Bereits gestellte Rechnungen bleiben.",
                    "daten": "Es werden keine Daten gelöscht."}
        if not data.bestaetigt:
            return {"ok": True, "vorschau": vorschau, "beendet": False}
        res = _beenden(cur, b, data.grund, data.ende, user)
        return {"ok": True, "vorschau": vorschau, "beendet": bool(res.get("wirksam") or res.get("schon_beendet")), **res}
