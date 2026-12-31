"""Der Vertriebler bucht für seinen Lead direkt ein Erstgespräch (gleicher Terminpool wie die öffentliche Buchung)."""
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from . import closerablauf, closeruebergabe, closerzeiten, config, gespraechsbogen, kapazitaet, mailer, push, terminpruefung, uebergabe
from .db import tx
from .routes_buchung import EMAIL, TZ, _mails, _slots, lesen, mail_nach_uebergabe, termin_sperre
from .routes_vertrieb import eigener_lead
from .routes_zusammenarbeit import admin_empfaenger
from .security import audit, require_vertrieb

router = APIRouter(prefix="/api/vertrieb")


@router.get("/buchungslink")
def buchungslink(user: dict = Depends(require_vertrieb)):
    return {"link": config.BASE_URL.rstrip("/") + "/buchen"}


def _closer_frei(cur, l):
    """Funktion (tag, start, ende) → ist ein Closer da (nicht abwesend, Gespräch nicht in seiner Sperrzeit)? Hat der Lead einen Closer, zählt nur er; sonst (reiner Setter, es gibt Closer) irgendein aktiver Closer. Ohne Closer im System: immer frei."""
    cur.execute("SELECT id, abwesend_von, abwesend_bis, sperrzeiten FROM vertriebspartner WHERE status='aktiv' AND unterrolle IN ('closer','beides')")
    alle = cur.fetchall()
    if l["closer_id"]:
        alle = [c for c in alle if c["id"] == l["closer_id"]]
    else:
        cur.execute("SELECT unterrolle FROM vertriebspartner WHERE id=%s", (l["vertriebspartner_id"],))
        me = cur.fetchone() or {}
        if me.get("unterrolle") != "setter":      # Setter und Closer in einer Person führt das Gespräch selbst
            return lambda tag, start=None, ende=None: True
    if not alle:
        return lambda tag, start=None, ende=None: True
    return lambda tag, start=None, ende=None: any(not (c["abwesend_von"] and c["abwesend_bis"] and c["abwesend_von"] <= tag <= c["abwesend_bis"])
                                                  and not (start and closerzeiten.gesperrt(c["sperrzeiten"], start, ende)) for c in alle)


