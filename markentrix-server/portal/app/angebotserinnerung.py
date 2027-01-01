"""Erinnerung an ein Angebot ohne Antwort (an Leads und an bestehende Kunden): Vorschau mit änderbarem Text, Versand per Mail mit PDF.
Von Hand mit Vorschau; eine Automatik (Stufe 1 und 2) gibt es nur, wenn sie in den Einstellungen eingeschaltet ist (Standard aus). Begrenzung: frühestens 3 Tage nach der letzten Mail zum Angebot, höchstens 3 Erinnerungen."""
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from psycopg import errors
from pydantic import BaseModel, Field

from . import belege, config, einstellungen, mailer, mailfreigabe, push, rechtstexte
from .db import tx
from .security import audit, rate_limit, require_admin

router = APIRouter(prefix="/api/admin")
MIN_TAGE = 3
MAX_ERINNERUNGEN = 3
BLOCKIERT = ("gesperrt", "consent_ausstehend", "tot", "verloren")


def _laden(cur, bid):
    try:
        cur.execute("SELECT * FROM belege WHERE id=%s AND art='angebot'", (bid,))
    except errors.InvalidTextRepresentation:
        raise HTTPException(404, "Angebot nicht gefunden.")
    b = cur.fetchone()
    if not b:
        raise HTTPException(404, "Angebot nicht gefunden.")
    return b


def text_bauen(stufe: int, name: str | None, firma: str, nummer: str, gueltig, link: str, absender: str, lead: bool) -> tuple[str, str]:
    """(Betreff, Text) der Erinnerung. Stufe 1 freundliche Nachfrage, 2 Rückfrage zu offenen Fragen, 3 letzte Nachfrage. Endet mit Grußzeile (für Signatur und Logo)."""
    hallo = f"Guten Tag {name}," if name else "Guten Tag,"
    ort = f"Sie können es hier online ansehen und direkt annehmen:\n{link}" if lead else f"Sie finden es auch in Ihrem Kundenportal und können es dort direkt annehmen:\n{link}"
    frist = f"\n\nDas Angebot ist gültig bis zum {gueltig:%d.%m.%Y}." if gueltig else ""
    if stufe <= 1:
        kern = f"vor einigen Tagen haben wir Ihnen unser Angebot {nummer} für {firma} geschickt. Wir wollten kurz nachfragen, ob Sie es schon ansehen konnten. Zur Sicherheit hängen wir es noch einmal an."
        schluss = "Gibt es Fragen oder soll etwas angepasst werden? Antworten Sie einfach auf diese Mail, wir melden uns gern."
        betreff = f"Erinnerung: Ihr Angebot {nummer} von {absender}"
    elif stufe == 2:
        kern = f"wir melden uns noch einmal zu unserem Angebot {nummer} für {firma}. Uns interessiert ehrlich, woran es liegt, dass Sie noch nicht entscheiden konnten. Zum Beispiel:\n- Der Preis oder die Laufzeit passt noch nicht.\n- Der Umfang ist unklar oder es fehlt etwas.\n- Der Zeitpunkt ist gerade ungünstig.\n- Sie vergleichen noch mit einem anderen Angebot.\n- Etwas anderes, das wir wissen sollten."
        schluss = "Eine kurze Antwort auf diese Mail genügt, auch ein Stichwort hilft uns. Wenn Sie möchten, besprechen wir alles in einem kurzen Telefonat."
        betreff = f"Noch Fragen zu Ihrem Angebot {nummer}? Woran liegt es?"
    else:
        kern = f"zu unserem Angebot {nummer} für {firma} haben wir noch nichts von Ihnen gehört. Das ist völlig in Ordnung. Wir wollten nur sicher sein, dass es Sie erreicht hat und nichts offen geblieben ist. Falls etwas gefehlt hat oder nicht gepasst hat, sagen Sie es uns gern ganz offen, das hilft uns, es besser zu machen."
        schluss = "Wir melden uns dazu nicht erneut von uns aus. Wenn Sie es später umsetzen möchten, schreiben Sie uns einfach, wir sind dann gern für Sie da."
        betreff = f"Ihr Angebot {nummer}: kurze Rückmeldung"
    return betreff, f"{hallo}\n\n{kern}\n\n{ort}{frist}\n\n{schluss}\n\nViele Grüße\n{absender}"


