"""Systemstatus im Admin: liest die Ergebnisse der Server-Überwachung (watchdog.sh) und meldet, wenn die Überwachung selbst verstummt."""
import json
import os
import re
import time
from pathlib import Path

import segno
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from . import betrieb, config, einstellungen, fehlerhilfe
from .db import tx
from .security import audit, require_admin, require_voll

router = APIRouter(prefix="/api")
DATEI = Path(os.environ.get("BACKUP_DIR", "/backups")) / "system.json"
VERFUEGBARKEIT = DATEI.with_name("verfuegbarkeit.log")
LUECKE = 900   # Sekunden: der Wachdienst meldet sich alle 5 Minuten, länger Stille gilt als Ausfall des Servers


def verfuegbarkeit(zeilen: list[tuple[float, int]], jetzt: float, tage: int = 30) -> dict | None:
    """Anteil der Zeit, in der Dienste und Portal liefen, aus den Wachdienst-Meldungen (Zeit, 1 = ok, 0 = Problem).
    Eine Stille von über 15 Minuten zählt als Ausfall. Gibt None zurück, wenn noch gar keine Meldung da ist."""
    ab = jetzt - tage * 86400
    z = sorted(x for x in zeilen if x[0] >= ab - LUECKE)
    if not z:
        return None
    start = max(z[0][0], ab)
    gesamt = jetzt - start
    if gesamt < 3600:
        return {"prozent": None, "tage_daten": 0, "letzter_ausfall": None}
    ausfall, letzter = 0.0, None   # letzter = (Beginn, Ende)
    def zaehle(von, bis):
        nonlocal ausfall, letzter
        von = max(von, start)
        if bis > von:
            ausfall += bis - von
            if letzter and von - letzter[1] < LUECKE:
                letzter = (letzter[0], bis)
            else:
                letzter = (von, bis)
    for (t0, ok0), (t1, _ok1) in zip(z, z[1:]):
        if t1 - t0 > LUECKE:
            zaehle(t0 + 300, t1)
        elif not ok0:
            zaehle(t0, t1)
    t_last, ok_last = z[-1]
    if jetzt - t_last > LUECKE:
        zaehle(t_last + 300, jetzt)
    elif not ok_last:
        zaehle(t_last, jetzt)
    return {"prozent": round(100 * (1 - ausfall / gesamt), 2), "tage_daten": round(gesamt / 86400, 1),
            "letzter_ausfall": {"von": letzter[0], "minuten": max(1, round((letzter[1] - letzter[0]) / 60))} if letzter else None}


def _verfuegbarkeit_lesen(jetzt: float) -> dict | None:
    try:
        zeilen = []
        for zeile in VERFUEGBARKEIT.read_text().splitlines():
            t, _, ok = zeile.partition(" ")
            zeilen.append((float(t), int(ok or 0)))
        return verfuegbarkeit(zeilen, jetzt)
    except (OSError, ValueError):
        return None


def lesen_status() -> dict | None:
    try:
        d = json.loads(DATEI.read_text())
        d["alter_minuten"] = int((time.time() - float(d.get("zeit", 0))) / 60)
        d["verfuegbarkeit"] = _verfuegbarkeit_lesen(time.time())
        return d
    except (OSError, ValueError):
        return None


def _punkt(id, titel, status, detail):
    return {"id": id, "titel": titel, "status": status, "detail": detail}


def _stunden(h):
    return "über 400 Tage" if h >= 9999 else (f"{h} Std." if h < 48 else f"{h // 24} Tage")


