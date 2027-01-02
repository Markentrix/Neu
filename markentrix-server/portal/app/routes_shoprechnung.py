import json
"""Shop: Rechnung, die der Betrieb (Shop-Kunde) selbst erstellt und an seine Käuferin bzw. seinen Käufer schickt.
Standardmäßig aus. Der Betrieb trägt seine Angaben ein (Steuernummer oder USt-IdNr, Kleinunternehmer ja/nein, Steuersatz); Markentrix prüft sie nicht.
Fortlaufende Nummer je Betrieb und Jahr. Die steuerliche und rechtliche Richtigkeit liegt beim Betrieb bzw. seiner Steuerberatung."""
from datetime import date, datetime
from io import BytesIO

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Spacer

from . import pdf
from . import sitedienste as sd
from .db import tx
from .routes_shop import _gate, _uuid
from .security import EMAIL_RE, audit, rate_limit, require_inhaber

kunde = APIRouter(prefix="/api/kunde/shop")


class RechnungEinstIn(BaseModel):
    re_aktiv: bool = False
    re_praefix: str = Field(default="RE", pattern=r"^[A-Z0-9]{1,6}$")
    re_steuernr: str = Field(default="", max_length=40)
    re_ustid: str = Field(default="", max_length=20)
    re_kleinunternehmer: bool = True
    re_mwst: int = Field(default=19, ge=0, le=19)
    re_zahlungsziel_tage: int = Field(default=14, ge=0, le=90)
    re_bank: str = Field(default="", max_length=300)
    re_fusszeile: str = Field(default="", max_length=400)


FELDER = ("re_aktiv", "re_praefix", "re_steuernr", "re_ustid", "re_kleinunternehmer", "re_mwst", "re_zahlungsziel_tage", "re_bank", "re_fusszeile")


def _einst(cur, kid) -> dict:
    cur.execute("SELECT " + ", ".join(FELDER) + " FROM shop_einstellungen WHERE kunden_id=%s", (kid,))
    e = cur.fetchone()
    return dict(e) if e else {"re_aktiv": False, "re_praefix": "RE", "re_steuernr": "", "re_ustid": "", "re_kleinunternehmer": True, "re_mwst": 19, "re_zahlungsziel_tage": 14, "re_bank": "", "re_fusszeile": ""}


@kunde.get("/rechnung-einstellungen")
def einst_lesen(user: dict = Depends(require_inhaber)):
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        return _einst(cur, user["kunden_id"])