def _pruefen(cur, b: dict, user: dict | None = None) -> dict:
    """Empfänger, Stufe und Link; wirft HTTPException(400) mit verständlichem Grund, wenn jetzt keine Erinnerung möglich ist."""
    if user is not None and b["kunden_id"]:
        r = user.get("admin_rechte")
        if r is not None and "finanzen" not in r:
            raise HTTPException(403, "Dafür fehlt dir das Recht „Angebote, Rechnungen & Preise“.")
    if b["status"] != "versendet" or not b["nummer"]:
        raise HTTPException(400, "Eine Erinnerung ist nur für ein gesendetes Angebot möglich, das noch nicht angenommen oder abgelehnt wurde.")
    if b["faellig_am"] and b["faellig_am"] < date.today():
        raise HTTPException(400, f"Das Angebot ist seit {b['faellig_am']:%d.%m.%Y} abgelaufen. Bitte ein neues Angebot senden.")
    if b["erinnerungen"] >= MAX_ERINNERUNGEN:
        raise HTTPException(400, f"Es wurden schon {MAX_ERINNERUNGEN} Erinnerungen gesendet. Mehr sind nicht vorgesehen, bitte persönlich anrufen.")
    letzte = b["erinnert_am"] or b["versendet_am"]
    if letzte:
        tage = (datetime.now(timezone.utc) - letzte).days
        if tage < MIN_TAGE:
            raise HTTPException(400, f"Die letzte Mail zu diesem Angebot ging erst vor {tage} Tag(en) raus. Erinnern geht frühestens nach {MIN_TAGE} Tagen.")
    if b["lead_id"]:
        cur.execute("SELECT * FROM leads WHERE id=%s", (b["lead_id"],))
        l = cur.fetchone()
        if not l:
            raise HTTPException(404, "Lead nicht gefunden.")
        if l.get("abgemeldet"):
            raise HTTPException(400, "Dieser Lead hat sich von Mails abgemeldet.")
        if l["status"] in BLOCKIERT:
            raise HTTPException(400, "Für diesen Lead darf nichts gesendet werden (gesperrt, ohne Einwilligung, verloren oder tot).")
        an, name, firma, lead = (l.get("email") or "").strip(), l.get("ansprechpartner"), l["firma"], True
        token = einstellungen.entschluesseln(b["annahme_token_enc"]) if b.get("annahme_token_enc") else None
        if not token:
            raise HTTPException(400, "Für dieses Angebot gibt es keinen Online-Link mehr. Bitte im Lead „Neuen Link erzeugen“ und erneut senden.")
        from .routes_leadangebot import _link
        link = _link(token)
    else:
        cur.execute("SELECT email, ansprechpartner, firma FROM kunden WHERE id=%s", (b["kunden_id"],))
        k = cur.fetchone()
        an, name, firma, lead = (k["email"] or "").strip(), k["ansprechpartner"], k["firma"], False
        link = f"{config.BASE_URL}/app#belege"
    if not an:
        raise HTTPException(400, "Es ist keine E-Mail-Adresse hinterlegt.")
    return {"an": an, "name": name, "firma": firma, "lead": lead, "link": link, "stufe": b["erinnerungen"] + 1}


def mail_ergebnis(bid, ok: bool, grund: str = "") -> None:
    """Hält fest, ob die letzte Mail zum Angebot rausging. Bei Fehler steht der Grund am Angebot (sichtbar im Admin), bei Erfolg wird er gelöscht.
    Nicht erkannt werden können Mails, die später zurückkommen (Bounce): dafür gibt es keinen Postfach-Abruf."""
    try:
        with tx("admin") as cur:
            if ok:
                cur.execute("UPDATE belege SET mail_fehler=NULL, mail_fehler_am=NULL WHERE id=%s AND mail_fehler IS NOT NULL", (bid,))
            else:
                cur.execute("UPDATE belege SET mail_fehler=%s, mail_fehler_am=now() WHERE id=%s", ((grund or "Unbekannter Fehler")[:300], bid))
    except Exception:
        pass


