"""Mail-Freigabe (Admin): automatische Mails an Kunden und Leads ansehen, ändern, senden oder verwerfen. Schalter für volle Automatik (ab Werk aus)."""
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from . import einstellungen, mailer, mailfreigabe
from .db import tx
from .security import audit, rate_limit, require_admin

router = APIRouter(prefix="/api/admin/mail-ausgang")

SPALTEN = """m.id, m.erstellt_am, m.status, m.an, m.betreff, m.text, m.anhang_name, m.art, m.quelle, m.kunden_id, m.lead_id, m.entschieden_am, m.entschieden_von, m.fehler,
             coalesce(k.firma, l.firma) AS wer"""
VON = "FROM mail_ausgang m LEFT JOIN kunden k ON k.id=m.kunden_id LEFT JOIN leads l ON l.id=m.lead_id"


def _zeile(r: dict) -> dict:
    r["id"] = int(r["id"])
    r["quelle_text"] = mailfreigabe.QUELLEN_TEXT.get(r["quelle"] or "", (r["quelle"] or "").replace("_", " ").capitalize())
    return r


class ModusIn(BaseModel):
    automatik: bool


class AendernIn(BaseModel):
    betreff: str = Field(min_length=1, max_length=250)
    text: str = Field(min_length=1, max_length=20000)


