"""Verwaltung auf dem Server:  python -m app.cli admin-add EMAIL [NAME]   (legt Admin an oder setzt Passwort neu)"""
import os
import secrets
import sys

import json

from . import alarme, db, einstellungen, mailer
from .security import EMAIL_RE, audit, hash_password


def passwort() -> str:
    alphabet = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(16))


def admin_add(email: str, name: str | None):
    email = email.strip().lower()
    if not EMAIL_RE.match(email):
        sys.exit("Ungültige E-Mail-Adresse.")
    pw = passwort()
    with db.tx("system") as cur:
        cur.execute("SELECT id, rolle FROM benutzer WHERE lower(email)=%s", (email,))
        u = cur.fetchone()
        if u and u["rolle"] != "admin":
            sys.exit("Diese E-Mail gehört zu einem Kundenkonto.")
        if u:
            cur.execute("UPDATE benutzer SET passwort_hash=%s, aktiv=true, gesperrt_manuell=false, fehlversuche=0, gesperrt_bis=NULL, totp_aktiv=false, totp_secret=NULL, totp_recovery='[]'::jsonb WHERE id=%s", (hash_password(pw), u["id"]))
            aktion = "admin_passwort_neu"
        else:
            cur.execute("INSERT INTO benutzer (email, name, rolle, passwort_hash) VALUES (%s,%s,'admin',%s)", (email, name, hash_password(pw)))
            aktion = "admin_angelegt"
        audit(cur, None, aktion, None, {"email": email})
    print(f"ADMIN_EMAIL={email}")
    print(f"ADMIN_PASSWORT={pw}")


def alarm_mail(stufe: str, titel: str, text: str):
    """Wird vom Wachdienst auf dem Server aufgerufen (auch wenn der Portal-Dienst selbst ausgefallen ist)."""
    if stufe not in ("info", "warnung", "kritisch"):
        stufe = "warnung"
    with db.tx("system") as cur:
        an = (einstellungen.lesen(cur, "benachrichtigung") or {}).get("alarm_email")
        if not an:
            cur.execute("SELECT email FROM benutzer WHERE rolle='admin' AND aktiv ORDER BY erstellt_am LIMIT 1")
            r = cur.fetchone()
            an = r and r["email"]
        if stufe == "info" and "wieder in Ordnung" in titel:   # Problem behoben: die offenen Alarme des Wachdienstes schließen sich selbst
            alarme.schliessen(cur, "wachdienst")
        else:
            alarme.eintragen(cur, stufe, "wachdienst", titel, {"text": text[:2000]}, ["mail"] if an else [], text=text)
    if not an:
        sys.exit("Kein Empfänger für Alarme gefunden.")
    ok, fehler = mailer.senden(an, titel, text + "\n\n(automatische Meldung der Serverüberwachung)")
    if not ok:
        sys.exit("Mail nicht gesendet: " + fehler)


