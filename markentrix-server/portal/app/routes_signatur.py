"""Digitale Unterschrift per Link: Admin legt an und verfolgt, der Empfänger unterschreibt auf einer öffentlichen Seite. Standard: aus."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from psycopg import errors
from pydantic import BaseModel, Field

from . import config, einstellungen, loginlog, mailer, rechtstexte, signatur
from .db import tx
from .routes_zusammenarbeit import admin_empfaenger
from .security import audit, client_ip, rate_limit, require_admin

router = APIRouter(prefix="/api/admin")
oeffentlich = APIRouter(prefix="/api/signatur")
OFFEN = ("gesendet", "geoeffnet")
LISTE = "id, art, ref_id, kunden_id, partner_id, empfaenger_name, empfaenger_email, status, gegenzeichnung, gesendet_am, gesendet_von, laeuft_ab_am, geoeffnet_am, unterschrieben_am, unterschrift_name, gegengezeichnet_am, gegengezeichnet_von, erinnerungen, dokument_hash, fertig_hash"


def _404():
    return HTTPException(404, "Nicht gefunden.")


class EinstIn(BaseModel):
    aktiv: bool = False
    gegenzeichnung_standard: bool = False


@router.get("/einstellungen/signatur")
def einst_lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        e = einstellungen.lesen(cur, "signatur")
    return {"aktiv": bool(e.get("aktiv")), "gegenzeichnung_standard": bool(e.get("gegenzeichnung_standard"))}


@router.put("/einstellungen/signatur")
def einst_speichern(d: EinstIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "signatur", d.model_dump())
        audit(cur, user, "signatur_einstellungen", None, d.model_dump())
    return d.model_dump()


def _link(token: str) -> str:
    return f"{config.BASE_URL}/signatur?t={token}"


class AnlegenIn(BaseModel):
    art: str
    ref_id: str
    an: str = Field(default="", max_length=200)
    gegenzeichnung: bool | None = None
    gueltig_tage: int = Field(default=signatur.GUELTIG_TAGE, ge=1, le=60)


def _dokument(cur, art: str, ref_id: str) -> tuple[bytes, str | None, str | None, str | None, str | None, str | None]:
    """(PDF, Empfänger-Mail, Name, kunden_id, partner_id, Ergebnis-Hinweis). Prüft, ob der Vertrag versandbereit ist."""
    from . import routes_avv, routes_vertraege
    if art == "avv":
        routes_avv._vollstaendig(cur, ref_id)
        daten, k = routes_avv._pdf(cur, ref_id)
        cur.execute("SELECT kunden_id, unterschrieben_am FROM avv WHERE id=%s", (ref_id,))
        a = cur.fetchone()
        if a["unterschrieben_am"]:
            raise HTTPException(409, "Dieser AVV ist schon unterschrieben abgelegt.")
        return daten, (k.get("email") or "").strip(), k.get("ansprechpartner"), str(a["kunden_id"]), None, None
    z = routes_vertraege._holen(cur, ref_id)
    if z["art"] != "handelsvertreter":
        raise HTTPException(400, "Per Link unterschreiben lassen sich AVV und Handelsvertretervertrag. Den Referenzvertrag bestätigt der Kunde im Portal.")
    if z["unterschrieben_am"]:
        raise HTTPException(409, "Dieser Vertrag ist schon unterschrieben abgelegt.")
    if (z["daten"] or {}).get("beauftragung") not in ("haupt", "neben"):
        raise HTTPException(400, "Bitte zuerst im Vertrag eintragen, ob der Vertriebspartner im Haupt- oder Nebenberuf tätig ist.")
    pdf, _n, mail, anrede = routes_vertraege._pdf(cur, z)
    return pdf, mail, anrede, None, str(z["partner_id"]), None


@router.post("/signaturen")
def anlegen(d: AnlegenIn, user: dict = Depends(require_admin)):
    if d.art not in signatur.ART_TITEL:
        raise HTTPException(422, "Unbekannte Vertragsart.")
    try:
        with tx("admin") as cur:
            e = einstellungen.lesen(cur, "signatur")
            if not e.get("aktiv"):
                raise HTTPException(409, "Die digitale Unterschrift ist noch nicht eingeschaltet (Einstellungen → Digitale Unterschrift).")
            cur.execute("SELECT 1 FROM signaturen WHERE ref_id=%s AND status = ANY(%s)", (d.ref_id, list(OFFEN) + ["unterschrieben"]))
            if cur.fetchone():
                raise HTTPException(409, "Für diesen Vertrag läuft schon eine Unterschrift. Bitte erst widerrufen oder abwarten.")
            pdf, mail, name, kid, pid, _ = _dokument(cur, d.art, d.ref_id)
            an = (d.an or mail or "").strip()
            if "@" not in an:
                raise HTTPException(400, "Keine gültige E-Mail-Adresse hinterlegt. Bitte eine Adresse angeben.")
            token, th = signatur.neues_token()
            gegen = bool(e.get("gegenzeichnung_standard")) if d.gegenzeichnung is None else d.gegenzeichnung
            cur.execute("""INSERT INTO signaturen (art, ref_id, kunden_id, partner_id, token_hash, empfaenger_name, empfaenger_email, dokument, dokument_hash, gegenzeichnung, gesendet_von, laeuft_ab_am)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, now() + make_interval(days => %s)) RETURNING id, laeuft_ab_am""",
                        (d.art, d.ref_id, kid, pid, th, name, an, pdf, signatur.sha(pdf), gegen, user["email"], d.gueltig_tage))
            s = cur.fetchone()
            audit(cur, user, "signatur_angelegt", kid, {"art": d.art, "an": an})
    except errors.InvalidTextRepresentation:
        raise _404()
    hallo = f"Hallo {name}," if name else "Hallo,"
    text = (f"{hallo}\n\nbitte lesen Sie den Vertrag „{signatur.ART_TITEL[d.art]}“ und unterschreiben Sie ihn online. Das dauert etwa eine Minute und braucht kein Konto:\n\n{_link(token)}\n\n"
            f"Zur Sicherheit schicken wir Ihnen auf der Seite einen Einmalcode an diese Adresse. Der Link ist bis {signatur.lokal(s['laeuft_ab_am'])} gültig. "
            "Sie erhalten danach Ihre Kopie mit Signaturprotokoll als PDF. Wenn Sie lieber auf Papier unterschreiben möchten, antworten Sie einfach auf diese Mail." + mailer.SIGNATUR)
    ok, grund = mailer.senden(an, f"Bitte unterschreiben: {signatur.ART_TITEL[d.art]}", text, kunden_id=kid, art="vertrag")
    if not ok:
        with tx("admin") as cur:
            cur.execute("UPDATE signaturen SET status='widerrufen' WHERE id=%s", (s["id"],))
        raise HTTPException(502, "Die Mail konnte nicht gesendet werden: " + (grund or "unbekannt"))
    return {"ok": True, "id": s["id"]}


def _lesen(spalte: str, oid: str):
    try:
        with tx("admin") as cur:
            cur.execute(f"SELECT {LISTE} FROM signaturen WHERE {spalte}=%s ORDER BY gesendet_am DESC LIMIT 30", (oid,))
            return cur.fetchall()
    except errors.InvalidTextRepresentation:
        raise _404()


@router.get("/kunden/{kid}/signaturen")
def liste_kunde(kid: str, user: dict = Depends(require_admin)):
    return _lesen("kunden_id", kid)


@router.get("/vertrieb/partner/{pid}/signaturen")
def liste_partner(pid: str, user: dict = Depends(require_admin)):
    return _lesen("partner_id", pid)


def _hole(cur, sid: str) -> dict:
    cur.execute("SELECT * FROM signaturen WHERE id=%s", (sid,))
    s = cur.fetchone()
    if not s:
        raise _404()
    return s


@router.post("/signaturen/{sid}/widerrufen")
def widerrufen(sid: str, user: dict = Depends(require_admin)):
    try:
        with tx("admin") as cur:
            s = _hole(cur, sid)
            if s["status"] not in OFFEN + ("unterschrieben",):
                raise HTTPException(409, "Diese Unterschrift ist schon abgeschlossen oder beendet.")
            cur.execute("UPDATE signaturen SET status='widerrufen', code_hash=NULL WHERE id=%s", (sid,))
            audit(cur, user, "signatur_widerrufen", s["kunden_id"], {"id": sid})
    except errors.InvalidTextRepresentation:
        raise _404()
    return {"ok": True}


@router.post("/signaturen/{sid}/erinnern")
def erinnern(sid: str, user: dict = Depends(require_admin)):
    """Schickt einen neuen Link (der alte wird ungültig, damit nicht mehrere im Umlauf sind)."""
    try:
        with tx("admin") as cur:
            s = _hole(cur, sid)
            if s["status"] not in OFFEN:
                raise HTTPException(409, "Die Unterschrift ist nicht mehr offen.")
            token, th = signatur.neues_token()
            cur.execute("UPDATE signaturen SET token_hash=%s, erinnerungen=erinnerungen+1, erinnert_am=now(), laeuft_ab_am=greatest(laeuft_ab_am, now() + interval '7 days') WHERE id=%s", (th, sid))
            audit(cur, user, "signatur_erinnert", s["kunden_id"], {"id": sid})
    except errors.InvalidTextRepresentation:
        raise _404()
    ok, grund = _erinnerungsmail(s, token, False)
    if not ok:
        raise HTTPException(502, "Die Mail konnte nicht gesendet werden: " + (grund or "unbekannt"))
    return {"ok": True}


def _erinnerungsmail(s: dict, token: str, automatisch: bool):
    hallo = f"Hallo {s['empfaenger_name']}," if s["empfaenger_name"] else "Hallo,"
    text = (f"{hallo}\n\nzur Erinnerung: Der Vertrag „{signatur.ART_TITEL[s['art']]}“ wartet noch auf Ihre Unterschrift. Hier geht es direkt weiter (der frühere Link ist nicht mehr gültig):\n\n{_link(token)}" + mailer.SIGNATUR)
    return mailer.senden(s["empfaenger_email"], f"Erinnerung: {signatur.ART_TITEL[s['art']]} unterschreiben", text, kunden_id=s["kunden_id"], art="erinnerung", automatisch=automatisch)


@router.get("/signaturen/{sid}/datei")
def datei(sid: str, user: dict = Depends(require_admin)):
    try:
        with tx("admin") as cur:
            s = _hole(cur, sid)
    except errors.InvalidTextRepresentation:
        raise _404()
    roh = s["fertig"] or s["dokument"]
    return Response(roh, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{signatur.ART_TITEL[s["art"]][:20].replace(" ", "-")}-{s["status"]}.pdf"'})


@router.post("/signaturen/{sid}/gegenzeichnen")
def gegenzeichnen(sid: str, user: dict = Depends(require_admin)):
    try:
        with tx("admin") as cur:
            s = _hole(cur, sid)
            if s["status"] != "unterschrieben":
                raise HTTPException(409, "Diese Unterschrift wartet nicht auf die Gegenzeichnung.")
            firma = rechtstexte.firma(cur)
            jetzt = datetime.now(timezone.utc)
            fertig = signatur.nachweis_pdf(s["dokument"], s, firma, user.get("name") or user["email"], jetzt)
            _abschliessen(cur, s, fertig, user["email"], jetzt)
            audit(cur, user, "signatur_gegengezeichnet", s["kunden_id"], {"id": sid})
    except errors.InvalidTextRepresentation:
        raise _404()
    _kopie_senden(s, fertig)
    return {"ok": True}


def _abschliessen(cur, s: dict, fertig: bytes, von: str | None, jetzt: datetime):
    """Legt das fertige PDF dort ab, wo der Vertrag liegt (wie bei der Online-Bestätigung im Portal)."""
    h = signatur.sha(fertig)
    cur.execute("""UPDATE signaturen SET status='abgeschlossen', fertig=%s, fertig_hash=%s, gegengezeichnet_am=CASE WHEN gegenzeichnung THEN %s END, gegengezeichnet_von=CASE WHEN gegenzeichnung THEN %s END WHERE id=%s""",
                (fertig, h, jetzt, von, s["id"]))
    tag = jetzt.astimezone(signatur.ZoneInfo("Europe/Berlin")).date()
    name = signatur.ART_TITEL[s["art"]].split(" (")[0].replace(" ", "-") + "-digital-unterschrieben.pdf"
    if s["art"] == "avv":
        cur.execute("""UPDATE avv SET datei=%s, datei_typ='application/pdf', datei_name=%s, unterschrieben_am=%s, hochgeladen_am=now(), online_bestaetigt_am=%s, online_bestaetigt_name=%s,
                              online_bestaetigt_email=%s, online_bestaetigt_ip=%s, online_bestaetigt_hash=%s WHERE id=%s""",
                    (fertig, name, tag, s["unterschrieben_am"], s["unterschrift_name"], s["empfaenger_email"], s["ip"], s["dokument_hash"], s["ref_id"]))
    else:
        cur.execute("""UPDATE vertragsdokumente SET datei=%s, datei_typ='application/pdf', datei_name=%s, unterschrieben_am=%s, hochgeladen_am=now(), online_am=%s, online_name=%s,
                              online_email=%s, online_ip=%s, online_hash=%s WHERE id=%s""",
                    (fertig, name, tag, s["unterschrieben_am"], s["unterschrift_name"], s["empfaenger_email"], s["ip"], s["dokument_hash"], s["ref_id"]))
        cur.execute("UPDATE vertriebspartner SET vereinbarung_am=%s WHERE id=%s", (tag, s["partner_id"]))


def _kopie_senden(s: dict, fertig: bytes):
    titel = signatur.ART_TITEL[s["art"]]
    hallo = f"Hallo {s['unterschrift_name'] or s['empfaenger_name'] or ''},".replace("Hallo ,", "Hallo,")
    mailer.senden(s["empfaenger_email"], f"Ihre Kopie: {titel} unterschrieben", f"{hallo}\n\nvielen Dank, der Vertrag ist unterschrieben. Anbei Ihre Kopie mit Signaturprotokoll auf der letzten Seite. Bitte bewahren Sie sie auf." + mailer.SIGNATUR,
                  ("Vertrag-unterschrieben.pdf", fertig, "application/pdf"), kunden_id=s["kunden_id"], art="vertrag")


# ---------------------------------------------------------------- öffentlich (Empfänger)
def _offen_holen(cur, token: str, nur_offen: bool = True) -> dict:
    cur.execute("SELECT * FROM signaturen WHERE token_hash=%s", (signatur.sha(token),))
    s = cur.fetchone()
    if not s or s["status"] == "widerrufen":
        raise HTTPException(404, "Dieser Link ist nicht (mehr) gültig. Bitte fragen Sie bei uns nach einem neuen.")
    if s["status"] in OFFEN and s["laeuft_ab_am"] < datetime.now(timezone.utc):
        cur.execute("UPDATE signaturen SET status='abgelaufen' WHERE id=%s", (s["id"],))
        s["status"] = "abgelaufen"
    if nur_offen and s["status"] not in OFFEN:
        raise HTTPException(410, "Dieser Vertrag wurde bereits unterschrieben." if s["status"] in ("unterschrieben", "abgeschlossen") else "Dieser Link ist abgelaufen. Bitte fragen Sie bei uns nach einem neuen.")
    return s


@oeffentlich.get("/{token}")
def info(token: str, request: Request):
    rate_limit("sigi:" + client_ip(request), 60, 600)
    with tx("system") as cur:
        s = _offen_holen(cur, token, nur_offen=False)
        if s["status"] == "gesendet":
            cur.execute("UPDATE signaturen SET status='geoeffnet', geoeffnet_am=now() WHERE id=%s", (s["id"],))
            s["status"] = "geoeffnet"
        firma = rechtstexte.firma(cur)
    return {"titel": signatur.ART_TITEL[s["art"]], "status": s["status"], "name": s["empfaenger_name"], "email": signatur.maskiert(s["empfaenger_email"]), "gegenzeichnung": s["gegenzeichnung"],
            "laeuft_ab_am": s["laeuft_ab_am"], "unterschrieben_am": s["unterschrieben_am"], "pruefsumme": s["dokument_hash"], "anbieter": firma.get("name") or "Markentrix"}


@oeffentlich.get("/{token}/dokument.pdf")
def dokument(token: str, request: Request):
    rate_limit("sigd:" + client_ip(request), 60, 600)
    with tx("system") as cur:
        s = _offen_holen(cur, token, nur_offen=False)
    if s["status"] == "abgelaufen":
        raise HTTPException(410, "Dieser Link ist abgelaufen.")
    return Response(s["fertig"] if s["status"] == "abgeschlossen" and s["fertig"] else s["dokument"], media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="Vertrag.pdf"', "Cache-Control": "no-store"})


@oeffentlich.post("/{token}/code")
def code_senden(token: str, request: Request):
    th = signatur.sha(token)
    rate_limit("sigc:" + th, 5, 3600)
    rate_limit("sigcip:" + client_ip(request), 20, 3600)
    with tx("system") as cur:
        s = _offen_holen(cur, token)
        code = signatur.neuer_code()
        cur.execute("""UPDATE signaturen SET code_hash=%s, code_gueltig_bis=now() + make_interval(mins => %s), code_versuche=0, code_anforderungen=code_anforderungen+1 WHERE id=%s""",
                    (signatur.code_hash(code, th), signatur.CODE_MINUTEN, s["id"]))
    text = (f"Ihr Einmalcode zum Unterschreiben lautet:\n\n{code}\n\nEr gilt {signatur.CODE_MINUTEN} Minuten. Geben Sie ihn nur auf der Unterschriftsseite ein. "
            "Wenn Sie nicht unterschreiben wollten, ignorieren Sie diese Mail." + mailer.SIGNATUR)
    ok, _g = mailer.senden(s["empfaenger_email"], "Ihr Einmalcode zur Unterschrift", text, kunden_id=s["kunden_id"], art="code")
    if not ok:
        raise HTTPException(502, "Der Code konnte nicht gesendet werden. Bitte versuchen Sie es später noch einmal.")
    return {"ok": True, "email": signatur.maskiert(s["empfaenger_email"])}


class UnterschriftIn(BaseModel):
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    name: str = Field(min_length=3, max_length=200)
    ort: str = Field(min_length=2, max_length=100)
    akzeptiert: bool
    bild: str | None = Field(default=None, max_length=250_000)


@oeffentlich.post("/{token}/unterschreiben")
def unterschreiben(token: str, d: UnterschriftIn, request: Request):
    th = signatur.sha(token)
    rate_limit("sigu:" + th, 12, 3600)
    if not d.akzeptiert:
        raise HTTPException(400, "Bitte bestätigen Sie, dass Sie den Vertrag gelesen haben.")
    try:
        bild = signatur.bild_pruefen(d.bild)
    except ValueError as e:
        raise HTTPException(400, str(e))
    name, ort = " ".join(d.name.split()), " ".join(d.ort.split())
    jetzt = datetime.now(timezone.utc)
    with tx("system") as cur:
        s = _offen_holen(cur, token)
        if not s["code_hash"] or not s["code_gueltig_bis"] or s["code_gueltig_bis"] < jetzt:
            raise HTTPException(400, "Bitte fordern Sie zuerst einen Einmalcode an (er gilt 10 Minuten).")
        if s["code_versuche"] >= signatur.MAX_VERSUCHE:
            raise HTTPException(400, "Zu viele falsche Eingaben. Bitte fordern Sie einen neuen Code an.")
        falsch = not signatur.code_stimmt(d.code, th, s["code_hash"])
    if falsch:
        with tx("system") as cur:   # eigene Transaktion: der Fehlversuch muss gezählt bleiben, auch wenn gleich ein Fehler zurückgegeben wird
            cur.execute("UPDATE signaturen SET code_versuche=code_versuche+1 WHERE id=%s", (s["id"],))
        raise HTTPException(400, "Der Code stimmt nicht.")
    with tx("system") as cur:
        cur.execute("SELECT * FROM signaturen WHERE id=%s FOR UPDATE", (s["id"],))
        s = cur.fetchone()
        if s["status"] not in OFFEN:
            raise HTTPException(410, "Dieser Vertrag wurde bereits unterschrieben.")
        ip = loginlog.ip_kurz(client_ip(request))
        geraet = loginlog.geraet(request.headers.get("user-agent", ""))[:60]
        cur.execute("""UPDATE signaturen SET status='unterschrieben', unterschrieben_am=%s, unterschrift_name=%s, unterschrift_ort=%s, unterschrift_bild=%s, ip=%s, geraet=%s,
                              code_geprueft_am=%s, code_hash=NULL WHERE id=%s RETURNING *""", (jetzt, name, ort, bild, ip, geraet, jetzt, s["id"]))
        s = cur.fetchone()
        firma = rechtstexte.firma(cur)
        wer = (s["kunden_id"] and _firma_kunde(cur, s["kunden_id"])) or (s["partner_id"] and _name_partner(cur, s["partner_id"])) or name
        if s["gegenzeichnung"]:
            s["fertig"] = signatur.nachweis_pdf(s["dokument"], s, firma)
            cur.execute("UPDATE signaturen SET fertig=%s, fertig_hash=%s WHERE id=%s", (s["fertig"], signatur.sha(s["fertig"]), s["id"]))
        else:
            s["fertig"] = signatur.nachweis_pdf(s["dokument"], s, firma)
            _abschliessen(cur, s, s["fertig"], None, jetzt)
        an = admin_empfaenger(cur)
        audit(cur, {"id": None, "email": s["empfaenger_email"]}, "signatur_unterschrieben", s["kunden_id"], {"art": s["art"], "name": name})
    if not s["gegenzeichnung"]:
        _kopie_senden(s, s["fertig"])
    if an:
        link = f"{config.BASE_URL}/admin#" + (f"kunde/{s['kunden_id']}" if s["kunden_id"] else f"partner/{s['partner_id']}")
        mailer.senden(an, f"Unterschrieben: {signatur.ART_TITEL[s['art']]} ({wer})", f"{name} hat den Vertrag „{signatur.ART_TITEL[s['art']]}“ digital unterschrieben."
                      + ("\n\nBitte noch gegenzeichnen (im Portal beim Vertrag)." if s["gegenzeichnung"] else "\n\nDas fertige PDF liegt in der Akte.") + f"\n\n{link}")
    return {"ok": True, "gegenzeichnung": s["gegenzeichnung"]}


def _firma_kunde(cur, kid):
    cur.execute("SELECT firma FROM kunden WHERE id=%s", (kid,))
    r = cur.fetchone()
    return r and r["firma"]


def _name_partner(cur, pid):
    cur.execute("SELECT name FROM vertriebspartner WHERE id=%s", (pid,))
    r = cur.fetchone()
    return r and r["name"]


def pflege() -> None:
    """Job: abgelaufene beenden, nach 3 und 7 Tagen automatisch erinnern (nur wenn die Funktion eingeschaltet ist)."""
    with tx("system") as cur:
        cur.execute("UPDATE signaturen SET status='abgelaufen' WHERE status = ANY(%s) AND laeuft_ab_am < now()", (list(OFFEN),))
        if not einstellungen.lesen(cur, "signatur").get("aktiv"):
            return
        cur.execute("""SELECT * FROM signaturen WHERE status = ANY(%s) AND ((erinnerungen=0 AND gesendet_am < now() - interval '3 days') OR (erinnerungen=1 AND gesendet_am < now() - interval '7 days'))
                       AND (erinnert_am IS NULL OR erinnert_am < now() - interval '2 days') LIMIT 20""", (list(OFFEN),))
        faellig = cur.fetchall()
    for s in faellig:
        token, th = signatur.neues_token()
        with tx("system") as cur:
            cur.execute("UPDATE signaturen SET token_hash=%s, erinnerungen=erinnerungen+1, erinnert_am=now() WHERE id=%s", (th, s["id"]))
        _erinnerungsmail(s, token, True)
