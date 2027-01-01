"""Shop: Zahlungsbestätigung (Quittung) für bezahlte Bestellungen, ausgestellt im Namen des Shop-Betreibers (Kunde).
PDF zum Ansehen und Versand per Mail an die Käuferin bzw. den Käufer. Es ist keine Rechnung mit Umsatzsteuerausweis."""
from io import BytesIO

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import Response
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Spacer

from . import pdf
from . import sitedienste as sd
from .db import tx
from .routes_shop import _gate, _uuid
from .security import EMAIL_RE, audit, rate_limit, require_inhaber

kunde = APIRouter(prefix="/api/kunde/shop")
BEZAHLT = ("bezahlt", "im_druck", "versendet", "abholbereit", "abgeholt")


def quittung_pdf(betrieb: dict, b: dict, pos: list) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=22 * mm, bottomMargin=20 * mm, title="Quittung " + b["ref"])
    adr = ", ".join(x for x in [betrieb.get("strasse"), " ".join(y for y in [betrieb.get("plz"), betrieb.get("ort")] if y)] if x)
    zeilen = [[p["name"] + (f" ({p['farbe_name']})" if p.get("farbe_name") else "") + (f", Wunschtext: {p['wunschtext']}" if p.get("wunschtext") else ""), str(p["menge"]), pdf.euro(p["einzelpreis_cent"]), pdf.euro(p["einzelpreis_cent"] * p["menge"])] for p in pos]
    summen = [["Zwischensumme", pdf.euro(b["zwischensumme_cent"])]]
    if b.get("rabatt_cent"):
        summen.append([f"Rabatt {b['rabatt_code'] or ''}".strip(), pdf.euro(-b["rabatt_cent"])])
    if b["versand_cent"]:
        summen.append(["Versand", pdf.euro(b["versand_cent"])])
    if b["gutschein_cent"]:
        summen.append([f"Gutschein {b['gutschein_code'] or ''}".strip(), pdf.euro(-b["gutschein_cent"])])
    zu_zahlen = max(0, b["summe_cent"] - b["gutschein_cent"])
    teile = [pdf.p(betrieb.get("firma") or "", pdf.H1), pdf.p(adr, pdf.KLEIN), Spacer(1, 8 * mm),
             pdf.p("Zahlungsbestätigung (Quittung)", pdf.H2), Spacer(1, 3 * mm),
             pdf.p(f"Bestellung: {b['ref']}"), pdf.p(f"Erhalten von: {b['name']}"),
             pdf.p(f"Zahlungseingang: {pdf.datum(b['bezahlt_am'])}" if b.get("bezahlt_am") else "Zahlung: bei Abholung"), Spacer(1, 5 * mm),
             pdf.tabelle(["Artikel", "Menge", "Einzelpreis", "Summe"], zeilen, rechts_ab=1), Spacer(1, 4 * mm)]
    teile += [pdf.p(f"{k}: {v}", pdf.TXT) for k, v in summen]
    teile += [pdf.p(f"Gezahlter Betrag: {pdf.euro(zu_zahlen)}", pdf.H2), Spacer(1, 6 * mm),
              pdf.p("Wir bestätigen den Erhalt der Zahlung. Dies ist eine Zahlungsbestätigung und keine Rechnung mit Umsatzsteuerausweis.", pdf.KLEIN)]
    doc.build(teile)
    return buf.getvalue()


def _daten(user: dict, bid: str):
    with tx("system") as cur:
        _gate(cur, user)
        cur.execute("SELECT * FROM shop_bestellungen WHERE id=%s AND kunden_id=%s", (_uuid(bid), user["kunden_id"]))
        b = cur.fetchone()
        if not b:
            raise HTTPException(404, "Bestellung nicht gefunden.")
        if b["status"] not in BEZAHLT:
            raise HTTPException(409, "Eine Quittung gibt es erst, wenn die Bestellung als bezahlt vermerkt ist.")
        # E08: Erfüllungsstatus (im Druck, versendet, abholbereit …) ist kein Zahlungsnachweis. Nötig ist ein vermerkter Zahlungseingang,
        # eine vollständig gedeckte Summe (Gutschein) oder bei Zahlung bei Abholung der Status „abgeholt“.
        if not (b["bezahlt_am"] or b["summe_cent"] - b["gutschein_cent"] <= 0 or (b["zahlungsart"] == "abholung" and b["status"] == "abgeholt")):
            raise HTTPException(409, "Für diese Bestellung ist noch kein Zahlungseingang vermerkt. Bitte zuerst den Status „Bezahlt“ setzen.")
        cur.execute("SELECT name, farbe_name, wunschtext, menge, einzelpreis_cent FROM shop_positionen WHERE bestellung_id=%s ORDER BY name", (b["id"],))
        pos = cur.fetchall()
        cur.execute("SELECT firma, strasse, plz, ort FROM kunden WHERE id=%s", (user["kunden_id"],))
        return b, pos, cur.fetchone()


@kunde.get("/bestellungen/{bid}/quittung.pdf")
def quittung_ansehen(bid: str, user: dict = Depends(require_inhaber)):
    b, pos, betrieb = _daten(user, bid)
    return Response(quittung_pdf(betrieb, b, pos), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="quittung-{b["ref"]}.pdf"'})


@kunde.post("/bestellungen/{bid}/quittung-senden")
def quittung_senden(bid: str, bg: BackgroundTasks, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    rate_limit("shopquitt:" + str(kid), 60, 600)
    b, pos, betrieb = _daten(user, bid)
    if not EMAIL_RE.match(b["email"] or ""):
        raise HTTPException(409, "Zu dieser Bestellung gibt es keine gültige E-Mail-Adresse.")
    pdfb = quittung_pdf(betrieb, b, pos)
    with tx("system") as cur:
        audit(cur, user, "shop_quittung_gesendet", kid, {"ref": b["ref"]})
    bg.add_task(sd.kundenmail, kid, b["email"], f"Quittung zu Ihrer Bestellung {b['ref']} bei {betrieb['firma']}",
                f"Guten Tag {b['name']},\n\nanbei die Zahlungsbestätigung zu Ihrer Bestellung {b['ref']}.\n\nViele Grüße\n{betrieb['firma']}",
                None, (f"quittung-{b['ref']}.pdf", pdfb, "application/pdf"), "bestellung")
    return {"ok": True}