@router.get("/leads/{lid}/slots")
def slots(lid: str, user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        l = eigener_lead(cur, lid, user["vertriebspartner_id"])
        ok = bool(EMAIL.match((l["email"] or "").strip().lower()))   # ohne E-Mail keine Bestätigung und Einladung
        c = lesen(cur)
        if not c["aktiv"]:
            return {"aktiv": False, "tage": [], "email_ok": ok}
        tage: dict = {}
        frei = _closer_frei(cur, l)
        for s in _slots(cur, c):
            lokal = s.astimezone(TZ)
            if not frei(lokal.date(), s, s + timedelta(minutes=c["dauer"])):
                continue
            tage.setdefault(lokal.strftime("%Y-%m-%d"), []).append({"start": s.isoformat(), "uhr": lokal.strftime("%H:%M")})
    return {"aktiv": True, "email_ok": ok, "dauer": c["dauer"], "ort": c["ort"], "tage": [{"datum": d, "slots": s} for d, s in tage.items()]}


class TerminIn(BaseModel):
    start: str = Field(max_length=40)
    zugestimmt: bool = False          # der Interessent hat dem Termin und der Bestätigungsmail im Gespräch zugestimmt


@router.post("/leads/{lid}/termin")
def termin_buchen(lid: str, data: TerminIn, bg: BackgroundTasks, user: dict = Depends(require_vertrieb)):
    if not data.zugestimmt:
        raise HTTPException(400, "Bitte bestätigen, dass der Interessent dem Termin zugestimmt hat.")
    try:
        start = datetime.fromisoformat(data.start)
        if start.tzinfo is None:
            raise ValueError
    except ValueError:
        raise HTTPException(400, "Ungültiger Termin.")
    start = start.astimezone(timezone.utc)
    with tx("system") as cur:
        l = eigener_lead(cur, lid, user["vertriebspartner_id"])
        if l["status"] in ("gewonnen", "gesperrt", "consent_ausstehend", "tot", "verloren"):
            raise HTTPException(400, "Für diesen Lead kann kein Termin gebucht werden.")
        cur.execute("SELECT unterrolle FROM vertriebspartner WHERE id=%s", (user["vertriebspartner_id"],))
        me = cur.fetchone()
        if me and me["unterrolle"] == "setter":
            cur.execute("SELECT antworten FROM lead_gespraechsbogen WHERE lead_id=%s", (lid,))
            r = cur.fetchone()
            fehlt = gespraechsbogen.fehlende((r["antworten"] if r else {}) or {})
            if fehlt:
                raise HTTPException(400, "Bitte zuerst die Pflichtfragen beantworten, damit der Closer gut vorbereitet ist. Es fehlt: " + ", ".join(fehlt) + ".")
        email = (l["email"] or "").strip().lower()
        if not EMAIL.match(email):
            raise HTTPException(400, "Bitte zuerst die E-Mail-Adresse des Leads ergänzen (Bestätigung und Kalendereinladung gehen dorthin).")
        termin_sperre(cur)
        c = lesen(cur)
        if not c["aktiv"] or start not in _slots(cur, c):
            raise HTTPException(409, "Dieser Termin ist leider nicht mehr frei. Bitte einen anderen wählen.")
        ende = start + timedelta(minutes=c["dauer"])
        if l["closer_id"] and not kapazitaet.frei_db(cur, start, ende, closer_id=l["closer_id"]):
            raise HTTPException(409, "Der zugeteilte Closer hat zu dieser Zeit schon ein Gespräch. Bitte einen anderen Termin wählen.")
        if not _closer_frei(cur, l)(start.astimezone(TZ).date(), start, ende):
            raise HTTPException(409, "Zu diesem Zeitpunkt ist kein Closer da. Bitte einen anderen Termin wählen.")
        name = (l["ansprechpartner"] or l["firma"]).strip()
        try:
            cur.execute("""INSERT INTO gespraechstermine (start, ende, name, email, telefon, lead_id, token, gebucht_von) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                           RETURNING id, start, ende, name, email, telefon, nachricht, token""", (start, ende, name, email, l["telefon"], lid, secrets.token_urlsafe(24), user["email"]))
        except Exception:
            raise HTTPException(409, "Dieser Termin ist leider nicht mehr frei. Bitte einen anderen wählen.")
        g = cur.fetchone()
        lokal = start.astimezone(TZ)
        cur.execute("UPDATE leads SET status=CASE WHEN status IN ('neu','kontaktiert','antwort') THEN 'termin' ELSE status END, wiedervorlage_am=%s, letzter_kontakt_am=now() WHERE id=%s", (lokal.date(), lid))
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von, ergebnis) VALUES (%s,'termin',%s,%s,'termin')",
                    (lid, "Gespräch gebucht für " + lokal.strftime("%d.%m.%Y %H:%M") + " Uhr (Interessent hat im Gespräch zugestimmt)", user["email"]))
        audit(cur, user, "lead_termin_vertrieb", None, {"lead": lid, "start": start.isoformat()})
        an = [x for x in [admin_empfaenger(cur)] if x]
        ids = push.admins(cur)
        closer = None
        if l["closer_id"] and str(l["closer_id"]) != str(user["vertriebspartner_id"]):   # das Gespräch führt der Closer: sein Kalender, seine Meldung, seine Einladung
            closerablauf.termin_zuordnen(cur, lid)
            closer = closerablauf.closer_von_lead(cur, lid)
            cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'mail_gesendet',%s,%s)", (lid, f"Mail an den Kunden: {closer['name']} führt das Gespräch (steht in der Bestätigung)", "automatisch"))
            closer_ids = push.partner(cur, l["closer_id"])
        from . import videolink
        ort = videolink.ort(cur, c["ort"], lid)
    push.senden(ids, "Neues Gespräch gebucht", f"{user.get('name') or 'Ein Vertriebler'} hat ein Erstgespräch für {l['firma']} gebucht.", "/admin#leads", "buchung")
    if closer:
        push.senden(closer_ids, "Neues Gespräch für dich", f"{l['firma']}: {lokal.strftime('%d.%m.%Y um %H:%M Uhr')}. Übergabe und Fragen stehen im Lead.", f"/vertrieb#lead/{lid}", f"termin-{lid}")
    bg.add_task(_mails, g, ort, an, closer, l["firma"], lid)
    return {"ok": True, "wann": lokal.strftime("%d.%m.%Y um %H:%M Uhr"), "closer": closer["name"] if closer else None}


class UebergabeIn(BaseModel):
    closer_id: str
    zusammenfassung: str = Field(min_length=5, max_length=1000)
    kunde_informieren: bool = False      # Setter hakt an: der Kunde bekommt eine Mail, wer das Gespräch führt