def ampel(d: dict | None, smtp: dict, jobs: dict | None, mail: dict | None, kistatus: dict | None = None) -> list[dict]:
    """Übersetzt die Messwerte in eine Ampel: ok (grün), warn (gelb), bad (rot), unbekannt (grau)."""
    out = []
    if d is None:
        out.append(_punkt("ueberwachung", "Server-Überwachung", "unbekannt", "Noch keine Meldung (der Wächter läuft alle 5 Minuten auf dem Server)."))
    elif d["alter_minuten"] > 30:
        out.append(_punkt("ueberwachung", "Server-Überwachung", "bad", f"Seit {d['alter_minuten']} Minuten keine Meldung."))
    else:
        out.append(_punkt("ueberwachung", "Server-Überwachung", "ok", "meldet sich regelmäßig"))
    if d:
        b = d.get("backup_stunden", 9999)
        out.append(_punkt("backup", "Sicherung (lokal)", "ok" if b <= 36 else "bad", "letzte vor " + _stunden(b) if b < 9999 else "noch keine Sicherung vorhanden"))
        if d.get("offsite_aktiv"):
            o = d.get("offsite_stunden", 9999)
            out.append(_punkt("offsite", "Sicherung (extern)", "ok" if o <= 36 else "bad", "letzte vor " + _stunden(o) if o < 9999 else "noch keine externe Sicherung"))
        else:
            out.append(_punkt("offsite", "Sicherung (extern)", "warn", "nicht eingerichtet, bei einem Serverausfall wären auch die Sicherungen weg"))
        c = d.get("zertifikat_tage", -1)
        out.append(_punkt("zertifikat", "Zertifikat (HTTPS)", "unbekannt" if c < 0 else ("ok" if c >= 14 else "bad"), "nicht geprüft" if c < 0 else f"läuft in {c} Tagen ab"))
        p = d.get("platte_prozent", 0)
        out.append(_punkt("platte", "Speicherplatz", "ok" if p < 80 else ("warn" if p < 90 else "bad"), f"{p} % belegt"))
        v = d.get("verfuegbarkeit")
        if v and v.get("prozent") is not None:
            la = v.get("letzter_ausfall")
            txt = f"{str(v['prozent']).replace('.', ',')} % in den letzten {min(30, int(v['tage_daten']) or 1)} Tagen. " + (
                "Letzter Ausfall: " + time.strftime("%d.%m. %H:%M", time.localtime(la["von"])) + f", {la['minuten']} Min." if la else "Kein Ausfall.")
            out.append(_punkt("verfuegbarkeit", "Verfügbarkeit", "ok" if v["prozent"] >= 99.5 else ("warn" if v["prozent"] >= 98 else "bad"), txt))
        elif v:
            out.append(_punkt("verfuegbarkeit", "Verfügbarkeit", "unbekannt", "Die Messung läuft, aussagekräftig ab etwa einer Stunde."))
        h = [x for x in (d.get("heilung") or []) if x]
        if h:
            m = re.match(r"(\d{4})-(\d\d)-(\d\d) (\d\d:\d\d)\S* (\S+) ", h[-1])
            wann = f"{m.group(3)}.{m.group(2)}. {m.group(4)}" if m else ""
            out.append(_punkt("heilung", "Selbstheilung", "warn", f"{m.group(5) if m else 'Ein Dienst'} wurde automatisch neu gestartet ({wann})" + (f", dazu {len(h) - 1} weitere Male" if len(h) > 1 else "") + ". Das ist ein Hinweis, kein Ausfall."))
    if os.environ.get("PORTAL_JOBS", "1") == "0":
        out.append(_punkt("jobs", "Hintergrundjobs", "warn", "ausgeschaltet (Erinnerungen, Berichte und Mails laufen nicht)"))
    elif not jobs:
        out.append(_punkt("jobs", "Hintergrundjobs", "unbekannt", "noch kein Lauf festgehalten"))
    else:
        fehler = (jobs["wert"] or {}).get("fehler_job")
        if jobs["sekunden"] > 300:
            out.append(_punkt("jobs", "Hintergrundjobs", "bad", f"seit {jobs['sekunden'] // 60} Minuten kein Lauf"))
        elif fehler and int((jobs["wert"] or {}).get("fehler_serie") or 0) >= 10:
            out.append(_punkt("jobs", "Hintergrundjobs", "bad", f"der Job „{fehler}“ ist {int(jobs['wert']['fehler_serie'])}-mal hintereinander fehlgeschlagen"))
        elif fehler:
            out.append(_punkt("jobs", "Hintergrundjobs", "warn", f"laufen, aber der Job „{fehler}“ ist zuletzt fehlgeschlagen"))
        else:
            out.append(_punkt("jobs", "Hintergrundjobs", "ok", "laufen"))
    if not smtp.get("host"):
        out.append(_punkt("mail", "E-Mail-Versand", "warn", "noch nicht eingerichtet (Einstellungen → E-Mail)"))
    else:
        w = (mail or {}).get("wert") or {}
        ok_am, fe_am = w.get("ok_am"), w.get("fehler_am")
        if fe_am and (not ok_am or fe_am > ok_am):
            out.append(_punkt("mail", "E-Mail-Versand", "bad", "letzter Versand fehlgeschlagen: " + str(w.get("fehler", ""))[:120]))
        elif ok_am:
            out.append(_punkt("mail", "E-Mail-Versand", "ok", "letzter Versand hat geklappt"))
        else:
            out.append(_punkt("mail", "E-Mail-Versand", "unbekannt", "eingerichtet, aber noch keine Mail verschickt"))
    w = (kistatus or {}).get("wert") or {}
    if w.get("fehler_am") and (not w.get("ok_am") or w["fehler_am"] > w["ok_am"]):   # nur Hinweis: KI-Funktionen sind Zusatz, der Betrieb läuft weiter
        out.append(_punkt("ki", "KI-Dienst", "warn", "letzter Aufruf fehlgeschlagen: " + str(w.get("fehler", ""))[:300]))
    if einstellungen.defekt:
        out.append(_punkt("geheimnis", "Gespeicherte Einstellungen", "bad", "nicht lesbar: " + ", ".join(sorted(einstellungen.defekt)) + ". Stimmt PORTAL_SECRET in der .env noch?"))
    return out


