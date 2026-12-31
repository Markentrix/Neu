"""Closer: Lead abgeben, automatische Neuverteilung, Abwesenheit, Abschluss melden.
Die Neuverteilung ist standardmäßig aus (Admin → Einstellungen → „Übergabe an Closer“), weil sie bestimmt, wer die Closer-Provision bekommt.
Wer den Lead beim Abschluss hat, bekommt die Closer-Anteile nach den bestehenden Regeln; an den Provisionsregeln ändert dieses Modul nichts."""
import json
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from . import closerablauf, closerzeiten, einstellungen, push, terminpruefung
from .db import tx
from .routes_buchung import TZ, lesen as buchung_lesen, mail_nach_uebergabe
from .routes_zusammenarbeit import admin_empfaenger
from .security import audit, require_admin, require_vertrieb

router = APIRouter(prefix="/api/vertrieb")
admin = APIRouter(prefix="/api/admin/einstellungen")
auswertung_router = APIRouter(prefix="/api/admin/vertrieb")
STANDARD = {"aktiv": False, "stunden": 6, "stunden_dringend": 2, "gewichtet": False}
GRUENDE = {"zeit": "keine Zeit", "urlaub": "Urlaub oder abwesend", "krank": "krank", "sonstiges": "sonstiger Grund"}
ABG = list(closerablauf.ABGESCHLOSSEN)


def einstellung(cur) -> dict:
    return {**STANDARD, **(einstellungen.lesen(cur, "closer_verteilung") or {})}


def _abwesend(cur, pid, tag) -> bool:
    cur.execute("SELECT 1 FROM vertriebspartner WHERE id=%s AND abwesend_von IS NOT NULL AND abwesend_bis IS NOT NULL AND %s::date BETWEEN abwesend_von AND abwesend_bis", (str(pid), tag))
    return bool(cur.fetchone())


def kandidaten(cur, lid, ausser: list, termin) -> list:
    """Aktive Closer, die nicht in `ausser` stehen, am Tag des Gesprächs (sonst heute) nicht abwesend und zur Gesprächszeit frei sind. Wenigste offene Leads zuerst."""
    tag = termin["start"].astimezone(TZ).date() if termin else date.today()
    cur.execute("""SELECT v.id, v.name, v.email, v.sperrzeiten, (SELECT count(*) FROM leads x WHERE x.closer_id = v.id AND x.status <> ALL(%(abg)s)) AS offen,
                          (SELECT count(*) FROM leads x WHERE x.closer_id = v.id AND x.status = 'gewonnen' AND x.closer_zugeteilt_am > now() - interval '365 days') AS gewonnen,
                          (SELECT count(*) FROM leads x WHERE x.closer_id = v.id AND x.status IN ('gewonnen','verloren') AND x.closer_zugeteilt_am > now() - interval '365 days') AS entschieden
                   FROM vertriebspartner v
                   WHERE v.status = 'aktiv' AND v.unterrolle IN ('closer','beides') AND v.id <> ALL(%(ausser)s::uuid[])
                     AND EXISTS (SELECT 1 FROM benutzer b WHERE b.vertriebspartner_id = v.id AND b.aktiv AND b.passwort_hash IS NOT NULL)
                     AND NOT (v.abwesend_von IS NOT NULL AND v.abwesend_bis IS NOT NULL AND %(tag)s::date BETWEEN v.abwesend_von AND v.abwesend_bis)
                     AND (%(von)s::timestamptz IS NULL OR NOT EXISTS (SELECT 1 FROM gespraechstermine g WHERE g.closer_id = v.id AND g.status = 'gebucht' AND g.lead_id <> %(lid)s
                          AND tstzrange(g.start, g.ende) && tstzrange(%(von)s::timestamptz, %(bis)s::timestamptz)))
                   ORDER BY offen, v.name""", {"abg": ABG, "ausser": [str(a) for a in ausser if a], "tag": tag, "lid": str(lid),
                                              "von": termin["start"] if termin else None, "bis": termin["ende"] if termin else None})
    kand = [k for k in cur.fetchall() if not (termin and closerzeiten.gesperrt(k["sperrzeiten"], termin["start"], termin["ende"]))]
    if einstellung(cur)["gewichtet"]:
        # Wer öfter abschließt, bekommt etwas mehr Leads: die Last zählt weniger, je höher die Quote (zu wenige Fälle: neutral 30 %)
        def last(k):
            quote = k["gewonnen"] / k["entschieden"] if k["entschieden"] >= 5 else 0.3
            return (k["offen"] + 1) / (0.5 + quote)
        kand.sort(key=lambda k: (last(k), k["name"]))
    return kand