@router.get("/angebote-erinnerung/{bid}")
def vorschau(bid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        b = _laden(cur, bid)
        try:
            p = _pruefen(cur, b, user)
        except HTTPException as e:
            if e.status_code == 403:
                raise
            return {"moeglich": False, "grund": e.detail, "erinnerungen": b["erinnerungen"], "nummer": b["nummer"]}
        absender = rechtstexte.firma(cur)["name"] or "Markentrix"
    betreff, text = text_bauen(p["stufe"], p["name"], p["firma"], b["nummer"], b["faellig_am"], p["link"], absender, p["lead"])
    return {"moeglich": True, "an": p["an"], "betreff": betreff, "text": text, "stufe": p["stufe"], "erinnerungen": b["erinnerungen"], "nummer": b["nummer"], "firma": p["firma"],
            "hinweis": "Der Link zum Angebot bleibt unverändert gültig." if p["lead"] else ""}


class SendenIn(BaseModel):
    text: str | None = Field(default=None, max_length=6000)
    betreff: str | None = Field(default=None, max_length=200)


def ausfuehren(bid: str, benutzer: dict | None, text: str | None = None, betreff_neu: str | None = None, user: dict | None = None) -> dict:
    """Prüft, baut (oder übernimmt) den Text, sendet mit PDF und hält Zähler, Wiedervorlage und Protokoll fest. Wirft HTTPException(400), wenn nicht möglich.
    benutzer=None heißt automatischer Versand (Job)."""
    with tx("admin") as cur:
        b = _laden(cur, bid)
        p = _pruefen(cur, b, user)
        f = rechtstexte.firma(cur)
        absender = f["name"] or "Markentrix"
        betreff, text_neu = text_bauen(p["stufe"], p["name"], p["firma"], b["nummer"], b["faellig_am"], p["link"], absender, p["lead"])
        if text and text.strip():
            text_neu = text.strip()
            if p["lead"] and p["link"] not in text_neu:
                raise HTTPException(400, "Der Link zum Angebot muss im Text stehen bleiben.")
        if betreff_neu and betreff_neu.strip():
            betreff = betreff_neu.strip()
        pdf, name = belege.beleg_pdf(cur, bid, f) if p["lead"] else belege.beleg_pdf(cur, bid)
    with mailfreigabe.mit_folge({"typ": "angebot_erinnerung", "beleg_id": str(bid), "stufe": p["stufe"], "lead_id": str(b["lead_id"]) if b["lead_id"] else None, "nummer": b["nummer"]}):
        res = mailer.senden(p["an"], betreff, text_neu, (name, pdf, "application/pdf"), kunden_id=b["kunden_id"], lead_id=b["lead_id"],
                            art="erinnerung" if p["stufe"] > 0 else "angebot", automatisch=benutzer is None)
    ok, grund = res
    if not ok and grund.startswith("Nicht gesendet: Obergrenze"):
        return {"gesendet": False, "grund": grund, "stufe": p["stufe"], "an": p["an"]}   # kein Mailfehler: bewusst zurückgehalten
    vorgemerkt = res.vorgemerkt
    if not vorgemerkt:
        mail_ergebnis(bid, ok, grund)
    if ok and vorgemerkt:
        # Wartet nur auf Freigabe: kein Kundenkontakt, Zähler und Wiedervorlage bleiben unverändert (sie ziehen nach, sobald die Mail wirklich rausgeht)
        with tx("admin") as cur:
            if b["lead_id"]:
                cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,%s,%s,%s)",
                            (b["lead_id"], "notiz", f"Angebot {b['nummer']}: Erinnerung {p['stufe']} zur Freigabe vorgemerkt (noch nicht gesendet)", benutzer["email"] if benutzer else "automatisch"))
            audit(cur, benutzer, "angebot_erinnerung_vorgemerkt", b["kunden_id"], {"nummer": b["nummer"], "stufe": p["stufe"], "automatisch": benutzer is None})
    elif ok:
        with tx("admin") as cur:
            cur.execute("UPDATE belege SET erinnerungen = erinnerungen + 1, erinnert_am = now(), geaendert_am = now() WHERE id=%s", (bid,))
            if b["lead_id"]:
                cur.execute("UPDATE leads SET wiedervorlage_am = current_date + 3, letzter_kontakt_am = now() WHERE id=%s", (b["lead_id"],))
                cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,%s,%s,%s)",
                            (b["lead_id"], "mail_gesendet", f"Angebot {b['nummer']}: Erinnerung {p['stufe']} per E-Mail gesendet" + (" (automatisch)" if benutzer is None else ""), benutzer["email"] if benutzer else "automatisch"))
            audit(cur, benutzer, "angebot_erinnert", b["kunden_id"], {"nummer": b["nummer"], "stufe": p["stufe"], "lead": str(b["lead_id"]) if b["lead_id"] else None, "automatisch": benutzer is None})
    return {"gesendet": ok and not vorgemerkt, "vorgemerkt": vorgemerkt, "grund": grund, "stufe": p["stufe"], "an": p["an"]}


@router.post("/angebote-erinnerung/{bid}")
def senden(bid: str, data: SendenIn, user: dict = Depends(require_admin)):
    rate_limit("angebotserinnerung:" + str(user["id"]), 40, 3600)
    return ausfuehren(bid, user, data.text, data.betreff, user)


# ---------------------------------------------------------------- Automatik (Standard aus)
AUTO_MAX_STUFE = 2     # automatisch nur Stufe 1 und 2; die letzte Nachfrage (Stufe 3) schickst du selbst


def auto_aktiv(cur) -> bool:
    return bool((einstellungen.lesen(cur, "angebote") or {}).get("auto_erinnerung"))


class AutoIn(BaseModel):
    auto_erinnerung: bool


@router.get("/einstellungen/angebote")
def auto_lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return {"auto_erinnerung": auto_aktiv(cur), "min_tage": MIN_TAGE, "max_stufe": AUTO_MAX_STUFE}