@router.get("/admin/systemstatus")
def systemstatus(user: dict = Depends(require_admin)):
    d = lesen_status()
    with tx("admin") as cur:
        smtp = einstellungen.lesen(cur, "smtp") or {}
        ki = einstellungen.lesen(cur, "ki") or {}
        jobs, mail, kistatus = betrieb.lesen(cur, "jobs"), betrieb.lesen(cur, "mail"), betrieb.lesen(cur, "ki")
    probleme = list(d["probleme"]) if d else []
    if d and d["alter_minuten"] > 30:
        probleme.append(f"Die Server-Überwachung hat sich seit {d['alter_minuten']} Minuten nicht gemeldet")
    if not smtp.get("host"):
        probleme.append("E-Mail-Versand ist noch nicht eingerichtet (Einstellungen → E-Mail)")
    punkte = ampel(d, smtp, jobs, mail, kistatus)
    for p in punkte:   # Rote Punkte aus der Datenbank erscheinen auch in der Problemliste (Jetzt wichtig)
        if p["status"] == "bad" and p["id"] in ("jobs", "mail"):   # Server-Themen meldet der Wächter schon selbst
            probleme.append(f"{p['titel']}: {p['detail']}")
    rang = {"ok": 0, "unbekannt": 1, "warn": 2, "bad": 3}
    gesamt = max((p["status"] for p in punkte), key=lambda s: rang[s], default="unbekannt")
    return {"ampel": punkte, "gesamt": gesamt, "vorhanden": d is not None, "status": d, "probleme": probleme, "mail_eingerichtet": bool(smtp.get("host")), "ki_eingerichtet": bool(ki.get("api_key"))}