@router.post("/leads/{lid}/uebergabe")
def uebergeben(lid: str, d: UebergabeIn, bg: BackgroundTasks, user: dict = Depends(require_vertrieb)):
    pid = user["vertriebspartner_id"]
    with tx("system") as cur:
        if not closeruebergabe.aktiv(cur):
            raise HTTPException(403, "Die Übergabe an Closer ist nicht eingeschaltet.")
        cur.execute("SELECT unterrolle, name FROM vertriebspartner WHERE id=%s", (pid,))
        me = cur.fetchone()
        if not me or me["unterrolle"] not in ("setter", "beides"):
            raise HTTPException(403, "Nur Setter können Leads übergeben.")
        cur.execute("SELECT id, firma, closer_id, status FROM leads WHERE id=%s AND vertriebspartner_id=%s", (lid, pid))
        l = cur.fetchone()
        if not l:
            raise HTTPException(404, "Lead nicht gefunden.")
        if l["status"] in ("gewonnen", "verloren", "tot", "gesperrt", "consent_ausstehend"):
            raise HTTPException(400, "Dieser Lead ist abgeschlossen oder gesperrt.")
        cur.execute("SELECT name FROM vertriebspartner WHERE id=%s AND status='aktiv' AND unterrolle IN ('closer','beides') AND id<>%s", (d.closer_id, pid))
        c = cur.fetchone()
        if not c:
            raise HTTPException(400, "Dieser Closer ist nicht verfügbar.")
        pruef = uebergabe.pruefung(cur, lid, d.closer_id)
        if pruef["fehlt"]:
            raise HTTPException(422, "Für die Übergabe fehlt noch: " + "; ".join(pruef["fehlt"]) + ".")
        terminpruefung.pruefen(cur, lid, d.closer_id)       # N07: Termin des Leads muss zum Closer passen (Abwesenheit, Sperrzeit, Überschneidung), sonst 409
        cur.execute("UPDATE leads SET closer_id=%s, closer_zugeteilt_am=now(), closer_gesehen_am=NULL, uebergabe_erinnert=false, uebergabe_status='uebergeben', uebergabe_rueckfrage=NULL, uebergabe_status_am=now() WHERE id=%s", (d.closer_id, lid))
        termine = closerablauf.termin_zuordnen(cur, lid)
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,%s)", (lid, f"Übergabe an {c['name']}: {d.zusammenfassung.strip()}", user["email"]))
        ids = push.partner(cur, d.closer_id)
        mail = None
        if termine:
            cur.execute("SELECT id, start, ende, name, email, telefon, nachricht, token FROM gespraechstermine WHERE lead_id=%s AND status='gebucht' AND start > now() ORDER BY start LIMIT 1", (lid,))
            g = cur.fetchone()
            if g:
                from . import videolink
                ort = videolink.ort(cur, lesen(cur)["ort"], lid)
                cur.execute("SELECT email, abgemeldet FROM leads WHERE id=%s", (lid,))
                le = cur.fetchone()
                kunde = bool(d.kunde_informieren and (le["email"] or "").strip() and not le["abgemeldet"])
                mail = (g, ort, closerablauf.closer_von_lead(cur, lid), kunde)
                if kunde:
                    cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'mail_gesendet',%s,%s)", (lid, f"Mail an den Kunden: {c['name']} führt das Gespräch", user["email"]))
        audit(cur, user, "lead_uebergeben", None, {"lead": lid, "closer": d.closer_id, "kunde_informiert": bool(mail and mail[3])})
    push.senden(ids, "Neue Übergabe", f"{me['name']} übergibt dir {l['firma']}. Die Zusammenfassung steht im Lead." + (" Der Gesprächstermin ist in deinem Kalender." if termine else ""), "/vertrieb#lead/" + lid, "uebergabe")
    if mail and mail[2]:
        bg.add_task(mail_nach_uebergabe, mail[0], mail[1], mail[2], l["firma"], lid, me["name"], mail[3])
    return {"ok": True, "closer": c["name"], "termine": termine, "kunde_informiert": bool(mail and mail[3])}


@router.post("/leads/{lid}/neu-terminieren")
def neu_terminieren(lid: str, user: dict = Depends(require_vertrieb)):
    """Kunde hat abgesagt oder war nicht da: Der Termin wird freigegeben, der Kunde bekommt per Mail den Link zur Buchung, der Lead kommt morgen wieder."""
    with tx("system") as cur:
        l = eigener_lead(cur, lid, user["vertriebspartner_id"])
        if l["status"] in ("gewonnen", "gesperrt", "consent_ausstehend", "tot", "verloren"):
            raise HTTPException(400, "Für diesen Lead geht das nicht mehr.")
        email = (l["email"] or "").strip().lower()
        if not EMAIL.match(email) or l.get("abgemeldet"):
            raise HTTPException(400, "Für diesen Lead gibt es keine gültige E-Mail-Adresse, an die wir schreiben dürfen. Bitte am Telefon einen neuen Termin klären.")
        cur.execute("""UPDATE gespraechstermine SET status='abgesagt' WHERE id = (SELECT id FROM gespraechstermine WHERE lead_id=%s AND status='gebucht' AND start > now() - interval '3 days' ORDER BY start DESC LIMIT 1)
                       RETURNING id, name""", (lid,))
        g = cur.fetchone()
        if not g:
            raise HTTPException(404, "Es gibt keinen gebuchten Termin, der neu vereinbart werden könnte.")
        cur.execute("UPDATE leads SET status=CASE WHEN status='termin' THEN 'kontaktiert' ELSE status END, wiedervorlage_am=current_date + 1 WHERE id=%s", (lid,))
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'mail_gesendet',%s,%s)", (lid, "Mail an den Kunden: Termin hat nicht geklappt, neuer Termin per Buchungslink angeboten", user["email"]))
        audit(cur, user, "lead_neu_terminieren", None, {"lead": lid})
        name = g["name"]
    mailer.senden(email, "Ihr Gespräch mit Markentrix: neuer Termin", f"Guten Tag {name},\n\nleider hat es mit unserem Gespräch nicht geklappt. Das ist kein Problem: Hier können Sie sich in wenigen Sekunden einen neuen Termin aussuchen:\n{config.BASE_URL.rstrip('/')}/buchen\n\nWenn Sie lieber angerufen werden möchten, antworten Sie einfach auf diese Mail." + mailer.SIGNATUR)
    return {"ok": True}
