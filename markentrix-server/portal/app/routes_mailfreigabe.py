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
        cur.execute(f"SELECT {SPALTEN} {VON} WHERE m.status IN ('wartet','sendet') ORDER BY m.erstellt_am LIMIT 200")
        wartend = [_zeile(r) for r in cur.fetchall()]
        for r in wartend:
            if r["status"] == "sendet":      # Versand unterbrochen oder läuft noch: nicht als gesendet ausgeben
                r["unklar"] = True
                r["fehler"] = "Der Versand wurde unterbrochen. Bitte im Postausgang prüfen, ob die Mail angekommen ist, bevor du sie erneut sendest."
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


@router.get("/{mid}/anhang")
def anhang(mid: int, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        m = _laden(cur, mid, nur_wartend=False)
    if not m["anhang"]:
        raise HTTPException(404, "Kein Anhang.")
    return Response(bytes(m["anhang"]), media_type=m["anhang_typ"] or "application/octet-stream", headers={"Content-Disposition": f'inline; filename="{(m["anhang_name"] or "anhang").replace(chr(34), "")}"'})


@router.post("/{mid}/senden")
def senden(mid: int, user: dict = Depends(require_admin)):
    rate_limit("mailfreigabe:" + str(user["id"]), 120, 3600)
    with tx("admin") as cur:
        cur.execute("SELECT status, entschieden_am < now() - interval '10 minutes' AS alt FROM mail_ausgang WHERE id=%s FOR UPDATE", (mid,))
        z = cur.fetchone()
        if not z:
            raise HTTPException(404, "Mail nicht gefunden.")
        if z["status"] == "sendet" and not z["alt"]:
            raise HTTPException(409, "Diese Mail wird gerade gesendet.")
        if z["status"] not in ("wartet", "sendet"):
            raise HTTPException(409, "Diese Mail ist schon entschieden.")
        # Zwischenstatus: 'gesendet' gilt erst nach dem SMTP-Ergebnis. Bricht der Prozess dazwischen ab, bleibt 'sendet' und wird als unklar angezeigt.
        cur.execute("UPDATE mail_ausgang SET status='sendet', entschieden_am=now(), entschieden_von=%s WHERE id=%s RETURNING *", (user["email"], mid))
        m = cur.fetchone()
    anh = [(m["anhang_name"], bytes(m["anhang"]), m["anhang_typ"] or "application/octet-stream")] if m["anhang"] else []
    import base64
    anh += [(w["name"], base64.b64decode(w["daten"]), w["typ"] or "application/octet-stream") for w in (m.get("weitere_anhaenge") or [])]
    anh = anh or None
    html = (m["html"], bytes(m["logo"]) if m["logo"] else None) if m["html"] else None
    mailer.ADMIN_AKTION.set(False)   # freigegebene Job-Mails behalten ihren üblichen Absender
    ok, grund = mailer.senden(m["an"], m["betreff"], m["text"], anh, m["reply_to"], m["von_name"], m["kunden_id"], m["art"], m["vorlage"], html, m["lead_id"])
    with tx("admin") as cur:
        if ok:
            cur.execute("UPDATE mail_ausgang SET status='gesendet', fehler=NULL WHERE id=%s", (mid,))
            if m.get("beleg_id") and m.get("mahnstufe"):      # freigegebene Mahnung: jetzt gilt sie als verschickt
                cur.execute("UPDATE belege SET mahnstufe=greatest(mahnstufe, %s), mahn_am=current_date, auto_gemahnt_am=current_date, geaendert_am=now() WHERE id=%s",
                            (m["mahnstufe"], m["beleg_id"]))
                audit(cur, user, "mahnung", m["kunden_id"], {"stufe": m["mahnstufe"], "gesendet": True, "ueber_freigabe": True})
            audit(cur, user, "mail_freigegeben", m["kunden_id"], {"an": m["an"], "betreff": m["betreff"][:120]})
        else:
            cur.execute("UPDATE mail_ausgang SET status='wartet', entschieden_am=NULL, entschieden_von=NULL, fehler=%s WHERE id=%s", (grund[:300], mid))
    if not ok:
        raise HTTPException(502, "Die Mail konnte nicht gesendet werden: " + grund)
    return {"gesendet": True}


@router.post("/{mid}/verwerfen")
def verwerfen(mid: int, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        _laden(cur, mid)
        cur.execute("UPDATE mail_ausgang SET status='verworfen', entschieden_am=now(), entschieden_von=%s WHERE id=%s AND status='wartet' RETURNING kunden_id, an, betreff", (user["email"], mid))
        r = cur.fetchone()
        if r:
            audit(cur, user, "mail_verworfen", r["kunden_id"], {"an": r["an"], "betreff": r["betreff"][:120]})
    return {"ok": True}