@router.get("/admin/vertragsstand")
def vertragsstand(user: dict = Depends(require_admin)):
    """Nachweis, dass die Zusagen aus dem AVV (Anlage 2) im Betrieb eingehalten werden: ein Blick statt vieler Karten."""
    from . import avv as avv_modul
    from .routes_avv import fehlende, veraltete
    d = lesen_status()
    out = []
    with tx("admin") as cur:
        cur.execute("SELECT count(*) AS n, count(*) FILTER (WHERE totp_aktiv) AS mit FROM benutzer WHERE rolle='admin' AND aktiv")
        a = cur.fetchone()
        out.append(_punkt("zwei_faktor", "Zwei-Faktor-Anmeldung der Admins", "ok" if a["n"] and a["n"] == a["mit"] else "bad", f"{a['mit']} von {a['n']} Admin-Konten mit 2FA"))
        cur.execute("SELECT min(zeit) AS aelteste FROM audit_log")
        r = cur.fetchone()["aelteste"]
        tage = int((time.time() - r.timestamp()) / 86400) if r else 0
        out.append(_punkt("audit", "Audit-Log: Aufbewahrung 12 Monate", "ok" if tage <= 400 else "bad", f"ältester Eintrag {tage} Tage" + ("" if tage <= 400 else ", die Bereinigung läuft nicht")))
        cur.execute("SELECT min(erstellt_am) AS aelteste FROM chat_verlauf")
        r = cur.fetchone()["aelteste"]
        tage = int((time.time() - r.timestamp()) / 86400) if r else 0
        out.append(_punkt("chat", "Chatverläufe: Aufbewahrung 6 Monate", "ok" if tage <= 200 else "bad", f"ältester Eintrag {tage} Tage" + ("" if tage <= 200 else ", die Bereinigung läuft nicht")))
        fe, ve = fehlende(cur), veraltete(cur)
        out.append(_punkt("avv_fehlt", "Kunden ohne AVV", "ok" if not fe else "bad", "alle Kunden haben einen AVV" if not fe else f"{len(fe)} Kunden ohne AVV"))
        out.append(_punkt("avv_alt", f"AVV-Fassung (aktuell: Version {avv_modul.VERSION})", "ok" if not ve else "warn", "alle auf der aktuellen Fassung" if not ve else f"{len(ve)} Kunden noch mit alter Fassung"))
        cur.execute("""SELECT count(*) AS n FROM uav_mitteilungen m JOIN uav_aenderungen a ON a.id=m.aenderung_id WHERE m.widerspruch_am IS NOT NULL AND a.wirksam_ab >= current_date - 30""")
        w = cur.fetchone()["n"]
        out.append(_punkt("widerspruch", "Widersprüche gegen Unterauftragsverarbeiter", "ok" if not w else "warn", "keine offenen" if not w else f"{w} Widerspruch/Widersprüche in den letzten 30 Tagen prüfen"))
        cur.execute("SELECT count(*) AS n FROM domains WHERE status='aktiv' AND ablauf_am IS NOT NULL AND ablauf_am <= current_date + 30")
        dn = cur.fetchone()["n"]
        out.append(_punkt("domains", "Domains laufen ab", "ok" if not dn else "warn", "keine in den nächsten 30 Tagen" if not dn else f"{dn} Domain(s) laufen in den nächsten 30 Tagen ab"))
    with tx("admin") as cur:
        sg = einstellungen.lesen(cur, "secret_sicherung").get("bestaetigt_am")
    tage_sg = None
    if sg:
        try:
            tage_sg = (time.time() - __import__("datetime").datetime.fromisoformat(sg).timestamp()) / 86400
        except ValueError:
            tage_sg = None
    out.append(_punkt("secret", "Schlüssel (PORTAL_SECRET) getrennt vom Server gesichert", "ok" if tage_sg is not None and tage_sg <= 365 else "warn",
                      f"von Hand bestätigt vor {int(tage_sg)} Tagen (das Portal kann das nicht prüfen)" if tage_sg is not None else "noch nicht bestätigt: ohne diesen Schlüssel sind gespeicherte Zugangsdaten nach einem Serverausfall unlesbar"))
    if d:
        b = d.get("backup_stunden", 9999)
        out.append(_punkt("backup", "Tägliche Sicherung (Aufbewahrung 30 Tage)", "ok" if b <= 36 else "bad", "letzte vor " + _stunden(b) if b < 9999 else "noch keine Sicherung"))
        rs = d.get("restore_stunden", 9999)
        out.append(_punkt("restore", "Wiederherstellungstest (mindestens vierteljährlich, läuft wöchentlich)", "ok" if rs <= 240 else "bad" if rs < 9999 else "unbekannt", "letzter Test vor " + _stunden(rs) if rs < 9999 else "noch kein Test festgehalten"))
        o = d.get("offsite_stunden", 9999)
        out.append(_punkt("offsite", "Verschlüsselte Kopie getrennt vom Server", "ok" if d.get("offsite_aktiv") and o <= 36 else "bad" if d.get("offsite_aktiv") else "warn",
                          ("letzte vor " + _stunden(o)) if d.get("offsite_aktiv") and o < 9999 else "nicht eingerichtet (mkctl offsite-setup)"))
    else:
        out.append(_punkt("ueberwachung", "Server-Überwachung", "unbekannt", "noch keine Meldung"))
    rang = {"ok": 0, "unbekannt": 1, "warn": 2, "bad": 3}
    return {"punkte": out, "gesamt": max((p["status"] for p in out), key=lambda s: rang[s])}


@router.post("/admin/secret-sicherung")
def secret_sicherung_bestaetigen(user: dict = Depends(require_voll)):
    """Christian bestätigt von Hand, dass die .env (mit PORTAL_SECRET) an einem zweiten Ort liegt. Reine Erinnerung, geprüft wird nichts."""
    import datetime
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "secret_sicherung", {"bestaetigt_am": datetime.datetime.now(datetime.timezone.utc).isoformat()})
        audit(cur, user, "secret_sicherung_bestaetigt", None, {})
    return {"ok": True}


@router.get("/admin/portal-qr")
def portal_qr(user: dict = Depends(require_admin)):
    """QR-Code der Portal-Adresse (Anmeldeseite), damit Kunden und Vertriebler das Portal direkt am Handy öffnen."""
    return {"url": config.BASE_URL, "svg": segno.make(config.BASE_URL, error="m").svg_data_uri(scale=6, border=2)}