@router.put("/einstellungen/angebote")
def auto_setzen(data: AutoIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "angebote", {"auto_erinnerung": data.auto_erinnerung})
        audit(cur, user, "einstellung_angebote", None, {"auto_erinnerung": data.auto_erinnerung})
    return {"auto_erinnerung": data.auto_erinnerung}


def auto_lauf(limit: int = 20) -> int:
    """Sendet fällige Erinnerungen (Stufe 1 und 2), wenn die Automatik eingeschaltet ist. Gibt die Anzahl gesendeter Mails zurück."""
    with tx("system") as cur:
        if not auto_aktiv(cur):
            return 0
        cur.execute("""SELECT id FROM belege WHERE art='angebot' AND status='versendet' AND nummer IS NOT NULL AND erinnerungen < %s
                         AND coalesce(erinnert_am, versendet_am) <= now() - make_interval(days => %s)
                         AND (faellig_am IS NULL OR faellig_am >= current_date) ORDER BY coalesce(erinnert_am, versendet_am) LIMIT %s""", (AUTO_MAX_STUFE, MIN_TAGE, limit))
        ids = [str(r["id"]) for r in cur.fetchall()]
    n = 0
    for bid in ids:
        try:
            n += 1 if ausfuehren(bid, None)["gesendet"] else 0
        except HTTPException:
            continue     # z. B. Lead gesperrt oder abgemeldet, keine Adresse: wird übersprungen
    return n


# ---------------------------------------------------------------- Abgelaufene Angebote
class VerlaengernIn(BaseModel):
    tage: int = Field(default=14, ge=7, le=60)


@router.post("/angebote-erinnerung/{bid}/verlaengern")
def verlaengern(bid: str, data: VerlaengernIn, user: dict = Depends(require_admin)):
    """Gültigkeit eines offenen (auch abgelaufenen) Angebots ab heute verlängern. Der Online-Link bleibt gleich. Danach ist wieder eine Erinnerung möglich."""
    with tx("admin") as cur:
        b = _laden(cur, bid)
        if b["kunden_id"]:
            r = user.get("admin_rechte")
            if r is not None and "finanzen" not in r:
                raise HTTPException(403, "Dafür fehlt dir das Recht „Angebote, Rechnungen & Preise“.")
        if b["status"] not in ("gestellt", "versendet") or not b["nummer"]:
            raise HTTPException(400, "Nur ein offenes, gesendetes Angebot kann verlängert werden.")
        neu = date.today().toordinal() + data.tage
        cur.execute("UPDATE belege SET faellig_am=%s, ablauf_gemeldet_am=NULL, erinnerungen=0, erinnert_am=NULL, geaendert_am=now() WHERE id=%s", (date.fromordinal(neu), bid))
        if b["lead_id"]:
            cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,%s,%s,%s)",
                        (b["lead_id"], "notiz", f"Angebot {b['nummer']}: Gültigkeit bis {date.fromordinal(neu):%d.%m.%Y} verlängert", user["email"]))
        audit(cur, user, "angebot_verlaengert", b["kunden_id"], {"nummer": b["nummer"], "bis": str(date.fromordinal(neu))})
    return {"faellig_am": date.fromordinal(neu).isoformat()}


def abgelaufen_melden(limit: int = 50) -> int:
    """Täglich: gesendete Angebote, deren Gültigkeit vorbei ist, einmal melden (Glocke/Push an Admins und den Vertriebler, Aktivität im Lead, Wiedervorlage heute)."""
    n = 0
    with tx("system") as cur:
        cur.execute("""SELECT b.id, b.nummer, b.lead_id, coalesce(k.firma, l.firma) AS firma, l.vertriebspartner_id FROM belege b
                       LEFT JOIN kunden k ON k.id=b.kunden_id LEFT JOIN leads l ON l.id=b.lead_id
                       WHERE b.art='angebot' AND b.status IN ('gestellt','versendet') AND b.nummer IS NOT NULL AND b.faellig_am < current_date
                         AND b.ablauf_gemeldet_am IS NULL ORDER BY b.faellig_am LIMIT %s""", (limit,))
        zeilen = cur.fetchall()
        for z in zeilen:
            cur.execute("UPDATE belege SET ablauf_gemeldet_am=now() WHERE id=%s", (z["id"],))
            if z["lead_id"]:
                cur.execute("UPDATE leads SET wiedervorlage_am=current_date WHERE id=%s", (z["lead_id"],))
                cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,%s,%s,%s)",
                            (z["lead_id"], "notiz", f"Angebot {z['nummer']} ist abgelaufen. Bitte nachfassen oder die Gültigkeit verlängern.", "automatisch"))
            ids = push.admins(cur) + (push.partner(cur, z["vertriebspartner_id"]) if z["vertriebspartner_id"] else [])
            push.senden(ids, "Angebot abgelaufen", f"{z['firma']}: Angebot {z['nummer']}", "/admin#start", "angebotsstatus")
            n += 1
    return n