@kunde.put("/rechnung-einstellungen")
def einst_speichern(data: RechnungEinstIn, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    if data.re_mwst not in (0, 7, 19):
        raise HTTPException(422, "Der Steuersatz muss 0, 7 oder 19 Prozent sein.")
    if data.re_aktiv and not (data.re_steuernr.strip() or data.re_ustid.strip()):
        raise HTTPException(422, "Für Rechnungen braucht es die Steuernummer oder die USt-IdNr. des Betriebs.")
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("SELECT strasse, plz, ort FROM kunden WHERE id=%s", (kid,))
        a = cur.fetchone()
        if data.re_aktiv and not (a["strasse"] and a["plz"] and a["ort"]):
            raise HTTPException(422, "Für Rechnungen muss die vollständige Anschrift des Betriebs hinterlegt sein. Bitte bei Markentrix melden.")
        werte = [kid] + [getattr(data, f).strip() if isinstance(getattr(data, f), str) else getattr(data, f) for f in FELDER]
        cur.execute("INSERT INTO shop_einstellungen (kunden_id, " + ", ".join(FELDER) + ") VALUES (" + ",".join(["%s"] * (len(FELDER) + 1)) + ") ON CONFLICT (kunden_id) DO UPDATE SET "
                    + ", ".join(f"{f}=EXCLUDED.{f}" for f in FELDER) + ", geaendert_am=now()", werte)
        audit(cur, user, "shop_rechnung_einstellungen", kid, {"aktiv": data.re_aktiv})
    return {"ok": True}


def rechnung_pdf(betrieb: dict, e: dict, b: dict, pos: list, altbestand: bool = False, storno: dict | None = None) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=22 * mm, bottomMargin=20 * mm, title=("Stornobeleg " + storno["nummer"]) if storno else "Rechnung " + b["rechnung_nummer"])
    adr = ", ".join(x for x in [betrieb.get("strasse"), " ".join(y for y in [betrieb.get("plz"), betrieb.get("ort")] if y)] if x)
    steuer = "  ·  ".join(x for x in [f"Steuernummer: {e['re_steuernr']}" if e["re_steuernr"] else "", f"USt-IdNr.: {e['re_ustid']}" if e["re_ustid"] else ""] if x)
    a = b.get("adresse") or {}
    empf = [b["name"]] + ([a.get("strasse") or "", f"{a.get('plz') or ''} {a.get('ort') or ''}".strip()] if a else [])
    vz = -1 if storno else 1
    zeilen = []
    for p in pos:
        t = p["name"] + (f" – {p['variante_name']}" if p.get("variante_name") else "") + (f" ({p['farbe_name']})" if p.get("farbe_name") else "") + (f", Wunschtext: {p['wunschtext']}" if p.get("wunschtext") else "")
        zeilen.append([t, str(p["menge"]), pdf.euro(vz * p["einzelpreis_cent"]), pdf.euro(vz * p["einzelpreis_cent"] * p["menge"])])
    summen = [("Zwischensumme", pdf.euro(vz * b["zwischensumme_cent"]))]
    if b.get("rabatt_cent"):
        summen.append((f"Rabatt {b['rabatt_code'] or ''}".strip(), pdf.euro(-vz * b["rabatt_cent"])))
    summen.append(("Versand", pdf.euro(vz * b["versand_cent"])))
    gesamt = b["summe_cent"]
    summen.append(("Stornobetrag" if storno else "Rechnungsbetrag", pdf.euro(vz * gesamt)))
    teile = [pdf.p(betrieb.get("firma") or "", pdf.H1), pdf.p(adr, pdf.KLEIN), pdf.p(steuer, pdf.KLEIN), Spacer(1, 8 * mm)]
    kopf = [pdf.p(f"Stornobeleg {storno['nummer']}", pdf.H2), pdf.p(f"Datum: {pdf.datum(storno['datum'])}"), pdf.p(f"Zur Rechnung {b['rechnung_nummer']} vom {pdf.datum(b['rechnung_am'])}")] if storno else \
           [pdf.p("Rechnung", pdf.H2), pdf.p(f"Rechnungsnummer: {b['rechnung_nummer']}"), pdf.p(f"Rechnungsdatum: {pdf.datum(b['rechnung_am'])}")]
    teile += [pdf.p(x) for x in empf if x] + [Spacer(1, 7 * mm)] + kopf + [
              pdf.p(f"Bestellung: {b['ref']} vom {pdf.datum(b['erstellt_am'])}"), pdf.p("Leistungszeitpunkt: Rechnungsdatum, sofern nicht anders vereinbart"), Spacer(1, 5 * mm),
              pdf.tabelle(["Artikel", "Menge", "Einzelpreis", "Summe"], zeilen, rechts_ab=1), Spacer(1, 4 * mm)]
    teile += [pdf.p(f"{k}: {v}", pdf.TXT) for k, v in summen]
    if storno:
        teile.append(pdf.p("Die Bestellung wurde storniert; die Rechnung wird hiermit in voller Höhe aufgehoben. Die Rechnung selbst bleibt unverändert aufbewahrt.", pdf.TXT))
        teile.append(pdf.p("Hinweis für den Betrieb: Wie ein Storno steuerlich zu behandeln ist (Umsatzsteuerberichtigung, Aufbewahrung, ggf. Gutschrift statt Stornobeleg), prüft der Betrieb mit seiner Steuerberatung. Dieser Beleg ist keine Steuerberatung.", pdf.KLEIN))
    if altbestand:
        teile.append(pdf.p("Hinweis: Zu dieser Rechnung wurde der Stand bei der Ausstellung nicht gespeichert (Altbestand). Bestellung, Positionen und Angaben des Betriebs entsprechen dem heutigen Stand und sind nicht als Original nachweisbar.", pdf.KLEIN))
    if storno:
        return _bauen(doc, buf, teile)
    if e["re_kleinunternehmer"]:
        teile.append(pdf.p("Gemäß § 19 UStG wird keine Umsatzsteuer berechnet.", pdf.KLEIN))
    else:
        satz = e["re_mwst"]
        netto = round(gesamt / (1 + satz / 100))
        teile.append(pdf.p(f"Enthaltene Umsatzsteuer {satz} %: {pdf.euro(gesamt - netto)} (Nettobetrag {pdf.euro(netto)})", pdf.KLEIN))
    rest = max(0, gesamt - b["gutschein_cent"])
    if b.get("gutschein_cent"):
        teile.append(pdf.p(f"Bereits bezahlt mit Gutschein {b['gutschein_code'] or ''}: {pdf.euro(b['gutschein_cent'])}".replace("Gutschein :", "Gutschein:"), pdf.TXT))
    if b.get("bezahlt_am") or rest == 0:
        teile.append(pdf.p("Der Betrag ist bezahlt." + (f" Zahlungseingang: {pdf.datum(b['bezahlt_am'])}" if b.get("bezahlt_am") else ""), pdf.H2))
    else:
        teile.append(pdf.p(f"Zu zahlen: {pdf.euro(rest)}" + (f", zahlbar innerhalb von {e['re_zahlungsziel_tage']} Tagen" if e["re_zahlungsziel_tage"] else ", sofort fällig"), pdf.H2))
        if e["re_bank"]:
            teile.append(pdf.p("Zahlungsverbindung: " + e["re_bank"], pdf.TXT))
    if e["re_fusszeile"]:
        teile += [Spacer(1, 6 * mm), pdf.p(e["re_fusszeile"], pdf.KLEIN)]
    return _bauen(doc, buf, teile)