# ---------------------------------------------------------------- Fehlerhilfe
@router.get("/admin/fehlerhilfe")
def fehlerhilfe_liste(user: dict = Depends(require_admin)):
    """Letzte Fehler-Alarme mit Ursache und Lösungsvorschlag (offene zuerst)."""
    with tx("admin") as cur:
        cur.execute("""SELECT id, zeit, stufe, quelle, titel, details, bestaetigt_am IS NOT NULL AS erledigt FROM alarme
                       WHERE details ? 'erklaerung' ORDER BY (bestaetigt_am IS NULL) DESC, zeit DESC LIMIT 40""")
        rows = cur.fetchall()
    return [{"id": r["id"], "zeit": r["zeit"], "stufe": r["stufe"], "quelle": r["quelle"], "titel": r["titel"], "erledigt": r["erledigt"],
             "fehler_nr": r["details"].get("fehler_nr"), "text": r["details"].get("text"), "erklaerung": r["details"].get("erklaerung")} for r in rows]


class ErklaerIn(BaseModel):
    text: str = Field(min_length=3, max_length=4000)


@router.post("/admin/fehlerhilfe/erklaeren")
def fehlerhilfe_erklaeren(data: ErklaerIn, user: dict = Depends(require_admin)):
    """Eine Fehlermeldung einfügen (z. B. aus einer Mail oder vom Bildschirm): bekommt Ursache und Schritte."""
    return fehlerhilfe.erklaeren(data.text)


def _smtp_probe(c: dict) -> str:
    """Prüft Verbindung und Anmeldung beim Mailserver, ohne etwas zu senden. Gibt "" bei Erfolg zurück, sonst den Fehlertext."""
    import smtplib
    import ssl
    try:
        host, port, mode = c["host"], int(c.get("port") or 587), c.get("sicherung", "starttls")
        ctx = ssl.create_default_context()
        sm = smtplib.SMTP_SSL(host, port, timeout=10, context=ctx) if mode == "ssl" else smtplib.SMTP(host, port, timeout=10)
        with sm:
            sm.ehlo()
            if mode == "starttls":
                sm.starttls(context=ctx)
                sm.ehlo()
            if c.get("benutzer"):
                sm.login(c["benutzer"], c.get("passwort", ""))
        return ""
    except Exception as e:  # noqa: BLE001 - jeder Fehler ist hier das Ergebnis
        return f"{type(e).__name__}: {str(e)[:200]}"


@router.post("/admin/fehlerhilfe/pruefen")
def fehlerhilfe_pruefen(user: dict = Depends(require_admin)):
    """Prüft jetzt die wichtigsten Dinge und gibt bei jedem Problem Ursache und Lösungsvorschlag mit. Sendet keine Mails."""
    import shutil
    out = []

    def punkt(id, titel, ok, detail="", fehler_text=""):
        out.append({"id": id, "titel": titel, "ok": ok, "detail": detail, "vorschlag": None if ok else fehlerhilfe.erklaeren(fehler_text or detail)})
    try:
        with tx("system") as cur:
            cur.execute("SELECT 1")
            smtp = einstellungen.lesen(cur, "smtp") or {}
            jobs = betrieb.lesen(cur, "jobs")
        punkt("db", "Datenbank", True, "erreichbar")
    except Exception as e:  # noqa: BLE001
        punkt("db", "Datenbank", False, "nicht erreichbar", f"{type(e).__name__}: {e}")
        return {"punkte": out, "ok": False}
    frei = shutil.disk_usage("/")
    pr = round(100 * (frei.total - frei.free) / frei.total)
    punkt("platte", "Festplatte", pr < 90, f"{pr} % belegt", "No space left on device")
    punkt("geheimnis", "Gespeicherte Einstellungen", not einstellungen.defekt, "lesbar" if not einstellungen.defekt else "nicht lesbar: " + ", ".join(sorted(einstellungen.defekt)), "InvalidToken PORTAL_SECRET")
    if not smtp.get("host"):
        punkt("mail", "E-Mail-Versand", False, "noch nicht eingerichtet", "SMTPConnectError nicht eingerichtet")
    else:
        f = _smtp_probe(smtp)
        punkt("mail", "E-Mail-Versand (Anmeldung beim Mailserver)", not f, "Anmeldung klappt" if not f else f, "SMTP " + f)
    if not jobs or jobs["sekunden"] > 300:
        punkt("jobs", "Hintergrundjobs", False, "melden sich nicht (seit " + (str(jobs["sekunden"] // 60) + " Min." if jobs else "dem Start") + ")", "TimeoutError Hintergrundjobs")
    else:
        punkt("jobs", "Hintergrundjobs", True, "laufen")
    return {"punkte": out, "ok": all(p["ok"] for p in out)}