def weitergeben(cur, l: dict, art: str, grund: str | None, user: dict | None, suchen: bool = True) -> dict:
    """Gibt den Lead an den nächsten freien Closer. Rückgabe: {"neu": …|None, "meldungen": [...], "mail": …|None}. Ohne Kandidat: Aufgabe und Meldung an Markentrix."""
    lid, alt = str(l["id"]), l["closer_id"]
    cur.execute("SELECT name FROM vertriebspartner WHERE id=%s", (alt,))
    alt_name = (cur.fetchone() or {}).get("name") or "Closer"
    cur.execute("SELECT von_closer FROM closer_wechsel WHERE lead_id=%s", (lid,))
    ausser = [r["von_closer"] for r in cur.fetchall()] + [alt, l["vertriebspartner_id"]]
    cur.execute("SELECT id, start, ende FROM gespraechstermine WHERE lead_id=%s AND status='gebucht' AND start > now() ORDER BY start LIMIT 1", (lid,))
    termin = cur.fetchone()
    cur.execute("INSERT INTO closer_wechsel (lead_id, von_closer, art, grund) VALUES (%s,%s,%s,%s)", (lid, alt, art, grund))
    terminpruefung.sperre(cur)
    kand = kandidaten(cur, lid, ausser, termin) if suchen else []
    kand = [k for k in kand if not terminpruefung.konflikte(cur, lid, k["id"])]      # N07: alle künftigen Gespräche, Überschneidung und Kapazität, nicht nur das erste
    meld, firma = [], l["firma"]
    if not kand:
        if art == "abgelehnt":
            cur.execute("UPDATE leads SET closer_id=NULL, closer_zugeteilt_am=NULL WHERE id=%s", (lid,))
            closerablauf.termin_zuordnen(cur, lid)
        cur.execute("INSERT INTO aufgaben (titel, beschreibung, quelle, auto_schluessel) VALUES (%s,%s,'auto',%s) ON CONFLICT (auto_schluessel) DO NOTHING",
                    (f"Closer gesucht: {firma[:80]}", f"{alt_name} {'hat den Lead abgelehnt' if art == 'abgelehnt' else 'hat nicht reagiert'}, und es ist kein anderer Closer frei. Bitte im Lead einen Closer zuteilen oder den Termin verschieben.",
                     f"closer-gesucht-{lid}-{alt}"))
        meld.append((push.admins(cur), "Closer gesucht", f"{firma}: Kein Closer frei. Bitte zuteilen.", "/admin#leads", f"closer-gesucht-{lid}"))
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,%s)", (lid, f"Kein anderer Closer zugeteilt ({alt_name}: {GRUENDE.get(grund, grund or art)}). Markentrix wurde informiert.", user["email"] if user else "automatisch"))
        return {"neu": None, "meldungen": meld, "mail": None}
    neu = kand[0]
    cur.execute("UPDATE leads SET closer_id=%s, closer_zugeteilt_am=now(), closer_gesehen_am=NULL, uebergabe_erinnert=false, uebergabe_status=NULL, uebergabe_rueckfrage=NULL WHERE id=%s", (neu["id"], lid))
    if l.get("kunden_id"):
        cur.execute("UPDATE kunden SET closer_id=%s WHERE id=%s", (neu["id"], l["kunden_id"]))
    termine = closerablauf.termin_zuordnen(cur, lid)
    warum = {"abgelehnt": f"hat abgelehnt ({GRUENDE.get(grund, 'ohne Grund')})", "keine_reaktion": "hat nicht reagiert", "abwesend": "ist abwesend"}[art]
    cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,%s)", (lid, f"Closer gewechselt: {alt_name} {warum}. Neu: {neu['name']}.", user["email"] if user else "automatisch"))
    audit(cur, user, "closer_gewechselt", None, {"lead": lid, "von": str(alt), "an": str(neu["id"]), "art": art})
    zusatz = " Das Gespräch liegt jetzt in deinem Kalender." if termine else ""
    meld.append((push.partner(cur, neu["id"]), "Neue Übergabe", f"{firma}: Der Lead wurde dir zugeteilt ({alt_name} {warum}).{zusatz}", f"/vertrieb#lead/{lid}", f"uebergabe-{lid}"))
    if art != "abgelehnt":
        meld.append((push.partner(cur, alt), "Lead weitergegeben", f"{firma}: Der Lead geht an {neu['name']}" + (", weil du nicht reagiert hast." if art == "keine_reaktion" else ", weil du abwesend bist."), f"/vertrieb#lead/{lid}", f"wechsel-{lid}"))
    if l["vertriebspartner_id"]:
        meld.append((push.partner(cur, l["vertriebspartner_id"]), "Closer gewechselt", f"{firma}: Jetzt führt {neu['name']} das Gespräch (vorher {alt_name}).", f"/vertrieb#lead/{lid}", f"wechsel-{lid}"))
    mail = None
    cur.execute("SELECT name FROM vertriebspartner WHERE id=%s", (l["vertriebspartner_id"],))
    setter = (cur.fetchone() or {}).get("name") or ""
    if termine:
        cur.execute("SELECT id, start, ende, name, email, telefon, nachricht, token FROM gespraechstermine WHERE lead_id=%s AND status='gebucht' AND start > now() ORDER BY start LIMIT 1", (lid,))
        g = cur.fetchone()
        from . import videolink
        ort = videolink.ort(cur, buchung_lesen(cur)["ort"], lid)
        cur.execute("SELECT 1 FROM lead_aktivitaeten WHERE lead_id=%s AND art='mail_gesendet' AND inhalt LIKE 'Mail an den Kunden:%%'", (lid,))
        kunde_wusste = bool(cur.fetchone())
        cur.execute("SELECT email, abgemeldet FROM leads WHERE id=%s", (lid,))
        le = cur.fetchone()
        kunde = bool(kunde_wusste and (le["email"] or "").strip() and not le["abgemeldet"])   # nur wenn der Kunde schon einen Namen genannt bekam: Korrektur
        if kunde:
            cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'mail_gesendet',%s,%s)", (lid, f"Mail an den Kunden: {neu['name']} führt das Gespräch (Closer gewechselt)", "automatisch"))
        mail = (g, ort, {"id": neu["id"], "name": neu["name"], "email": neu["email"]}, firma, lid, setter, kunde)
    return {"neu": neu, "meldungen": meld, "mail": mail}