def _bauen(doc, buf, teile) -> bytes:
    doc.build(teile)
    return buf.getvalue()


def _bereit(cur, user: dict, bid: str, erzeugen: bool):
    """Liest Bestellung, Positionen und Betrieb; vergibt bei Bedarf die Rechnungsnummer (einmalig, fortlaufend)."""
    kid = user["kunden_id"]
    e = _einst(cur, kid)
    if not e["re_aktiv"]:
        raise HTTPException(409, "Rechnungen sind noch nicht eingeschaltet. Bitte erst unter Einstellungen die Rechnungsangaben ausfüllen.")
    cur.execute("SELECT * FROM shop_bestellungen WHERE id=%s AND kunden_id=%s FOR UPDATE", (_uuid(bid), kid))
    b = cur.fetchone()
    if not b:
        raise HTTPException(404, "Bestellung nicht gefunden.")
    if b["status"] == "storniert" and not b["rechnung_nummer"]:
        raise HTTPException(409, "Zu einer stornierten Bestellung gibt es keine Rechnung.")
    if not b["rechnung_nummer"]:
        if not erzeugen:
            raise HTTPException(404, "Zu dieser Bestellung wurde noch keine Rechnung erstellt.")
        jahr = datetime.now(sd.TZ).year
        cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("shoprechnung:" + str(kid),))
        cur.execute("SELECT coalesce(max(rechnung_nr),0)+1 AS n FROM shop_bestellungen WHERE kunden_id=%s AND rechnung_nummer LIKE %s", (kid, f"{e['re_praefix']}-{jahr}-%"))
        nr = cur.fetchone()["n"]
        cur.execute("SELECT firma, strasse, plz, ort FROM kunden WHERE id=%s", (kid,))
        stand = _stand(e, dict(cur.fetchone()), b, _positionen(cur, b["id"]))     # Inhalt zum Ausstellungszeitpunkt (Version 2: vollständig)
        cur.execute("UPDATE shop_bestellungen SET rechnung_nr=%s, rechnung_nummer=%s, rechnung_am=%s, rechnung_stand=%s::jsonb WHERE id=%s RETURNING *",
                    (nr, f"{e['re_praefix']}-{jahr}-{nr:04d}", datetime.now(sd.TZ).date(), json.dumps(stand, default=str), b["id"]))
        b = cur.fetchone()
        audit(cur, user, "shop_rechnung_erstellt", kid, {"ref": b["ref"], "nummer": b["rechnung_nummer"]})
    st = b.get("rechnung_stand")
    if st and st.get("version") == 2:      # ausgestellte Rechnung: gespeicherter Stand, spätere Änderungen an Betrieb, Einstellungen, Bestellung oder Positionen wirken nicht zurück
        return _aus_stand(b, st)
    # Altbestand (ohne vollständigen Stand): heutiger Stand, ausdrücklich gekennzeichnet; nichts wird nachträglich als Original festgeschrieben
    pos = _positionen(cur, b["id"])
    cur.execute("SELECT firma, strasse, plz, ort FROM kunden WHERE id=%s", (kid,))
    if st:
        return b, pos, dict(st["betrieb"]), {**e, **st["einstellungen"]}, True
    return b, pos, cur.fetchone(), e, True