def selbsttest() -> int:
    """Kurztest nach einem Update (läuft im Portal-Container). Gibt je Prüfung eine Zeile aus; Rückgabe = Anzahl Fehler."""
    import smtplib
    import ssl
    import time
    import urllib.error
    import urllib.request
    from . import betrieb
    fehler = 0

    def zeile(ok: bool, text: str, warnung: bool = False):
        nonlocal fehler
        print(("  OK      " if ok else "  WARNUNG " if warnung else "  FEHLER  ") + text)
        if not ok and not warnung:
            fehler += 1

    def http(url: str, daten: bytes | None = None, kopf: dict | None = None):
        req = urllib.request.Request(url, data=daten, headers=kopf or {})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.read(2000)
        except urllib.error.HTTPError as e:
            return e.code, e.read(2000)
        except Exception as e:  # noqa: BLE001
            return 0, str(e).encode()
    basis = os.environ.get("SELBSTTEST_URL", "http://127.0.0.1:8000")
    st, _ = http(basis + "/healthz"); zeile(st == 200, f"Portal antwortet (/healthz: {st})")
    st, _ = http(basis + "/api/login", json.dumps({"email": "selbsttest@invalid.example", "password": "falsch-falsch-falsch"}).encode(), {"Content-Type": "application/json", "X-MK": "1"})
    zeile(st in (400, 401, 403, 429), f"Anmeldung weist falsche Daten ab (Status {st})")
    try:
        with db.tx("system") as cur:
            cur.execute("SELECT count(*) AS n FROM benutzer WHERE rolle='admin' AND aktiv")
            admins = cur.fetchone()["n"]
        zeile(admins >= 1, f"Datenbank erreichbar, {admins} aktive(r) Admin(s)")
    except Exception as e:  # noqa: BLE001
        zeile(False, "Datenbank: " + str(e)[:150])
    try:
        with db.tx("system") as cur:
            c = einstellungen.lesen(cur, "smtp") or {}
        if not c.get("host"):
            zeile(False, "E-Mail-Versand ist noch nicht eingerichtet", warnung=True)
        else:
            host, port, modus = c["host"], int(c.get("port") or 587), c.get("sicherung", "starttls")
            ctx = ssl.create_default_context()
            sm = smtplib.SMTP_SSL(host, port, timeout=15, context=ctx) if modus == "ssl" else smtplib.SMTP(host, port, timeout=15)
            with sm:
                sm.ehlo()
                if modus == "starttls":
                    sm.starttls(context=ctx)
                    sm.ehlo()
                if c.get("benutzer"):
                    sm.login(c["benutzer"], c.get("passwort", ""))
            zeile(True, f"Mail-Server {host} nimmt die Anmeldung an (es wurde keine Mail gesendet)")
    except Exception as e:  # noqa: BLE001
        zeile(False, "Mail-Server: " + str(e)[:150])
    st, body = http(basis + "/siteapi/api/health", None, {"Host": "selbsttest.invalid"})
    zeile(st == 200 and b"ok" in body, f"Website-API antwortet (Status {st})")
    ok_jobs = False
    for _ in range(12):       # die Hintergrundaufgaben starten nach dem Neustart erst nach etwa 15 Sekunden
        with db.tx("system") as cur:
            j = betrieb.lesen(cur, "jobs")
        if j and j["sekunden"] < 150:
            ok_jobs = True
            break
        time.sleep(10)
    zeile(ok_jobs, "Hintergrundaufgaben laufen (Herzschlag in den letzten 2,5 Minuten)")
    return fehler




def demo_daten():
    """Legt Demo-Kunde (alle Module, Anfragen, Termine) und Demo-Vertriebler mit Leads an (siehe demo.py). Alles trägt „DEMO – “ im Namen."""
    from . import demo
    with db.tx("system") as cur:
        try:
            r = demo.anlegen(cur)
        except Exception as e:  # noqa: BLE001
            sys.exit(str(getattr(e, "detail", e)) + " (mkctl demo-daten-entfernen löscht sie)")
        audit(cur, None, "demo_daten_angelegt", None, r)
    print(f"Demo-Daten angelegt: 1 Kunde, {r['anfragen']} Anfragen, 1 Vertriebler, {r['leads']} Leads. Ansehen: Admin → Einstellungen → Demo-Konten.")


def demo_entfernen():
    from . import demo
    with db.tx("system") as cur:
        r = demo.entfernen(cur)
        audit(cur, None, "demo_daten_entfernt", None, r)
    print(f"Demo-Daten entfernt ({r['kunden']} Kunde, {r['vertriebler']} Vertriebler, {r['leads']} Leads).")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "admin-add":
        db.open_pool()
        admin_add(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
        db.close_pool()
    elif len(sys.argv) >= 2 and sys.argv[1] in ("demo-daten", "demo-daten-entfernen"):
        db.open_pool()
        try:
            demo_daten() if sys.argv[1] == "demo-daten" else demo_entfernen()
        finally:
            db.close_pool()
    elif len(sys.argv) >= 2 and sys.argv[1] == "selbsttest":
        db.open_pool()
        try:
            sys.exit(1 if selbsttest() else 0)
        finally:
            db.close_pool()
    elif len(sys.argv) >= 5 and sys.argv[1] == "alarm-mail":
        db.open_pool()
        try:
            alarm_mail(sys.argv[2], sys.argv[3], sys.argv[4])
        finally:
            db.close_pool()
    else:
        sys.exit("Aufruf: python -m app.cli admin-add EMAIL [NAME]")