def _senden(res: dict):
    for ids, titel, text, link, tag in res["meldungen"]:
        push.senden(ids, titel, text, link, tag)
    if res["mail"] and res["mail"][2].get("email"):
        mail_nach_uebergabe(*res["mail"])


class AbgebenIn(BaseModel):
    grund: str = Field(default="sonstiges", max_length=20)


@router.post("/leads/{lid}/closer-abgeben")
def abgeben(lid: str, d: AbgebenIn, bg: BackgroundTasks, user: dict = Depends(require_vertrieb)):
    """Der Closer sagt: Ich kann das nicht übernehmen. Der Lead geht an den nächsten freien Closer, sonst bekommt Markentrix eine Aufgabe."""
    if d.grund not in GRUENDE:
        raise HTTPException(400, "Unbekannter Grund.")
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        try:
            cur.execute("SELECT * FROM leads WHERE id=%s AND closer_id=%s", (lid, pid))
        except Exception:
            raise HTTPException(404, "Lead nicht gefunden.")
        l = cur.fetchone()
        if not l:
            raise HTTPException(404, "Das ist nicht dein Lead als Closer.")
        if l["status"] in ABG:
            raise HTTPException(400, "Dieser Lead ist abgeschlossen oder gesperrt.")
        res = weitergeben(cur, l, "abgelehnt", d.grund, user, suchen=einstellung(cur)["aktiv"])
    bg.add_task(_senden, res)
    return {"ok": True, "neu": res["neu"]["name"] if res["neu"] else None}