def _positionen(cur, bid) -> list:
    cur.execute("SELECT name, variante_name, farbe_name, wunschtext, menge, einzelpreis_cent FROM shop_positionen WHERE bestellung_id=%s ORDER BY name", (bid,))
    return [dict(x) for x in cur.fetchall()]


BESTELL_FELDER = ("ref", "name", "email", "adresse", "erstellt_am", "zwischensumme_cent", "versand_cent", "summe_cent", "rabatt_cent", "rabatt_code", "gutschein_cent", "gutschein_code", "bezahlt_am")


def _stand(e: dict, betrieb: dict, b: dict, pos: list) -> dict:
    """Alles, was die Rechnung (PDF) zeigt, zum Ausstellungszeitpunkt."""
    return {"version": 2, "betrieb": betrieb, "einstellungen": {k: v for k, v in e.items() if k.startswith("re_")},
            "bestellung": {k: b.get(k) for k in BESTELL_FELDER}, "positionen": pos}


def _aus_stand(b: dict, st: dict):
    bb = {**b, **st["bestellung"]}
    for k in ("erstellt_am", "bezahlt_am"):
        v = bb.get(k)
        if isinstance(v, str):
            bb[k] = datetime.fromisoformat(v) if "T" in v or " " in v else date.fromisoformat(v)
    return bb, st["positionen"], dict(st["betrieb"]), dict(st["einstellungen"]), False


@kunde.post("/bestellungen/{bid}/rechnung")
def rechnung_erstellen(bid: str, user: dict = Depends(require_inhaber)):
    """Vergibt die Rechnungsnummer (einmalig; ein zweiter Aufruf liefert dieselbe Nummer)."""
    with tx("system") as cur:
        _gate(cur, user)
        b, _pos, _betrieb, _e, _alt = _bereit(cur, user, bid, True)
    return {"ok": True, "nummer": b["rechnung_nummer"], "datum": b["rechnung_am"].isoformat()}