@router.get("")
def liste(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute(f"SELECT {SPALTEN}, m.anhang, m.anhang_typ, m.weitere_anhaenge {VON} WHERE m.status IN ('wartet','sendet') ORDER BY m.erstellt_am LIMIT 200")
        wartend = [_zeile(r) for r in cur.fetchall()]
        for r in wartend:
            r["anhaenge"] = _anhaenge(r)
            for k in ("anhang", "anhang_typ", "weitere_anhaenge"):
                r.pop(k, None)
        for r in wartend:
            r["laeuft"], r["unklar"] = _versandzustand(r["status"], r["entschieden_am"])
            if r["unklar"]:      # nicht als gesendet ausgeben: kann angekommen sein
                r["fehler"] = "Der Versand wurde unterbrochen. Bitte im Postausgang prüfen, ob die Mail angekommen ist, bevor du sie erneut sendest."
            elif r["laeuft"]:
                r["fehler"] = "Der Versand läuft gerade."
        cur.execute(f"SELECT {SPALTEN} {VON} WHERE m.status NOT IN ('wartet','sendet') ORDER BY m.entschieden_am DESC NULLS LAST LIMIT 15")
        erledigt = [_zeile(r) for r in cur.fetchall()]
        automatik = mailfreigabe.automatik_an(cur)
    return {"automatik": automatik, "wartend": wartend, "erledigt": erledigt, "immer_automatisch": ["Neue Anfragen an Kunden", "Terminerinnerungen", "Erinnerung ans Erstgespräch"]}


@router.get("/automatisch")
def automatisch_gesendet(tage: int = 7, user: dict = Depends(require_admin)):
    """Was hat das Portal in den letzten Tagen von allein an Kunden und Leads verschickt (Hintergrundjobs)? Je Job gezählt, dazu die letzten Mails."""
    tage = max(1, min(tage, 30))
    with tx("admin") as cur:
        cur.execute("""SELECT quelle, count(*) FILTER (WHERE ok AND NOT uebersprungen)::int AS gesendet, count(*) FILTER (WHERE NOT ok AND NOT uebersprungen)::int AS fehler, max(zeit) AS zuletzt
                       FROM mail_verlauf WHERE quelle IS NOT NULL AND zeit > now() - make_interval(days => %s) GROUP BY quelle ORDER BY 2 DESC""", (tage,))
        jobs = [{**r, "text": mailfreigabe.QUELLEN_TEXT.get(r["quelle"], r["quelle"].replace("_", " ").capitalize())} for r in cur.fetchall()]
        cur.execute("""SELECT v.zeit, v.quelle, v.betreff, v.an, v.ok, v.fehler, v.kunden_id, v.lead_id, coalesce(k.firma, l.firma) AS wer
                       FROM mail_verlauf v LEFT JOIN kunden k ON k.id=v.kunden_id LEFT JOIN leads l ON l.id=v.lead_id
                       WHERE v.quelle IS NOT NULL AND NOT v.uebersprungen AND v.zeit > now() - make_interval(days => %s) ORDER BY v.zeit DESC LIMIT 100""", (tage,))
        mails = cur.fetchall()
        for m in mails:
            m["quelle_text"] = mailfreigabe.QUELLEN_TEXT.get(m["quelle"], m["quelle"].replace("_", " ").capitalize())
        return {"tage": tage, "jobs": jobs, "mails": mails, "gesamt": sum(j["gesendet"] for j in jobs), "fehler": sum(j["fehler"] for j in jobs)}


@router.get("/anzahl")
def anzahl(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("SELECT count(*)::int AS n FROM mail_ausgang WHERE status IN ('wartet','sendet')")
        return cur.fetchone()


@router.put("/modus")
def modus(data: ModusIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "mailfreigabe", {"automatik": data.automatik})
        audit(cur, user, "mailfreigabe_modus", None, {"automatik": data.automatik})
    return {"automatik": data.automatik}


def _laden(cur, mid: int, nur_wartend=True) -> dict:
    cur.execute("SELECT * FROM mail_ausgang WHERE id=%s", (mid,))
    m = cur.fetchone()
    if not m:
        raise HTTPException(404, "Mail nicht gefunden.")
    if nur_wartend and m["status"] != "wartet":
        raise HTTPException(409, "Diese Mail ist schon entschieden.")
    return m


@router.put("/{mid}")
def aendern(mid: int, data: AendernIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        _laden(cur, mid)
        cur.execute("UPDATE mail_ausgang SET betreff=%s, text=%s WHERE id=%s AND status='wartet'", (data.betreff.strip(), data.text.strip(), mid))
    return {"ok": True}


def _anhaenge(m: dict) -> list[dict]:
    """Alle Anhänge der Mail in fester Reihenfolge (Index 0 = erster Anhang) mit Name, Typ und Größe."""
    import base64
    liste = []
    if m.get("anhang"):
        liste.append({"index": 0, "name": m["anhang_name"] or "anhang", "typ": m["anhang_typ"] or "application/octet-stream", "groesse": len(bytes(m["anhang"]))})
    for w in (m.get("weitere_anhaenge") or []):
        liste.append({"index": len(liste), "name": w.get("name") or "anhang", "typ": w.get("typ") or "application/octet-stream", "groesse": len(base64.b64decode(w.get("daten") or ""))})
    return liste


def _anhang_bytes(m: dict, index: int) -> tuple[bytes, str, str]:
    import base64
    if index == 0 and m.get("anhang"):
        return bytes(m["anhang"]), m["anhang_name"] or "anhang", m["anhang_typ"] or "application/octet-stream"
    i = index - (1 if m.get("anhang") else 0)
    w = m.get("weitere_anhaenge") or []
    if i < 0 or i >= len(w):
        raise HTTPException(404, "Kein Anhang.")
    return base64.b64decode(w[i].get("daten") or ""), w[i].get("name") or "anhang", w[i].get("typ") or "application/octet-stream"


@router.get("/{mid}")
def detail(mid: int, user: dict = Depends(require_admin)):
    """Eine Mail mit vollständigem Text, allen Anhängen (Name, Typ, Größe), Status und Historie."""
    with tx("admin") as cur:
        cur.execute(f"SELECT {SPALTEN}, m.historie, m.weitere_anhaenge, m.anhang, m.anhang_typ, m.folge FROM mail_ausgang m LEFT JOIN kunden k ON k.id=m.kunden_id LEFT JOIN leads l ON l.id=m.lead_id WHERE m.id=%s", (mid,))
        m = cur.fetchone()
    if not m:
        raise HTTPException(404, "Mail nicht gefunden.")
    z = _zeile(m)
    z["anhaenge"] = _anhaenge(m)
    z["laeuft"], z["unklar"] = _versandzustand(m["status"], m.get("entschieden_am"))
    z["folge_text"] = (m.get("folge") or {}).get("typ")
    for k in ("anhang", "anhang_typ", "weitere_anhaenge"):
        z.pop(k, None)
    return z


def _versandzustand(status: str, entschieden_am) -> tuple[bool, bool]:
    """(läuft, unklar): ein Versand gilt 10 Minuten lang als laufend, danach als unklar."""
    if status != "sendet":
        return False, False
    from datetime import datetime, timedelta, timezone
    alt = entschieden_am is not None and datetime.now(timezone.utc) - entschieden_am > timedelta(minutes=10)
    return (not alt), alt


@router.get("/{mid}/anhang")
def anhang(mid: int, user: dict = Depends(require_admin)):
    return anhang_nr(mid, 0, user)


@router.get("/{mid}/anhang/{nr}")
def anhang_nr(mid: int, nr: int, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        m = _laden(cur, mid, nur_wartend=False)
    daten, name, typ = _anhang_bytes(m, nr)
    return Response(daten, media_type=typ, headers={"Content-Disposition": f'inline; filename="{name.replace(chr(34), "")}"'})


class SendenIn(BaseModel):
    bestaetigt: bool = False     # nötig, wenn der frühere Versand unklar ist (kann schon angekommen sein)


@router.post("/{mid}/senden")
def senden(mid: int, data: SendenIn | None = None, user: dict = Depends(require_admin)):
    data = data or SendenIn()
    rate_limit("mailfreigabe:" + str(user["id"]), 120, 3600)
    with tx("admin") as cur:
        cur.execute("SELECT status, entschieden_am < now() - interval '10 minutes' AS alt FROM mail_ausgang WHERE id=%s FOR UPDATE", (mid,))
        z = cur.fetchone()
        if not z:
            raise HTTPException(404, "Mail nicht gefunden.")
        if z["status"] == "sendet" and not z["alt"]:
            raise HTTPException(409, "Diese Mail wird gerade gesendet.")
        if z["status"] == "sendet" and not data.bestaetigt:
            raise HTTPException(409, "Der frühere Versand ist unklar: Die Mail kann schon angekommen sein. Bitte zuerst im Postausgang prüfen und den erneuten Versand ausdrücklich bestätigen.")
        if z["status"] not in ("wartet", "sendet"):
            raise HTTPException(409, "Diese Mail ist schon entschieden.")
        cur.execute("SELECT * FROM mail_ausgang WHERE id=%s", (mid,))
        m = cur.fetchone()
        # Unmittelbar vor dem Versand: ist die Mail fachlich noch gültig? (Rechnung inzwischen bezahlt, teilgezahlt, storniert …) – mit gesperrter Rechnungszeile
        grund = mailfreigabe.pruefen(cur, m)
        if grund:
            mailfreigabe.hinfaellig(cur, m, grund, user)
            audit(cur, user, "mail_hinfaellig", m["kunden_id"], {"id": mid, "grund": grund[:200]})
            gesperrt = grund
        else:
            gesperrt = None
            # Zwischenstatus: 'gesendet' gilt erst nach dem SMTP-Ergebnis. Bricht der Prozess dazwischen ab, bleibt 'sendet' und wird als unklar angezeigt.
            cur.execute("UPDATE mail_ausgang SET status='sendet', entschieden_am=now(), entschieden_von=%s WHERE id=%s RETURNING *", (user["email"], mid))
            m = cur.fetchone()
            mailfreigabe.historie(cur, mid, user["email"], "Versand gestartet" + (" (nach Bestätigung bei unklarem Versand)" if z["status"] == "sendet" else ""))
    if gesperrt:
        raise HTTPException(409, "Nicht gesendet, die Mail ist überholt: " + gesperrt)
    anh = [_anhang_bytes(m, i["index"]) for i in _anhaenge(m)]
    anh = [(n, d, t) for d, n, t in anh] or None
    html = (m["html"], bytes(m["logo"]) if m["logo"] else None) if m["html"] else None
    mailer.ADMIN_AKTION.set(False)   # freigegebene Job-Mails behalten ihren üblichen Absender
    res = mailer.senden(m["an"], m["betreff"], m["text"], anh, m["reply_to"], m["von_name"], m["kunden_id"], m["art"], m["vorlage"], html, m["lead_id"])
    ok, grund = res
    with tx("admin") as cur:
        if ok and res.versendet:
            cur.execute("UPDATE mail_ausgang SET status='gesendet', fehler=NULL WHERE id=%s AND status='sendet'", (mid,))
            mailfreigabe.folge_anwenden(cur, m, user)       # Versanddatum, Mahnstufe, Erinnerungszähler: genau einmal, erst jetzt
            mailfreigabe.historie(cur, mid, user["email"], "Versendet")
            if (m.get("folge") or {}).get("typ") == "mahnung":
                audit(cur, user, "mahnung", m["kunden_id"], {"stufe": m["folge"]["stufe"], "gesendet": True, "ueber_freigabe": True})
            audit(cur, user, "mail_freigegeben", m["kunden_id"], {"an": m["an"], "betreff": m["betreff"][:120]})
        else:
            cur.execute("UPDATE mail_ausgang SET status='wartet', entschieden_am=NULL, entschieden_von=NULL, fehler=%s WHERE id=%s", (grund[:300], mid))
            mailfreigabe.historie(cur, mid, user["email"], "Versand fehlgeschlagen", grund)
    if not (ok and res.versendet):
        raise HTTPException(502, "Die Mail konnte nicht gesendet werden: " + grund)
    return {"gesendet": True}


class KlaerenIn(BaseModel):
    entscheidung: str = Field(pattern="^(angekommen|nicht_angekommen)$")
    bestaetigt: bool = False
    notiz: str | None = Field(default=None, max_length=300)


@router.post("/{mid}/unklar-klaeren")
def unklar_klaeren(mid: int, data: KlaerenIn, user: dict = Depends(require_admin)):
    """Löst einen unklaren Versand bewusst auf: „angekommen“ (gilt als versendet, Folgen werden einmal gesetzt) oder „nicht angekommen“ (wartet wieder auf Freigabe, erneutes Senden nur per Klick)."""
    if not data.bestaetigt:
        raise HTTPException(400, "Bitte bestätige die Entscheidung ausdrücklich.")
    with tx("admin") as cur:
        cur.execute("SELECT * FROM mail_ausgang WHERE id=%s FOR UPDATE", (mid,))
        m = cur.fetchone()
        if not m:
            raise HTTPException(404, "Mail nicht gefunden.")
        laeuft, unklar = _versandzustand(m["status"], m["entschieden_am"])
        if laeuft:
            raise HTTPException(409, "Diese Mail wird gerade gesendet. Bitte kurz warten.")
        if not unklar:
            raise HTTPException(409, "Der Versand dieser Mail ist nicht unklar.")
        if data.entscheidung == "angekommen":
            cur.execute("UPDATE mail_ausgang SET status='gesendet', fehler=NULL WHERE id=%s", (mid,))
            mailfreigabe.folge_anwenden(cur, m, user)
            mailfreigabe.historie(cur, mid, user["email"], "Unklarer Versand geklärt: angekommen", data.notiz or "")
        else:
            cur.execute("UPDATE mail_ausgang SET status='wartet', entschieden_am=NULL, entschieden_von=NULL, fehler=NULL WHERE id=%s", (mid,))
            mailfreigabe.historie(cur, mid, user["email"], "Unklarer Versand geklärt: nicht angekommen, wartet wieder auf Freigabe", data.notiz or "")
        audit(cur, user, "mail_unklar_geklaert", m["kunden_id"], {"id": mid, "entscheidung": data.entscheidung})
    return {"ok": True}


@router.post("/{mid}/verwerfen")
def verwerfen(mid: int, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        m = _laden(cur, mid)
        cur.execute("UPDATE mail_ausgang SET status='verworfen', entschieden_am=now(), entschieden_von=%s WHERE id=%s AND status='wartet' RETURNING kunden_id, an, betreff", (user["email"], mid))
        r = cur.fetchone()
        if r:
            mailfreigabe.verwerfen_folge(cur, m)
            mailfreigabe.historie(cur, mid, user["email"], "Verworfen (nicht versendet)")
            audit(cur, user, "mail_verworfen", r["kunden_id"], {"an": r["an"], "betreff": r["betreff"][:120]})
    return {"ok": True}