class AbwesenheitIn(BaseModel):
    von: date | None = None
    bis: date | None = None


@router.get("/abwesenheit")
def abwesenheit_lesen(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        cur.execute("SELECT abwesend_von, abwesend_bis FROM vertriebspartner WHERE id=%s", (user["vertriebspartner_id"],))
        r = cur.fetchone() or {}
    heute = date.today()
    von, bis = r.get("abwesend_von"), r.get("abwesend_bis")
    return {"von": von.isoformat() if von else None, "bis": bis.isoformat() if bis else None, "aktiv": bool(von and bis and bis >= heute)}


@router.put("/abwesenheit")
def abwesenheit_setzen(d: AbwesenheitIn, user: dict = Depends(require_vertrieb)):
    if (d.von is None) != (d.bis is None):
        raise HTTPException(400, "Bitte Beginn und Ende angeben (oder beides leer lassen).")
    if d.von and (d.bis < d.von or (d.bis - d.von).days > 120):
        raise HTTPException(400, "Das Ende muss nach dem Beginn liegen, höchstens 120 Tage.")
    with tx("system") as cur:
        cur.execute("UPDATE vertriebspartner SET abwesend_von=%s, abwesend_bis=%s WHERE id=%s", (d.von, d.bis, user["vertriebspartner_id"]))
        audit(cur, user, "abwesenheit_gesetzt", None, {"von": str(d.von), "bis": str(d.bis)})
    return {"ok": True}


@router.get("/sperrzeiten")
def sperrzeiten_lesen(user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        cur.execute("SELECT sperrzeiten FROM vertriebspartner WHERE id=%s", (user["vertriebspartner_id"],))
        z = (cur.fetchone() or {}).get("sperrzeiten") or []
    return {"sperrzeiten": z, "text": [closerzeiten.beschreibung(e) for e in z]}


class SperrzeitenIn(BaseModel):
    sperrzeiten: list[dict] = Field(default_factory=list, max_length=14)


@router.put("/sperrzeiten")
def sperrzeiten_setzen(d: SperrzeitenIn, user: dict = Depends(require_vertrieb)):
    try:
        z = closerzeiten.pruefen(d.sperrzeiten)
    except ValueError as e:
        raise HTTPException(400, str(e))
    with tx("system") as cur:
        cur.execute("UPDATE vertriebspartner SET sperrzeiten=%s::jsonb WHERE id=%s", (json.dumps(z), user["vertriebspartner_id"]))
        audit(cur, user, "sperrzeiten_gesetzt", None, {"anzahl": len(z)})
    return {"ok": True}


class AbschlussIn(BaseModel):
    notiz: str | None = Field(default=None, max_length=500)


@router.post("/leads/{lid}/abschluss-melden")
def abschluss_melden(lid: str, d: AbschlussIn, user: dict = Depends(require_vertrieb)):
    """„Kunde sagt Ja“: Markentrix bekommt eine Aufgabe und eine Meldung, legt den Kunden an und rechnet ab. Der Status ändert sich dadurch nicht."""
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        try:
            cur.execute("SELECT id, firma, status FROM leads WHERE id=%s AND (vertriebspartner_id=%s OR closer_id=%s)", (lid, pid, pid))
        except Exception:
            raise HTTPException(404, "Lead nicht gefunden.")
        l = cur.fetchone()
        if not l:
            raise HTTPException(404, "Lead nicht gefunden.")
        if l["status"] in ("gewonnen", "gesperrt", "consent_ausstehend", "tot", "verloren"):
            raise HTTPException(400, "Für diesen Lead kann kein Abschluss gemeldet werden.")
        cur.execute("SELECT name FROM vertriebspartner WHERE id=%s", (pid,))
        wer = (cur.fetchone() or {}).get("name") or "Der Vertriebler"
        cur.execute("INSERT INTO aufgaben (titel, beschreibung, zustaendig, quelle, auto_schluessel) VALUES (%s,%s,%s,'auto',%s) ON CONFLICT (auto_schluessel) DO NOTHING",
                    (f"Abschluss melden: {l['firma'][:80]}", f"{wer} meldet: Der Kunde sagt Ja. {(d.notiz or '').strip()} Bitte Kunden anlegen (Admin → Leads → Zum Kunden machen) und Vertrag bzw. Angebot prüfen.".strip(), admin_empfaenger(cur), f"abschluss-{lid}"))
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,%s)", (lid, "Abschluss gemeldet: Kunde sagt Ja. Markentrix legt ihn an." + (f" {d.notiz.strip()}" if d.notiz and d.notiz.strip() else ""), user["email"]))
        audit(cur, user, "abschluss_gemeldet", None, {"lead": lid})
        ids = push.admins(cur)
        firma = l["firma"]
    push.senden(ids, "Abschluss gemeldet", f"{wer}: {firma} sagt Ja. Bitte Kunden anlegen.", "/admin#leads", f"abschluss-{lid}")
    return {"ok": True}


# ---- Einstellung (Admin)
class VerteilungIn(BaseModel):
    aktiv: bool
    stunden: int = Field(default=6, ge=1, le=48)
    stunden_dringend: int = Field(default=2, ge=1, le=24)
    gewichtet: bool = False


@admin.get("/closer-verteilung")
def verteilung_lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return einstellung(cur)


@admin.put("/closer-verteilung")
def verteilung_speichern(d: VerteilungIn, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "closer_verteilung", d.model_dump())
        audit(cur, user, "einstellungen_closer_verteilung", None, d.model_dump())
    return {"ok": True}


# ---- Job
def _arbeitsstunden(seit: datetime, jetzt: datetime) -> int:
    """Stunden zwischen zwei Zeitpunkten, die zwischen 8 und 20 Uhr (Berlin) liegen: Nachts läuft die Wartezeit nicht."""
    n, t = 0, seit.astimezone(TZ)
    ende = jetzt.astimezone(TZ)
    while t < ende and n < 500:
        if 8 <= t.hour < 20:
            n += 1
        t += timedelta(hours=1)
    return n


def auto_lauf(stunde: int | None = None, jetzt: datetime | None = None):
    """Jede Minute (8 bis 20 Uhr): Übergabe nicht angesehen und Wartezeit abgelaufen (oder Closer abwesend) → nächster Closer. Nur wenn eingeschaltet."""
    jetzt = jetzt or datetime.now(timezone.utc)
    if not 8 <= (jetzt.astimezone(TZ).hour if stunde is None else stunde) < 20:
        return
    ergebnisse = []
    with tx("system") as cur:
        e = einstellung(cur)
        cur.execute("""UPDATE aufgaben a SET status='erledigt', erledigt_am=now(), erledigt_von='automatik' WHERE a.status='offen' AND a.auto_schluessel LIKE 'uebergabe-offen-%%'
                         AND NOT EXISTS (SELECT 1 FROM leads l WHERE a.auto_schluessel = 'uebergabe-offen-' || l.id || '-' || l.closer_id AND l.closer_gesehen_am IS NULL AND l.closer_id IS NOT NULL)""")
        if not e["aktiv"]:
            meldungen = _markentrix_melden(cur, e, jetzt)
            if meldungen:
                with tx("system") as c2:
                    ids = push.admins(c2)
                for titel, text, lid in meldungen:
                    push.senden(ids, titel, text, "/admin#lead/" + lid, "uebergabe-offen-" + lid)
            return
        cur.execute("""SELECT l.*, (SELECT min(g.start) FROM gespraechstermine g WHERE g.lead_id = l.id AND g.status = 'gebucht' AND g.start > now()) AS termin_am FROM leads l
                       WHERE l.closer_id IS NOT NULL AND l.closer_gesehen_am IS NULL AND l.closer_zugeteilt_am IS NOT NULL AND l.status <> ALL(%s)
                         AND NOT EXISTS (SELECT 1 FROM closer_wechsel w WHERE w.lead_id = l.id AND w.von_closer = l.closer_id) LIMIT 50""", (ABG,))
        for l in cur.fetchall():
            dringend = bool(l["termin_am"] and l["termin_am"] - jetzt < timedelta(hours=24))
            grenze = e["stunden_dringend"] if dringend else e["stunden"]
            abwesend = _abwesend(cur, l["closer_id"], date.today())
            if abwesend or _arbeitsstunden(l["closer_zugeteilt_am"], jetzt) >= grenze:
                ergebnisse.append(weitergeben(cur, l, "abwesend" if abwesend else "keine_reaktion", None, None))
    for r in ergebnisse:
        _senden(r)


def _markentrix_melden(cur, e: dict, jetzt: datetime) -> list:
    """Stufe „Markentrix“: Ist die automatische Verteilung aus und hat der Closer die Übergabe nach der Wartezeit noch nicht geöffnet, bekommt Markentrix eine Aufgabe und eine Meldung (einmal je Closer und Lead)."""
    cur.execute("""SELECT l.id, l.firma, l.closer_id, l.closer_zugeteilt_am, v.name AS closer, (SELECT min(g.start) FROM gespraechstermine g WHERE g.lead_id = l.id AND g.status = 'gebucht' AND g.start > now()) AS termin_am
                   FROM leads l JOIN vertriebspartner v ON v.id = l.closer_id WHERE l.closer_gesehen_am IS NULL AND l.closer_zugeteilt_am IS NOT NULL AND l.status <> ALL(%s) LIMIT 50""", (ABG,))
    neu = []
    for l in cur.fetchall():
        dringend = bool(l["termin_am"] and l["termin_am"] - jetzt < timedelta(hours=24))
        if _arbeitsstunden(l["closer_zugeteilt_am"], jetzt) < (e["stunden_dringend"] if dringend else e["stunden"]):
            continue
        titel = f"Übergabe offen: {l['firma']}"
        cur.execute("""INSERT INTO aufgaben (titel, beschreibung, quelle, auto_schluessel) VALUES (%s,%s,'auto',%s) ON CONFLICT (auto_schluessel) DO NOTHING RETURNING id""",
                    (titel[:200], f"{l['closer']} hat die Übergabe nach der Wartezeit noch nicht geöffnet. Bitte nachfragen oder im Lead einen anderen Closer zuteilen.", f"uebergabe-offen-{l['id']}-{l['closer_id']}"))
        if cur.fetchone():
            neu.append((titel, f"{l['closer']} hat die Übergabe noch nicht geöffnet.", str(l["id"])))
    return neu


# ---- Zuteilung zurücknehmen (Admin)
@auswertung_router.get("/leads/{lid}/closer-wechsel")
def closer_wechsel_liste(lid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("""SELECT w.id, w.art, w.grund, w.erstellt_am, w.von_closer, v.name AS von_name FROM closer_wechsel w LEFT JOIN vertriebspartner v ON v.id = w.von_closer
                       WHERE w.lead_id = %s ORDER BY w.erstellt_am DESC LIMIT 10""", (lid,))
        return {"wechsel": cur.fetchall()}


@auswertung_router.post("/leads/{lid}/closer-zurueck")
def closer_zurueck(lid: str, user: dict = Depends(require_admin)):
    """Nimmt den letzten Closer-Wechsel zurück (z. B. versehentlich abgegeben): der frühere Closer bekommt den Lead und das Gespräch wieder, die Wartezeit beginnt neu."""
    with tx("admin") as cur:
        cur.execute("SELECT id, firma, vertriebspartner_id, kunden_id FROM leads WHERE id=%s", (lid,))
        l = cur.fetchone()
        if not l:
            raise HTTPException(404, "Lead nicht gefunden.")
        cur.execute("SELECT w.id, w.von_closer, v.name, v.status, v.unterrolle FROM closer_wechsel w JOIN vertriebspartner v ON v.id = w.von_closer WHERE w.lead_id=%s ORDER BY w.erstellt_am DESC LIMIT 1", (lid,))
        w = cur.fetchone()
        if not w:
            raise HTTPException(400, "Für diesen Lead gibt es keinen Wechsel zum Zurücknehmen.")
        if w["status"] != "aktiv" or w["unterrolle"] == "setter":
            raise HTTPException(400, f"{w['name']} ist nicht mehr als Closer aktiv. Bitte einen Closer von Hand zuteilen.")
        if str(l["vertriebspartner_id"] or "") == str(w["von_closer"]):
            raise HTTPException(400, "Setter und Closer wären dieselbe Person.")
        terminpruefung.pruefen(cur, lid, w["von_closer"])       # N07: der frühere Closer muss die Gespräche heute noch übernehmen können
        cur.execute("UPDATE leads SET closer_id=%s, closer_zugeteilt_am=now(), closer_gesehen_am=NULL, uebergabe_erinnert=false, uebergabe_status=NULL, uebergabe_rueckfrage=NULL WHERE id=%s", (w["von_closer"], lid))
        cur.execute("DELETE FROM closer_wechsel WHERE id=%s", (w["id"],))
        if l["kunden_id"]:
            cur.execute("UPDATE kunden SET closer_id=%s WHERE id=%s", (w["von_closer"], l["kunden_id"]))
        closerablauf.termin_zuordnen(cur, lid)
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,'admin')", (lid, f"Zuteilung zurückgenommen: {w['name']} ist wieder Closer."))
        audit(cur, user, "closer_zurueck", None, {"lead": lid, "closer": str(w["von_closer"])})
        ids = push.partner(cur, w["von_closer"])
    if ids:
        push.senden(ids, "Neue Übergabe", f"{l['firma']}: Die Zuteilung an dich wurde wieder eingesetzt.", f"/vertrieb#lead/{lid}", f"zurueck-{lid}")
    return {"ok": True, "closer": w["name"]}


# ---- Auswertung je Closer (Admin)
@auswertung_router.get("/closer-auswertung")
def closer_auswertung(user: dict = Depends(require_admin)):
    """Je Closer (letzte 90 Tage): übernommene Leads, geführte Gespräche, Absagen, Ergebnis, Abschlussquote, mittlere Reaktionszeit, abgegebene Leads."""
    with tx("admin") as cur:
        cur.execute("""SELECT v.id, v.name,
              (SELECT count(*) FROM leads l WHERE l.closer_id = v.id AND l.closer_zugeteilt_am > now() - interval '90 days') AS uebernommen,
              (SELECT count(*) FROM gespraechstermine g WHERE g.closer_id = v.id AND g.status = 'gebucht' AND g.start < now() AND g.start > now() - interval '90 days') AS gefuehrt,
              (SELECT count(*) FROM gespraechstermine g WHERE g.closer_id = v.id AND g.status = 'abgesagt' AND g.start > now() - interval '90 days') AS abgesagt,
              (SELECT count(*) FROM leads l WHERE l.closer_id = v.id AND l.status = 'gewonnen' AND l.closer_zugeteilt_am > now() - interval '90 days') AS gewonnen,
              (SELECT count(*) FROM leads l WHERE l.closer_id = v.id AND l.status = 'verloren' AND l.closer_zugeteilt_am > now() - interval '90 days') AS verloren,
              (SELECT round((avg(extract(epoch FROM l.closer_gesehen_am - l.closer_zugeteilt_am)) / 3600)::numeric, 1) FROM leads l
                 WHERE l.closer_id = v.id AND l.closer_gesehen_am IS NOT NULL AND l.closer_zugeteilt_am > now() - interval '90 days' AND l.closer_gesehen_am >= l.closer_zugeteilt_am) AS reaktion_std,
              (SELECT count(*) FROM closer_wechsel w WHERE w.von_closer = v.id AND w.erstellt_am > now() - interval '90 days') AS abgegeben
            FROM vertriebspartner v WHERE v.status = 'aktiv' AND v.unterrolle IN ('closer','beides') ORDER BY v.name""")
        zeilen = cur.fetchall()
    for z in zeilen:
        ent = z["gewonnen"] + z["verloren"]
        z["quote"] = round(100 * z["gewonnen"] / ent) if ent else None
        z["reaktion_std"] = float(z["reaktion_std"]) if z["reaktion_std"] is not None else None
    return {"closer": zeilen, "zeitraum_tage": 90}