@kunde.get("/bestellungen/{bid}/rechnung.pdf")
def rechnung_ansehen(bid: str, user: dict = Depends(require_inhaber)):
    with tx("system") as cur:
        _gate(cur, user)
        b, pos, betrieb, e, alt = _bereit(cur, user, bid, False)
    return Response(rechnung_pdf(betrieb, e, b, pos, alt), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="rechnung-{b["rechnung_nummer"]}.pdf"'})


@kunde.post("/bestellungen/{bid}/rechnung-senden")
def rechnung_senden(bid: str, bg: BackgroundTasks, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    rate_limit("shoprechnung:" + str(kid), 60, 600)
    with tx("system") as cur:
        _gate(cur, user)
        b, pos, betrieb, e, alt = _bereit(cur, user, bid, True)
        if b["status"] == "storniert":
            raise HTTPException(409, "Die Bestellung ist storniert. Die Rechnung wird nicht mehr versendet.")
        cur.execute("SELECT email FROM shop_bestellungen WHERE id=%s", (b["id"],))
        empfaenger = cur.fetchone()["email"]      # Zustelladresse: aktuelle Adresse der Bestellung (der Inhalt der Rechnung bleibt der Ausstellungsstand)
        if not EMAIL_RE.match(empfaenger or ""):
            raise HTTPException(409, "Zu dieser Bestellung gibt es keine gültige E-Mail-Adresse.")
        audit(cur, user, "shop_rechnung_gesendet", kid, {"ref": b["ref"], "nummer": b["rechnung_nummer"]})
    bg.add_task(sd.kundenmail, kid, empfaenger, f"Rechnung {b['rechnung_nummer']} zu Ihrer Bestellung {b['ref']} bei {betrieb['firma']}",
                f"Guten Tag {b['name']},\n\nanbei die Rechnung {b['rechnung_nummer']} zu Ihrer Bestellung {b['ref']}.\n\nViele Grüße\n{betrieb['firma']}",
                None, (f"rechnung-{b['rechnung_nummer']}.pdf", rechnung_pdf(betrieb, e, b, pos, alt), "application/pdf"), "bestellung")
    return {"ok": True, "nummer": b["rechnung_nummer"]}


@kunde.post("/bestellungen/{bid}/stornobeleg")
def stornobeleg_erstellen(bid: str, user: dict = Depends(require_inhaber)):
    """Stornobeleg zu einer ausgestellten Rechnung einer stornierten Bestellung (eigene Nummer, einmalig; die Rechnung bleibt unverändert)."""
    kid = user["kunden_id"]
    with tx("system") as cur:
        _gate(cur, user)
        b, pos, betrieb, e, alt = _bereit(cur, user, bid, False)
        if b["status"] != "storniert":
            raise HTTPException(409, "Ein Stornobeleg ist nur für stornierte Bestellungen möglich.")
        cur.execute("SELECT storno_nummer, storno_am FROM shop_bestellungen WHERE id=%s", (b["id"],))
        vorhanden = cur.fetchone()
        if not vorhanden["storno_nummer"]:
            jahr = datetime.now(sd.TZ).year
            cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("shopstorno:" + str(kid),))
            cur.execute("SELECT coalesce(max(storno_nr),0)+1 AS n FROM shop_bestellungen WHERE kunden_id=%s AND storno_nummer LIKE %s", (kid, f"ST-{jahr}-%"))
            nr = cur.fetchone()["n"]
            stand = _stand(e, betrieb, b, pos) | {"altbestand": alt}
            cur.execute("UPDATE shop_bestellungen SET storno_nr=%s, storno_nummer=%s, storno_am=%s, storno_stand=%s::jsonb WHERE id=%s RETURNING storno_nummer, storno_am",
                        (nr, f"ST-{jahr}-{nr:04d}", datetime.now(sd.TZ).date(), json.dumps(stand, default=str), b["id"]))
            vorhanden = cur.fetchone()
            audit(cur, user, "shop_stornobeleg_erstellt", kid, {"ref": b["ref"], "nummer": vorhanden["storno_nummer"], "rechnung": b["rechnung_nummer"]})
    return {"ok": True, "nummer": vorhanden["storno_nummer"], "datum": vorhanden["storno_am"].isoformat()}


@kunde.get("/bestellungen/{bid}/stornobeleg.pdf")
def stornobeleg_ansehen(bid: str, user: dict = Depends(require_inhaber)):
    with tx("system") as cur:
        _gate(cur, user)
        cur.execute("SELECT * FROM shop_bestellungen WHERE id=%s AND kunden_id=%s", (_uuid(bid), user["kunden_id"]))
        b = cur.fetchone()
        if not b or not b["storno_nummer"]:
            raise HTTPException(404, "Zu dieser Bestellung gibt es noch keinen Stornobeleg.")
    st = b["storno_stand"]
    bb, pos, betrieb, e, _ = _aus_stand(b, st)
    pdfb = rechnung_pdf(betrieb, e, bb, pos, bool(st.get("altbestand")), {"nummer": b["storno_nummer"], "datum": b["storno_am"]})
    return Response(pdfb, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="stornobeleg-{b["storno_nummer"]}.pdf"'})
