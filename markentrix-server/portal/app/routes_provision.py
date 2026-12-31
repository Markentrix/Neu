"""Provisionen: Verlängerungsbonus, Rückbuchung, Abrechnung (PDF) und Kosten pro Kunde."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from psycopg import errors
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from . import pdf, rechtstexte
from .db import tx
from .security import audit, require_admin, require_vertrieb

router = APIRouter(prefix="/api/admin")
vertrieb_router = APIRouter(prefix="/api/vertrieb")


class VerlaengerungIn(BaseModel):
    buchung_id: str
    monat: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    notiz: str | None = Field(default=None, max_length=300)


@router.post("/vertrieb/provisionen/verlaengerung")
def verlaengerung_erfassen(data: VerlaengerungIn, user: dict = Depends(require_admin)):
    """Verlängerungsbonus einmalig: Prozent der Regel x monatliche Basis x Mindestlaufzeit (Monate) der Buchung."""
    monat = data.monat + "-01"
    try:
        with tx("admin") as cur:
            cur.execute("""SELECT b.id, b.kunden_id, b.monatlich_cent - b.rabatt_cent AS basis, 12 AS laufzeit,
                                  k.vertriebspartner_id, k.referenzkunde
                           FROM buchungen b JOIN kunden k ON k.id=b.kunden_id WHERE b.id=%s""", (data.buchung_id,))
            b = cur.fetchone()
            if not b:
                raise HTTPException(404, "Buchung nicht gefunden.")
            if not b["vertriebspartner_id"] or b["referenzkunde"]:
                raise HTTPException(400, "Dieser Kunde hat keinen Vertriebler oder ist ein Referenzkunde.")
            cur.execute("SELECT id, prozent FROM provisionsregeln WHERE art='verlaengerung' AND status='freigegeben' ORDER BY id DESC LIMIT 1")
            r = cur.fetchone()
            if not r:
                raise HTTPException(400, "Es gibt noch keine freigegebene Verlängerungsregel. Bitte unter Preise & Konditionen freigeben.")
            monate = int(b["laufzeit"] or 12)
            betrag = round(int(b["basis"]) * float(r["prozent"]) / 100 * monate)
            cur.execute("""INSERT INTO provisionen (vertriebspartner_id, kunden_id, buchung_id, regel_id, monat, vertragsmonat, basis_cent, prozent, betrag_cent, art, notiz)
                           VALUES (%s,%s,%s,%s,%s,0,%s,%s,%s,'verlaengerung',%s) ON CONFLICT DO NOTHING RETURNING id""",
                        (b["vertriebspartner_id"], b["kunden_id"], b["id"], r["id"], monat, int(b["basis"]) * monate, r["prozent"], betrag, data.notiz))
            neu = cur.fetchone()
            if not neu:
                raise HTTPException(409, "Für diesen Monat ist die Verlängerung bereits erfasst.")
            audit(cur, user, "provision_verlaengerung", b["kunden_id"], {"betrag_cent": betrag})
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Buchung nicht gefunden.")
    return {"ok": True, "betrag_cent": betrag}


class RueckIn(BaseModel):
    monat: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    notiz: str | None = Field(default=None, max_length=300)


@router.post("/vertrieb/provisionen/{rid}/rueckbuchung")
def rueckbuchung(rid: str, data: RueckIn, user: dict = Depends(require_admin)):
    """Bereits ausgezahlte Provision (z. B. nach Zahlungsausfall) als negative Zeile im angegebenen Monat verrechnen."""
    monat = data.monat + "-01"
    try:
        with tx("admin") as cur:
            cur.execute("SELECT * FROM provisionen WHERE id=%s FOR UPDATE", (rid,))     # Zeile sperren: parallele Aufrufe laufen nacheinander
            o = cur.fetchone()
            if not o:
                raise HTTPException(404, "Provision nicht gefunden.")
            if o["status"] != "ausgezahlt" or o["art"] == "rueckbuchung":
                raise HTTPException(400, "Zurückgebucht werden kann nur eine bereits ausgezahlte Provision. Andere bitte einfach stornieren.")
            cur.execute("SELECT coalesce(sum(abs(betrag_cent)),0) AS n FROM provisionen WHERE ursprung_id=%s AND art='rueckbuchung'", (rid,))
            if cur.fetchone()["n"] + abs(o["betrag_cent"]) > abs(o["betrag_cent"]):
                raise HTTPException(409, "Diese Provision wurde schon zurückgebucht. Mehr als der ursprüngliche Betrag kann nicht abgezogen werden.")
            cur.execute("""INSERT INTO provisionen (vertriebspartner_id, kunden_id, buchung_id, regel_id, monat, vertragsmonat, basis_cent, prozent, betrag_cent, art, ursprung_id, notiz)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'rueckbuchung',%s,%s) ON CONFLICT DO NOTHING RETURNING id""",
                        (o["vertriebspartner_id"], o["kunden_id"], o["buchung_id"], o["regel_id"], monat, o["vertragsmonat"], o["basis_cent"], o["prozent"],
                         -abs(o["betrag_cent"]), o["id"], data.notiz))
            if not cur.fetchone():
                raise HTTPException(409, "Zu dieser Buchung gibt es in diesem Monat schon eine Rückbuchung.")
            audit(cur, user, "provision_rueckbuchung", o["kunden_id"], {"id": rid})
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Provision nicht gefunden.")
    except errors.CheckViolation:     # Datenbank-Schutz (Trigger) als letzte Sicherung
        raise HTTPException(409, "Diese Provision wurde schon zurückgebucht. Mehr als der ursprüngliche Betrag kann nicht abgezogen werden.")
    return {"ok": True}


def _monat(text: str) -> date:
    try:
        return date.fromisoformat(text + "-01")
    except ValueError:
        raise HTTPException(400, "Monat bitte als JJJJ-MM angeben.")


def _positionen(cur, pid: str, monat: date) -> list:
    """Aktuelle (nicht stornierte) Provisionspositionen eines Monats, als einfache JSON-taugliche Zeilen."""
    cur.execute("""SELECT pr.art, pr.vertragsmonat, pr.basis_cent, pr.prozent, pr.betrag_cent, k.kundennummer, k.firma
                   FROM provisionen pr JOIN kunden k ON k.id=pr.kunden_id
                   WHERE pr.vertriebspartner_id=%s AND pr.monat=%s AND pr.status<>'storniert' ORDER BY k.kundennummer, pr.art, pr.vertragsmonat, pr.id""", (pid, monat))
    return [{"art": z["art"], "vertragsmonat": z["vertragsmonat"], "basis_cent": int(z["basis_cent"]), "prozent": float(z["prozent"]),
             "betrag_cent": int(z["betrag_cent"]), "kundennummer": z["kundennummer"], "firma": z["firma"]} for z in cur.fetchall()]


def _abrechnung(cur, pid: str, monat: date, stand: list | None = None) -> bytes:
    """PDF der Abrechnung. Mit `stand` (bei der Freigabe gespeicherte Positionen) wird genau dieser Stand gedruckt, sonst der aktuelle."""
    cur.execute("SELECT name, firma, email FROM vertriebspartner WHERE id=%s", (pid,))
    v = cur.fetchone()
    if not v:
        raise HTTPException(404, "Vertriebler nicht gefunden.")
    zeilen = stand if stand is not None else _positionen(cur, pid, monat)
    art_text = {"laufend": "Laufende Provision", "verlaengerung": "Verlängerungsbonus", "rueckbuchung": "Rückbuchung"}
    summe = sum(int(z["betrag_cent"]) for z in zeilen)
    f = rechtstexte.firma_system()
    kopf = ["Kunde", "Art", "Basis", "%", "Betrag"]
    daten = [[f"{z['kundennummer']} {z['firma']}", art_text.get(z["art"], z["art"]) + (f" (Monat {z['vertragsmonat']})" if z["art"] == "laufend" else ""),
              pdf.euro(z["basis_cent"]), f"{float(z['prozent']):g}", pdf.euro(z["betrag_cent"])] for z in zeilen]
    inhalt = [pdf.p(f"Provisionsabrechnung {pdf.monat_name(monat)}", pdf.H1), pdf.Spacer(1, 6),
              pdf.p(f"Für: {v['name']}" + (f", {v['firma']}" if v.get("firma") else "")), pdf.Spacer(1, 10)]
    if zeilen:
        inhalt.append(pdf.tabelle(kopf, daten, rechts_ab=2, summe=["Summe", "", "", "", pdf.euro(summe)]))
    else:
        inhalt.append(pdf.p("Für diesen Monat gibt es keine Provisionen."))
    inhalt += [pdf.Spacer(1, 12), pdf.p("Dies ist eine Provisionsabrechnung, keine Rechnung im steuerlichen Sinn. "
               "Bitte stellen Sie, falls Sie umsatzsteuerpflichtig sind, selbst eine Rechnung oder Gutschrift nach den gesetzlichen Vorgaben aus. "
               "Rückbuchungen werden mit dem Betrag des Monats verrechnet.", pdf.KLEIN)]
    return pdf.dokument(f"Provisionsabrechnung {monat:%Y-%m}", f"Provisionsabrechnung {monat:%Y-%m}", inhalt, f)


def _pdf(daten, name):
    return Response(daten, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"'})


@router.get("/vertrieb/{pid}/abrechnung/{monat}")
def abrechnung_admin(pid: str, monat: str, user: dict = Depends(require_admin)):
    m = _monat(monat)
    try:
        with tx("admin") as cur:
            return _pdf(_abrechnung(cur, pid, m), f"Provisionsabrechnung-{monat}.pdf")
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Nicht gefunden.")


def _summe(cur, pid: str, m: date) -> int:
    cur.execute("SELECT coalesce(sum(betrag_cent),0)::int AS s FROM provisionen WHERE vertriebspartner_id=%s AND monat=%s AND status<>'storniert'", (pid, m))
    return cur.fetchone()["s"]


@router.get("/vertrieb/{pid}/abrechnungen")
def abrechnungen_admin(pid: str, user: dict = Depends(require_admin)):
    """Alle Monate mit Provisionen und ob sie dem Vertriebler freigegeben sind."""
    try:
        with tx("admin") as cur:
            cur.execute("""SELECT pr.monat, coalesce(sum(pr.betrag_cent) FILTER (WHERE pr.status<>'storniert'),0)::int AS summe, count(*)::int AS posten,
                                  f.freigegeben_am, f.freigegeben_von, f.summe_cent AS freigegeben_summe, f.stand AS freigegeben_stand, f.version, (f.freigegeben_am IS NOT NULL AND f.stand IS NULL) AS ohne_stand
                           FROM provisionen pr LEFT JOIN abrechnung_freigaben f ON f.vertriebspartner_id=pr.vertriebspartner_id AND f.monat=pr.monat
                           WHERE pr.vertriebspartner_id=%s GROUP BY pr.monat, f.freigegeben_am, f.freigegeben_von, f.summe_cent, f.stand, f.version ORDER BY pr.monat DESC""", (pid,))
            rows = cur.fetchall()
            for r in rows:
                if r["freigegeben_am"] and r.get("freigegeben_stand") is not None:
                    r["geaendert"] = r["freigegeben_stand"] != _positionen(cur, pid, r["monat"])    # auch andere Zusammensetzung bei gleicher Summe
                else:       # kein Stand festgehalten: ob sich etwas geändert hat, ist nicht feststellbar (nur die Summe lässt sich vergleichen)
                    r["geaendert"] = bool(r["freigegeben_am"]) and r["freigegeben_summe"] != r["summe"]
                r.pop("freigegeben_stand", None)
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Nicht gefunden.")
    return rows


@router.post("/vertrieb/{pid}/abrechnung/{monat}/freigabe")
def abrechnung_freigeben(pid: str, monat: str, user: dict = Depends(require_admin)):
    """Gibt den Monat frei. Merkt sich die Summe: ändert sich danach etwas, zeigt die Liste „geändert“ und der Admin gibt erneut frei."""
    m = _monat(monat)
    try:
        with tx("admin") as cur:
            cur.execute("SELECT 1 FROM vertriebspartner WHERE id=%s", (pid,))
            if not cur.fetchone():
                raise HTTPException(404, "Vertriebler nicht gefunden.")
            s = _summe(cur, pid, m)
            cur.execute("SELECT count(*)::int AS n FROM provisionen WHERE vertriebspartner_id=%s AND monat=%s", (pid, m))
            if not cur.fetchone()["n"]:
                raise HTTPException(400, "Für diesen Monat gibt es keine Provisionen.")
            stand = _positionen(cur, pid, m)
            cur.execute("""INSERT INTO abrechnung_freigaben (vertriebspartner_id, monat, summe_cent, freigegeben_von, stand) VALUES (%s,%s,%s,%s,%s)
                           ON CONFLICT (vertriebspartner_id, monat) DO UPDATE SET summe_cent=EXCLUDED.summe_cent, freigegeben_am=now(),
                               freigegeben_von=EXCLUDED.freigegeben_von, stand=EXCLUDED.stand, version=abrechnung_freigaben.version+1
                           RETURNING version""", (pid, m, s, user["email"], Jsonb(stand)))
            version = cur.fetchone()["version"]
            audit(cur, user, "abrechnung_freigegeben", None, {"vertriebspartner": pid, "monat": monat, "summe_cent": s, "version": version, "posten": len(stand)})
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Nicht gefunden.")
    return {"ok": True, "summe_cent": s}


@router.delete("/vertrieb/{pid}/abrechnung/{monat}/freigabe")
def abrechnung_zurueckziehen(pid: str, monat: str, user: dict = Depends(require_admin)):
    m = _monat(monat)
    try:
        with tx("admin") as cur:
            cur.execute("DELETE FROM abrechnung_freigaben WHERE vertriebspartner_id=%s AND monat=%s RETURNING 1", (pid, m))
            if not cur.fetchone():
                raise HTTPException(404, "Keine Freigabe vorhanden.")
            audit(cur, user, "abrechnung_zurueckgezogen", None, {"vertriebspartner": pid, "monat": monat})
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Nicht gefunden.")
    return {"ok": True}


@vertrieb_router.get("/abrechnungen")
def abrechnungen_vertrieb(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        cur.execute("SELECT monat, summe_cent, freigegeben_am, (stand IS NULL) AS ohne_stand FROM abrechnung_freigaben WHERE vertriebspartner_id=%s ORDER BY monat DESC", (user["vertriebspartner_id"],))
        return cur.fetchall()


@vertrieb_router.get("/abrechnung/{monat}")
def abrechnung_vertrieb(monat: str, user: dict = Depends(require_vertrieb)):
    m = _monat(monat)
    with tx("system") as cur:
        cur.execute("SELECT stand FROM abrechnung_freigaben WHERE vertriebspartner_id=%s AND monat=%s", (user["vertriebspartner_id"], m))
        f = cur.fetchone()
        if not f:
            raise HTTPException(403, "Diese Abrechnung ist noch nicht freigegeben.")
        # Der Vertriebler bekommt immer den freigegebenen Stand, nie nachträglich geänderte Positionen.
        if f["stand"] is None:       # N13: alte Freigabe ohne festgehaltenen Stand: nichts rekonstruieren, Neufreigabe abwarten
            raise HTTPException(409, "Für diese Freigabe wurde der damalige Stand nicht festgehalten. Markentrix gibt die Abrechnung neu frei; danach steht die PDF hier bereit.")
        return _pdf(_abrechnung(cur, user["vertriebspartner_id"], m, f["stand"]), f"Provisionsabrechnung-{monat}.pdf")


# ---------------------------------------------------------------- Kosten pro Kunde
@router.get("/kunden/{kid}/kosten")
def kosten(kid: str, user: dict = Depends(require_admin)):
    try:
        with tx("admin") as cur:
            cur.execute("""SELECT date_trunc('month', zeit)::date AS monat, round(coalesce(sum(kosten_cent),0))::bigint AS kosten_cent,
                                  coalesce(sum(menge),0)::bigint AS tokens
                           FROM kosten_log WHERE kunden_id=%s GROUP BY 1 ORDER BY 1 DESC LIMIT 12""", (kid,))
            monate = cur.fetchall()
            cur.execute("""SELECT date_trunc('month', zeit)::date AS monat, dienst, round(coalesce(sum(kosten_cent),0))::bigint AS kosten_cent
                           FROM kosten_log WHERE kunden_id=%s GROUP BY 1,2 ORDER BY 1 DESC, 2 LIMIT 60""", (kid,))
            dienste = cur.fetchall()
            cur.execute("SELECT coalesce(sum(monatlich_cent - rabatt_cent),0) AS umsatz FROM buchungen WHERE kunden_id=%s AND status='aktiv'", (kid,))
            umsatz = int(cur.fetchone()["umsatz"])
            cur.execute("SELECT coalesce(sum(preis_jahr_cent),0) AS s FROM domains WHERE kunden_id=%s AND status='aktiv' AND inhaber='markentrix'", (kid,))
            domains_jahr = int(cur.fetchone()["s"])
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Kunde nicht gefunden.")
    return {"monate": monate, "dienste": dienste, "umsatz_monat_cent": umsatz, "domains_jahr_cent": domains_jahr}


class KostenIn(BaseModel):
    dienst: str = Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9_ äöüÄÖÜß.-]+$")
    betrag_eur: float = Field(gt=0, le=100000)
    notiz: str = Field(default="", max_length=200)
    datum: date | None = None


@router.post("/kunden/{kid}/kosten")
def kosten_erfassen(kid: str, data: KostenIn, user: dict = Depends(require_admin)):
    """Kosten von Hand eintragen (z. B. Telefonie, Domain, Werbebudget), damit die Marge pro Kunde stimmt."""
    dienst = data.dienst.strip().lower().replace(" ", "_")
    try:
        with tx("admin") as cur:
            cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
            if not cur.fetchone():
                raise HTTPException(404, "Kunde nicht gefunden.")
            cur.execute("INSERT INTO kosten_log (zeit, kunden_id, dienst, einheit, menge, kosten_cent) VALUES (COALESCE(%s::date, now()::date)::timestamptz + interval '12 hours', %s, %s, 'manuell', 0, %s)",
                        (data.datum, kid, dienst, round(data.betrag_eur * 100, 2)))
            audit(cur, user, "kosten_erfasst", kid, {"dienst": dienst, "betrag_eur": data.betrag_eur, "notiz": data.notiz})
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Kunde nicht gefunden.")
    return {"ok": True}
