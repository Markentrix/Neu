"""Preiserhöhung per Knopfdruck: Vorschau, Ankündigung per Mail mit Frist, Kenntnisnahme oder Widerspruch des Kunden, Anwendung zum Stichtag."""
import json
import secrets
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from html import escape

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import mailer, push, config, staffel
from .db import tx
from .security import audit, client_ip, rate_limit, require_admin

admin = APIRouter(prefix="/api/admin/preisaenderungen")
public = APIRouter()
MIN_TAGE = 30             # Mindestfrist zwischen Ankündigung und Wirksamkeit


def neu_preis(alt: int, prozent) -> int:
    return int((Decimal(alt) * (Decimal(100) + Decimal(str(prozent))) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def plan_stand(cur, kid, prozent) -> list:
    """Feste Positionen aktiver Abrechnungspläne (nicht aus Buchungen): alt und neu je Position, für Ankündigung und spätere Prüfung."""
    cur.execute("SELECT id, titel, positionen FROM abrechnungsplaene WHERE kunden_id=%s AND NOT aus_buchungen AND aktiv ORDER BY id", (kid,))
    return [{"id": str(pl["id"]), "titel": pl["titel"],
             "positionen": [{"text": str(x.get("text", "")), "alt_cent": int(x["preis_cent"]), "neu_cent": neu_preis(int(x["preis_cent"]), prozent)} for x in pl["positionen"]]}
            for pl in cur.fetchall() if pl["positionen"]]


def plan_zeilen(stand) -> str:
    z = []
    for pl in stand or []:
        for x in pl["positionen"]:
            z.append(f"- {pl['titel']}: {x['text']}: {euro(x['alt_cent'])} auf {euro(x['neu_cent'])}")
    return "\n".join(z)


def euro(c: int) -> str:
    return f"{c / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " €"


def betroffene(cur, prozent) -> list:
    """Aktive Kunden mit monatlichen Preisen (ohne Referenzkunden und ohne offene Kündigung): Summe alt und neu."""
    cur.execute("""SELECT k.id, k.firma, k.kundennummer, k.email, k.ansprechpartner,
                          sum(b.monatlich_cent - b.rabatt_cent) AS alt
                   FROM kunden k JOIN buchungen b ON b.kunden_id = k.id AND b.status = 'aktiv' AND b.monatlich_cent > 0
                   WHERE k.status = 'aktiv' AND NOT k.referenzkunde
                     AND NOT EXISTS (SELECT 1 FROM kuendigungswuensche q WHERE q.kunden_id = k.id AND q.status IN ('offen','bearbeitet') AND q.vollzogen_am IS NULL)
                   GROUP BY k.id ORDER BY k.firma""")
    out = []
    for r in cur.fetchall():
        alt = int(r["alt"])
        out.append({**r, "alt": alt, "neu": neu_preis(alt, prozent)})
    return out


class NeuIn(BaseModel):
    titel: str = Field(min_length=3, max_length=200)
    prozent: float = Field(gt=0, le=25)
    wirksam_ab: date
    text: str = Field(default="", max_length=3000)


def _frist_pruefen(d: date):
    if d < date.today() + timedelta(days=MIN_TAGE):
        raise HTTPException(400, f"Zwischen Ankündigung und Wirksamkeit müssen mindestens {MIN_TAGE} Tage liegen (frühestens {date.today() + timedelta(days=MIN_TAGE):%d.%m.%Y}).")


@admin.post("/vorschau")
def vorschau(data: NeuIn, user: dict = Depends(require_admin)):
    _frist_pruefen(data.wirksam_ab)
    with tx("admin") as cur:
        k = betroffene(cur, data.prozent)
    return {"kunden": [{"id": str(x["id"]), "firma": x["firma"], "alt_cent": x["alt"], "neu_cent": x["neu"]} for x in k],
            "summe_alt_cent": sum(x["alt"] for x in k), "summe_neu_cent": sum(x["neu"] for x in k)}


@admin.post("")
def anlegen(data: NeuIn, user: dict = Depends(require_admin)):
    _frist_pruefen(data.wirksam_ab)
    with tx("admin") as cur:
        k = betroffene(cur, data.prozent)
        if not k:
            raise HTTPException(400, "Es gibt keine betroffenen Kunden.")
        cur.execute("INSERT INTO preisaenderungen (titel, prozent, wirksam_ab, text) VALUES (%s,%s,%s,%s) RETURNING id", (data.titel.strip(), data.prozent, data.wirksam_ab, data.text.strip()))
        pid = cur.fetchone()["id"]
        for x in k:
            cur.execute("INSERT INTO preisaenderung_kunden (preisaenderung_id, kunden_id, token, alt_cent, neu_cent) VALUES (%s,%s,%s,%s,%s)", (pid, x["id"], secrets.token_urlsafe(24), x["alt"], x["neu"]))
        audit(cur, user, "preisaenderung_angelegt", None, {"prozent": data.prozent, "kunden": len(k)})
    return {"id": str(pid), "kunden": len(k)}


@admin.get("")
def liste(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("""SELECT p.id, p.titel, p.prozent, p.wirksam_ab, p.status, p.angekuendigt_am, p.angewendet_am,
                              (SELECT count(*) FROM preisaenderung_kunden k WHERE k.preisaenderung_id = p.id) AS kunden,
                              (SELECT count(*) FROM preisaenderung_kunden k WHERE k.preisaenderung_id = p.id AND k.widerspruch_am IS NOT NULL) AS widersprueche,
                              (SELECT count(*) FROM preisaenderung_kunden k WHERE k.preisaenderung_id = p.id AND k.gelesen_am IS NOT NULL) AS gelesen,
                              (SELECT count(*) FROM preisaenderung_kunden k JOIN kunden f ON f.id = k.kunden_id WHERE k.preisaenderung_id = p.id AND k.angewendet_am IS NULL AND k.widerspruch_am IS NULL
                                  AND k.ausgenommen_am IS NULL AND f.status = 'aktiv') AS offen,
                              (SELECT count(*) FROM preisaenderung_kunden k WHERE k.preisaenderung_id = p.id AND k.benachrichtigt_am IS NULL AND k.ausgenommen_am IS NULL) AS nicht_zugestellt
                       FROM preisaenderungen p ORDER BY p.erstellt_am DESC LIMIT 50""")
        return {"liste": [{**r, "id": str(r["id"]), "prozent": float(r["prozent"])} for r in cur.fetchall()]}


@admin.get("/{pid}")
def detail(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        try:
            cur.execute("SELECT id, titel, prozent, wirksam_ab, text, status FROM preisaenderungen WHERE id=%s", (pid,))
        except Exception:
            raise HTTPException(404, "Nicht gefunden.")
        p = cur.fetchone()
        if not p:
            raise HTTPException(404, "Nicht gefunden.")
        cur.execute("""SELECT k.kunden_id, f.firma, k.alt_cent, k.neu_cent, k.benachrichtigt_am, k.gelesen_am, k.widerspruch_am, k.widerspruch_text, k.angewendet_am, k.wirksam_ab, k.klaerung, k.ausgenommen_am, k.ausnahme_grund
                       FROM preisaenderung_kunden k JOIN kunden f ON f.id = k.kunden_id WHERE k.preisaenderung_id=%s ORDER BY f.firma""", (pid,))
        return {"aenderung": {**p, "id": str(p["id"]), "prozent": float(p["prozent"])}, "kunden": [{**r, "kunden_id": str(r["kunden_id"])} for r in cur.fetchall()]}


def _mailtext(p: dict, k: dict, link: str) -> str:
    return (f"Guten Tag {k['ansprechpartner'] or ''},\n\n".replace("Guten Tag ,", "Guten Tag,") +
            f"wir informieren Sie über eine Anpassung unserer Preise zum {p['wirksam_ab']:%d.%m.%Y}.\n\n"
            f"Ihr monatlicher Betrag ändert sich von {euro(k['alt_cent'])} auf {euro(k['neu_cent'])} (Anpassung um {str(p['prozent']).replace('.', ',')} %; Beträge wie auf Ihren Rechnungen).\n\n"
            + (f"Zusätzlich ändern sich diese festen Positionen Ihrer wiederkehrenden Abrechnung:\n{plan_zeilen(k.get('plan_stand'))}\n\n" if k.get("plan_stand") else "")
            + (p["text"].strip() + "\n\n" if p["text"].strip() else "") +
            f"Sie können die Ankündigung hier einsehen, bestätigen oder Ihre Einwände mitteilen:\n{link}\n\n"
            f"Wenn Sie mit der Anpassung nicht einverstanden sind, können Sie dem Vertrag nach den vereinbarten Bedingungen widersprechen oder kündigen. Melden Sie sich dazu bitte vor dem {p['wirksam_ab']:%d.%m.%Y}." + mailer.SIGNATUR)


@admin.post("/{pid}/ankuendigen")
def ankuendigen(pid: str, user: dict = Depends(require_admin)):
    rate_limit("preis-ankuendigen", 10, 3600)
    with tx("admin") as cur:
        try:
            cur.execute("SELECT * FROM preisaenderungen WHERE id=%s FOR UPDATE", (pid,))
        except Exception:
            raise HTTPException(404, "Nicht gefunden.")
        p = cur.fetchone()
        if not p:
            raise HTTPException(404, "Nicht gefunden.")
        if p["status"] not in ("entwurf", "angekuendigt"):
            raise HTTPException(400, "Diese Preisänderung ist schon angewendet oder abgebrochen.")
        # E06: Wer die Ankündigung erst nach Ablauf des Vorlaufs bekommt, erhält einen eigenen Stichtag (mindestens MIN_TAGE nach der Zustellung).
        frueheste = date.today() + timedelta(days=MIN_TAGE)
        cur.execute("""SELECT k.kunden_id, k.token, k.alt_cent, k.neu_cent, f.email, f.ansprechpartner FROM preisaenderung_kunden k JOIN kunden f ON f.id = k.kunden_id
                       WHERE k.preisaenderung_id=%s AND k.benachrichtigt_am IS NULL AND k.ausgenommen_am IS NULL""", (pid,))
        rows = cur.fetchall()
        if p["status"] == "entwurf" or not rows:
            _frist_pruefen(p["wirksam_ab"])          # die erste Ankündigung muss die Frist einhalten; spätere Zustellungen bekommen einen eigenen Stichtag
    ok_n, fehl = 0, []
    for r in rows:
        with tx("admin") as cur:
            r["plan_stand"] = plan_stand(cur, r["kunden_id"], p["prozent"])
        if not r["email"]:
            fehl.append(str(r["kunden_id"]))
            continue
        eigen = frueheste if p["wirksam_ab"] < frueheste else None
        ok, _ = mailer.senden(r["email"], f"Preisanpassung zum {(eigen or p['wirksam_ab']):%d.%m.%Y}", _mailtext({**p, "wirksam_ab": eigen or p["wirksam_ab"]}, r, f"{config.BASE_URL}/preis/{r['token']}"))
        if ok:
            with tx("admin") as cur:
                cur.execute("UPDATE preisaenderung_kunden SET benachrichtigt_am=now(), wirksam_ab=%s, klaerung=NULL, plan_stand=%s::jsonb WHERE preisaenderung_id=%s AND kunden_id=%s", (eigen, json.dumps(r["plan_stand"]) if r["plan_stand"] else None, pid, r["kunden_id"]))
            ok_n += 1
        else:
            fehl.append(str(r["kunden_id"]))
    with tx("admin") as cur:
        for kid in fehl:
            cur.execute("UPDATE preisaenderung_kunden SET klaerung='Ankündigung nicht zugestellt (keine E-Mail-Adresse oder Mailfehler)' WHERE preisaenderung_id=%s AND kunden_id=%s", (pid, kid))
        if ok_n:
            cur.execute("UPDATE preisaenderungen SET status='angekuendigt', angekuendigt_am=coalesce(angekuendigt_am, now()) WHERE id=%s", (pid,))
        audit(cur, user, "preisaenderung_angekuendigt", None, {"gesendet": ok_n, "fehlgeschlagen": len(fehl)})
    return {"gesendet": ok_n, "fehlgeschlagen": len(fehl), "kunden_ohne_zustellung": fehl}


class AusnahmeIn(BaseModel):
    grund: str = Field(min_length=5, max_length=500)


@admin.post("/{pid}/kunden/{kid}/ausnehmen")
def ausnehmen(pid: str, kid: str, data: AusnahmeIn, user: dict = Depends(require_admin)):
    """Begründete Ausnahme (E06): für diesen Kunden wird die Preisänderung nicht angewendet; sie zählt für den Abschluss als erledigt."""
    with tx("admin") as cur:
        try:
            cur.execute("""UPDATE preisaenderung_kunden SET ausgenommen_am=now(), ausgenommen_von=%s, ausnahme_grund=%s, klaerung=NULL
                           WHERE preisaenderung_id=%s AND kunden_id=%s AND angewendet_am IS NULL AND ausgenommen_am IS NULL RETURNING kunden_id""", (user["email"], data.grund.strip(), pid, kid))
        except Exception:
            raise HTTPException(404, "Nicht gefunden.")
        if not cur.fetchone():
            raise HTTPException(400, "Für diesen Kunden ist keine offene Anwendung vorhanden.")
        audit(cur, user, "preisaenderung_kunde_ausgenommen", kid, {"grund": data.grund.strip()[:200]})
    return {"ok": True}


@admin.post("/{pid}/abbrechen")
def abbrechen(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        try:
            cur.execute("UPDATE preisaenderungen SET status='abgebrochen' WHERE id=%s AND status IN ('entwurf','angekuendigt') RETURNING id", (pid,))
        except Exception:
            raise HTTPException(404, "Nicht gefunden.")
        if not cur.fetchone():
            raise HTTPException(400, "Diese Preisänderung lässt sich nicht mehr abbrechen.")
        audit(cur, user, "preisaenderung_abgebrochen", None, {})
    return {"ok": True}


# ---------------------------------------------------------------- Öffentliche Seite für den Kunden
SEITE = ('<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>Preisanpassung</title>'
         '<link rel="stylesheet" href="/static/css/ci-schrift.css"><style>body{{font:17px/1.55 MXText,system-ui,sans-serif;max-width:560px;margin:8vh auto;padding:0 18px;color:#0C2128}}textarea{{width:100%;min-height:90px;font:inherit}}'
         'button{{font:inherit;padding:10px 16px;border-radius:4px;border:1px solid #045268;background:#045268;color:#fff;cursor:pointer;margin-right:8px}}button.s{{background:#fff;color:#045268}}</style></head><body>{inhalt}</body></html>')
KOPF = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer"}


def _lade(cur, token: str):
    cur.execute("""SELECT k.*, p.prozent, coalesce(k.wirksam_ab, p.wirksam_ab) AS wirksam_ab, p.text, p.status, f.firma FROM preisaenderung_kunden k JOIN preisaenderungen p ON p.id = k.preisaenderung_id
                   JOIN kunden f ON f.id = k.kunden_id WHERE k.token=%s""", (token,))
    return cur.fetchone()


def _ansicht(r: dict, meldung: str = "") -> HTMLResponse:
    s = r["status"]
    if s in ("entwurf", "abgebrochen"):
        return HTMLResponse(SEITE.format(inhalt="<p>Diese Preisanpassung ist nicht (mehr) aktiv.</p>"), 404, KOPF)
    teil = (f"<h1>Preisanpassung zum {r['wirksam_ab']:%d.%m.%Y}</h1><p>{escape(r['firma'])}</p>"
            f"<p>Ihr monatlicher Betrag ändert sich von <b>{euro(r['alt_cent'])}</b> auf <b>{euro(r['neu_cent'])}</b> ({str(float(r['prozent'])).replace('.', ',')} %).</p>"
            + ("<p>Feste Positionen Ihrer wiederkehrenden Abrechnung:</p><ul>" + "".join(f"<li>{escape(pl['titel'])}: {escape(x['text'])}: {euro(x['alt_cent'])} auf {euro(x['neu_cent'])}</li>" for pl in r["plan_stand"] for x in pl["positionen"]) + "</ul>" if r.get("plan_stand") else "")
            + (f"<p>{escape(r['text'])}</p>" if r["text"].strip() else "") + (f"<p><b>{escape(meldung)}</b></p>" if meldung else ""))
    if r["widerspruch_am"]:
        teil += "<p>Ihr Einwand wurde an uns übermittelt. Wir melden uns bei Ihnen. Bis dahin wird der Preis nicht geändert.</p>"
    elif s == "angekuendigt":
        teil += ('<form method="post"><p><button name="aktion" value="ok">Zur Kenntnis genommen</button></p>'
                 '<p>Einverstanden sind Sie nicht? Schreiben Sie uns kurz, warum:</p><textarea name="text" maxlength="1500"></textarea>'
                 '<p><button class="s" name="aktion" value="widerspruch">Einwand senden</button></p></form>')
    return HTMLResponse(SEITE.format(inhalt=teil), 200, KOPF)


@public.get("/preis/{token}", include_in_schema=False)
def preis_ansicht(token: str, request: Request):
    rate_limit("preisseite:" + client_ip(request), 60, 300)
    if not (24 <= len(token) <= 64):
        return HTMLResponse(SEITE.format(inhalt="<p>Dieser Link ist ungültig.</p>"), 404, KOPF)
    with tx("system") as cur:
        r = _lade(cur, token)
        if not r:
            return HTMLResponse(SEITE.format(inhalt="<p>Dieser Link ist ungültig.</p>"), 404, KOPF)
        cur.execute("UPDATE preisaenderung_kunden SET gelesen_am=coalesce(gelesen_am, now()) WHERE token=%s", (token,))
    return _ansicht(r)


@public.post("/preis/{token}", include_in_schema=False)
def preis_antwort(token: str, request: Request, aktion: str = Form(""), text: str = Form("")):
    rate_limit("preisseite-post:" + client_ip(request), 20, 600)
    if not (24 <= len(token) <= 64):
        return HTMLResponse(SEITE.format(inhalt="<p>Dieser Link ist ungültig.</p>"), 404, KOPF)
    with tx("system") as cur:
        r = _lade(cur, token)
        if not r or r["status"] != "angekuendigt":
            return HTMLResponse(SEITE.format(inhalt="<p>Dieser Link ist nicht mehr aktiv.</p>"), 404, KOPF)
        if aktion == "widerspruch" and not r["widerspruch_am"] and not r["angewendet_am"]:
            cur.execute("UPDATE preisaenderung_kunden SET widerspruch_am=now(), widerspruch_text=%s, gelesen_am=coalesce(gelesen_am, now()) WHERE token=%s", (text.strip()[:1500], token))
            ids = push.admins(cur)
            r = _lade(cur, token)
            push.senden(ids, "Einwand zur Preisanpassung", f"{r['firma']} widerspricht der Preisanpassung zum {r['wirksam_ab']:%d.%m.%Y}.", "/admin#preise", "preis")
            return _ansicht(r, "Danke, Ihr Einwand ist bei uns eingegangen.")
        if aktion == "ok":
            cur.execute("UPDATE preisaenderung_kunden SET gelesen_am=coalesce(gelesen_am, now()) WHERE token=%s", (token,))
            return _ansicht(r, "Danke, wir haben Ihre Bestätigung vermerkt.")
    return _ansicht(r)


# ---------------------------------------------------------------- Job
def _verteilen(bs: list, prozent, ziel_neu: int) -> list:
    """Verteilt die angekündigte Erhöhung (Prozent auf den gezahlten Betrag, E05) auf die Buchungen: Rabatt bleibt, der Listenpreis steigt um die Erhöhung.
    Die Summe der neuen Beträge entspricht genau dem angekündigten Betrag (Rundungsrest auf die letzte Buchung)."""
    netto = [int(b["monatlich_cent"]) - int(b["rabatt_cent"]) for b in bs]
    neu = [neu_preis(n, prozent) for n in netto]
    if neu:
        neu[-1] += ziel_neu - sum(neu)
    return neu


def anwenden(cfg=None) -> int:
    """Täglich: Preisänderungen anwenden, deren Stichtag für den jeweiligen Kunden erreicht ist.
    Regel (E05): Prozent auf den tatsächlich gezahlten Betrag (Listenpreis minus Rabatt); der Rabatt bleibt, der neue Betrag ist genau der angekündigte.
    Je Kunde eine Transaktion mit Zeilensperre (E13): parallele Läufe wenden nie doppelt an. Kunden ohne zugestellte Ankündigung bleiben offen (E06)."""
    n = 0
    with tx("system") as cur:
        cur.execute("SELECT id, prozent FROM preisaenderungen WHERE status='angekuendigt'")
        offen = cur.fetchall()
    for p in offen:
        with tx("system") as cur:
            cur.execute("""SELECT k.kunden_id FROM preisaenderung_kunden k JOIN preisaenderungen pa ON pa.id = k.preisaenderung_id JOIN kunden f ON f.id = k.kunden_id
                           WHERE k.preisaenderung_id=%s AND k.angewendet_am IS NULL AND k.widerspruch_am IS NULL AND k.ausgenommen_am IS NULL AND k.benachrichtigt_am IS NOT NULL
                             AND f.status = 'aktiv' AND coalesce(k.wirksam_ab, pa.wirksam_ab) <= current_date""", (p["id"],))
            kandidaten = [r["kunden_id"] for r in cur.fetchall()]
        for kid in kandidaten:
            with tx("system") as cur:
                cur.execute("""SELECT k.alt_cent, k.neu_cent, k.plan_stand FROM preisaenderung_kunden k JOIN preisaenderungen pa ON pa.id = k.preisaenderung_id JOIN kunden f ON f.id = k.kunden_id
                               WHERE k.preisaenderung_id=%s AND k.kunden_id=%s AND k.angewendet_am IS NULL AND k.widerspruch_am IS NULL AND k.ausgenommen_am IS NULL
                                 AND k.benachrichtigt_am IS NOT NULL AND f.status = 'aktiv' AND coalesce(k.wirksam_ab, pa.wirksam_ab) <= current_date
                               FOR UPDATE OF k""", (p["id"], kid))
                k = cur.fetchone()
                if not k:
                    continue                    # ein paralleler Lauf war schneller oder die Voraussetzung ist entfallen
                cur.execute("SELECT id, monatlich_cent, rabatt_cent, staffel FROM buchungen WHERE kunden_id=%s AND status='aktiv' AND monatlich_cent > 0 ORDER BY id FOR UPDATE", (kid,))
                bs = cur.fetchall()
                heute_netto = sum(int(b["monatlich_cent"]) - int(b["rabatt_cent"]) for b in bs)
                if heute_netto != int(k["alt_cent"]):
                    cur.execute("UPDATE preisaenderung_kunden SET klaerung=%s WHERE preisaenderung_id=%s AND kunden_id=%s",
                                (f"Beträge seit der Ankündigung geändert (angekündigt {euro(int(k['alt_cent']))}, aktuell {euro(heute_netto)}). Bitte neu ankündigen oder begründet ausnehmen.", p["id"], kid))
                    continue
                aktuell = plan_stand(cur, kid, p["prozent"])
                if (aktuell or []) != (k["plan_stand"] or []):
                    cur.execute("UPDATE preisaenderung_kunden SET klaerung=%s WHERE preisaenderung_id=%s AND kunden_id=%s",
                                ("Feste Positionen der Abrechnungspläne weichen von der Ankündigung ab. Bitte neu ankündigen oder begründet ausnehmen.", p["id"], kid))
                    continue
                neu = _verteilen(bs, p["prozent"], int(k["neu_cent"]))
                for b, nn in zip(bs, neu):
                    alt_m = int(b["monatlich_cent"]); neu_m = alt_m + (nn - (alt_m - int(b["rabatt_cent"])))
                    st = staffel.skaliert(b["staffel"], lambda c, a=alt_m, z=neu_m: int((Decimal(c) * z / a).quantize(Decimal(1), rounding=ROUND_HALF_UP)))
                    cur.execute("UPDATE buchungen SET monatlich_cent=%s, staffel=%s::jsonb WHERE id=%s", (neu_m, json.dumps(st) if st else None, b["id"]))
                cur.execute("SELECT id, positionen FROM abrechnungsplaene WHERE kunden_id=%s AND NOT aus_buchungen AND aktiv FOR UPDATE", (kid,))
                for pl in cur.fetchall():
                    pos = [{**x, "preis_cent": neu_preis(int(x["preis_cent"]), p["prozent"])} for x in pl["positionen"]]
                    cur.execute("UPDATE abrechnungsplaene SET positionen=%s::jsonb WHERE id=%s", (json.dumps(pos), pl["id"]))
                cur.execute("UPDATE preisaenderung_kunden SET angewendet_am=now(), klaerung=NULL WHERE preisaenderung_id=%s AND kunden_id=%s", (p["id"], kid))
                cur.execute("INSERT INTO audit_log (kunden_id, aktion, details) VALUES (%s,'preisaenderung_angewendet',%s::jsonb)", (kid, json.dumps({"prozent": float(p["prozent"]), "alt_cent": int(k["alt_cent"]), "neu_cent": int(k["neu_cent"])})))
                n += 1
        with tx("system") as cur:
            # E06: abgeschlossen ist die Änderung erst, wenn jeder aktive Empfänger angewendet, widersprochen hat oder begründet ausgenommen ist
            cur.execute("""SELECT count(*) AS offen FROM preisaenderung_kunden k JOIN kunden f ON f.id = k.kunden_id
                           WHERE k.preisaenderung_id=%s AND k.angewendet_am IS NULL AND k.widerspruch_am IS NULL AND k.ausgenommen_am IS NULL AND f.status = 'aktiv'""", (p["id"],))
            if cur.fetchone()["offen"] == 0:
                cur.execute("UPDATE preisaenderungen SET status='angewendet', angewendet_am=now() WHERE id=%s AND status='angekuendigt' RETURNING id", (p["id"],))
                if cur.fetchone():
                    cur.execute("SELECT count(*) AS n FROM preisaenderung_kunden WHERE preisaenderung_id=%s AND widerspruch_am IS NOT NULL AND angewendet_am IS NULL", (p["id"],))
                    w = cur.fetchone()["n"]
                    ids = push.admins(cur)
                    push.senden(ids, "Preisanpassung angewendet", "Die Preise wurden angepasst" + (f"; {w} Kunde(n) mit Einwand blieben unverändert." if w else "."), "/admin#preise", "preis")
    return n
