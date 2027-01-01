import json
"""Shop: Rechnung, die der Betrieb (Shop-Kunde) selbst erstellt und an seine Käuferin bzw. seinen Käufer schickt.
Standardmäßig aus. Der Betrieb trägt seine Angaben ein (Steuernummer oder USt-IdNr, Kleinunternehmer ja/nein, Steuersatz); Markentrix prüft sie nicht.
Fortlaufende Nummer je Betrieb und Jahr. Die steuerliche und rechtliche Richtigkeit liegt beim Betrieb bzw. seiner Steuerberatung."""
from datetime import datetime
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


def rechnung_pdf(betrieb: dict, e: dict, b: dict, pos: list) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=22 * mm, bottomMargin=20 * mm, title="Rechnung " + b["rechnung_nummer"])
    adr = ", ".join(x for x in [betrieb.get("strasse"), " ".join(y for y in [betrieb.get("plz"), betrieb.get("ort")] if y)] if x)
    steuer = "  ·  ".join(x for x in [f"Steuernummer: {e['re_steuernr']}" if e["re_steuernr"] else "", f"USt-IdNr.: {e['re_ustid']}" if e["re_ustid"] else ""] if x)
    a = b.get("adresse") or {}
    empf = [b["name"]] + ([a.get("strasse") or "", f"{a.get('plz') or ''} {a.get('ort') or ''}".strip()] if a else [])
    zeilen = []
    for p in pos:
        t = p["name"] + (f" – {p['variante_name']}" if p.get("variante_name") else "") + (f" ({p['farbe_name']})" if p.get("farbe_name") else "") + (f", Wunschtext: {p['wunschtext']}" if p.get("wunschtext") else "")
        zeilen.append([t, str(p["menge"]), pdf.euro(p["einzelpreis_cent"]), pdf.euro(p["einzelpreis_cent"] * p["menge"])])
    summen = [("Zwischensumme", pdf.euro(b["zwischensumme_cent"]))]
    if b.get("rabatt_cent"):
        summen.append((f"Rabatt {b['rabatt_code'] or ''}".strip(), pdf.euro(-b["rabatt_cent"])))
    summen.append(("Versand", pdf.euro(b["versand_cent"])))
    gesamt = b["summe_cent"]
    summen.append(("Rechnungsbetrag", pdf.euro(gesamt)))
    teile = [pdf.p(betrieb.get("firma") or "", pdf.H1), pdf.p(adr, pdf.KLEIN), pdf.p(steuer, pdf.KLEIN), Spacer(1, 8 * mm)]
    teile += [pdf.p(x) for x in empf if x] + [Spacer(1, 7 * mm), pdf.p("Rechnung", pdf.H2),
              pdf.p(f"Rechnungsnummer: {b['rechnung_nummer']}"), pdf.p(f"Rechnungsdatum: {pdf.datum(b['rechnung_am'])}"),
              pdf.p(f"Bestellung: {b['ref']} vom {pdf.datum(b['erstellt_am'])}"), pdf.p("Leistungszeitpunkt: Rechnungsdatum, sofern nicht anders vereinbart"), Spacer(1, 5 * mm),
              pdf.tabelle(["Artikel", "Menge", "Einzelpreis", "Summe"], zeilen, rechts_ab=1), Spacer(1, 4 * mm)]
    teile += [pdf.p(f"{k}: {v}", pdf.TXT) for k, v in summen]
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
        stand = {"betrieb": dict(cur.fetchone()), "einstellungen": {k: v for k, v in e.items() if k.startswith("re_")}}   # E07: Inhalt zum Ausstellungszeitpunkt
        cur.execute("UPDATE shop_bestellungen SET rechnung_nr=%s, rechnung_nummer=%s, rechnung_am=%s, rechnung_stand=%s::jsonb WHERE id=%s RETURNING *",
                    (nr, f"{e['re_praefix']}-{jahr}-{nr:04d}", datetime.now(sd.TZ).date(), json.dumps(stand), b["id"]))
        b = cur.fetchone()
        audit(cur, user, "shop_rechnung_erstellt", kid, {"ref": b["ref"], "nummer": b["rechnung_nummer"]})
    cur.execute("SELECT name, variante_name, farbe_name, wunschtext, menge, einzelpreis_cent FROM shop_positionen WHERE bestellung_id=%s ORDER BY name", (b["id"],))
    pos = cur.fetchall()
    st = b.get("rechnung_stand")
    if st:      # ausgestellte Rechnung: gespeicherter Stand, spätere Änderungen an Betrieb oder Einstellungen wirken nicht zurück
        return b, pos, dict(st["betrieb"]), {**e, **st["einstellungen"]}
    cur.execute("SELECT firma, strasse, plz, ort FROM kunden WHERE id=%s", (kid,))
    return b, pos, cur.fetchone(), e


@kunde.post("/bestellungen/{bid}/rechnung")
def rechnung_erstellen(bid: str, user: dict = Depends(require_inhaber)):
    """Vergibt die Rechnungsnummer (einmalig; ein zweiter Aufruf liefert dieselbe Nummer)."""
    with tx("system") as cur:
        _gate(cur, user)
        b, _pos, _betrieb, _e = _bereit(cur, user, bid, True)
    return {"ok": True, "nummer": b["rechnung_nummer"], "datum": b["rechnung_am"].isoformat()}


@kunde.get("/bestellungen/{bid}/rechnung.pdf")
def rechnung_ansehen(bid: str, user: dict = Depends(require_inhaber)):
    with tx("system") as cur:
        _gate(cur, user)
        b, pos, betrieb, e = _bereit(cur, user, bid, False)
    return Response(rechnung_pdf(betrieb, e, b, pos), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="rechnung-{b["rechnung_nummer"]}.pdf"'})


@kunde.post("/bestellungen/{bid}/rechnung-senden")
def rechnung_senden(bid: str, bg: BackgroundTasks, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    rate_limit("shoprechnung:" + str(kid), 60, 600)
    with tx("system") as cur:
        _gate(cur, user)
        b, pos, betrieb, e = _bereit(cur, user, bid, True)
        if b["status"] == "storniert":
            raise HTTPException(409, "Die Bestellung ist storniert. Die Rechnung wird nicht mehr versendet.")
        if not EMAIL_RE.match(b["email"] or ""):
            raise HTTPException(409, "Zu dieser Bestellung gibt es keine gültige E-Mail-Adresse.")
        audit(cur, user, "shop_rechnung_gesendet", kid, {"ref": b["ref"], "nummer": b["rechnung_nummer"]})
    bg.add_task(sd.kundenmail, kid, b["email"], f"Rechnung {b['rechnung_nummer']} zu Ihrer Bestellung {b['ref']} bei {betrieb['firma']}",
                f"Guten Tag {b['name']},\n\nanbei die Rechnung {b['rechnung_nummer']} zu Ihrer Bestellung {b['ref']}.\n\nViele Grüße\n{betrieb['firma']}",
                None, (f"rechnung-{b['rechnung_nummer']}.pdf", rechnung_pdf(betrieb, e, b, pos), "application/pdf"), "bestellung")
    return {"ok": True, "nummer": b["rechnung_nummer"]}
