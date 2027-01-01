"""Hintergrundaufgaben rund um Vertrieb und Leads (Folge-Mails, Provisionsvorschau, Push, Erinnerungen). Aus jobs.py ausgelagert; jobs.py importiert sie, Namen und Aufrufe bleiben gleich."""
from datetime import datetime, timedelta, timezone

from . import mailfreigabe
from . import config, mailer, push
from .db import tx
from .routes_zusammenarbeit import admin_empfaenger
from .jobs_basis import _marker, log


def lead_folgemails(cfg):
    """Nachfass-Mails an Leads mit Einwilligung, wenn noch kein Gespräch zustande kam. Nur wenn in den Einstellungen eingeschaltet."""
    from .routes_folgemails import lesen as folge_lesen, token_fuer
    with tx("system") as cur:
        f = folge_lesen(cur)
        if not f["aktiv"]:
            return
        cur.execute("""SELECT l.id, l.firma, l.ansprechpartner, l.email, l.folge_stufe FROM leads l
                       WHERE l.email IS NOT NULL AND NOT l.abgemeldet AND l.status IN ('neu','kontaktiert')
                         AND EXISTS (SELECT 1 FROM lead_aktivitaeten a WHERE a.lead_id = l.id AND a.art = 'consent')
                         AND NOT EXISTS (SELECT 1 FROM lead_aktivitaeten a WHERE a.lead_id = l.id AND a.art IN ('antwort','termin'))
                         AND NOT EXISTS (SELECT 1 FROM lead_kampagnen k WHERE k.id = l.kampagne_id AND k.folge_aktiv)   -- eigene Nachfass-Mails der Kampagne
                         AND ((l.folge_stufe = 0 AND l.erstellt_am < now() - make_interval(days => %s))
                           OR (l.folge_stufe = 1 AND l.folge_gesendet_am < now() - make_interval(days => %s)))
                       ORDER BY l.erstellt_am LIMIT 20""", (f["tage_1"], max(1, f["tage_2"] - f["tage_1"])))
        faellig = cur.fetchall()
        auftraege = []
        for l in faellig:
            auftraege.append((l, token_fuer(cur, l["id"])))
            cur.execute("UPDATE leads SET folge_stufe=folge_stufe+1, folge_gesendet_am=now() WHERE id=%s", (l["id"],))
    for l, tok in auftraege:
        n = l["folge_stufe"] + 1
        txt = f"Automatische Folgemail {n}"
        with mailfreigabe.mit_folge({"typ": "lead_aktivitaet", "lead_id": str(l["id"]), "text": txt}):
            res = mailer.lead_folge(l["email"], l["ansprechpartner"], l["firma"], f["betreff_%d" % n], f["text_%d" % n], tok)
        with tx("system") as cur:
            vm = bool(getattr(res, "vorgemerkt", False))
            cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,%s,%s,'automatisch')", (l["id"], "notiz" if vm else "mail_gesendet", txt + (" zur Freigabe vorgemerkt (noch nicht gesendet)" if vm else "")))


def funnel_folgemails(cfg, stunde: int | None = None):
    """Nachfass-Mails je Funnel-Kampagne (z. B. Tag 1, 3, 7) an Leads mit Einwilligung, solange kein Gespräch und keine Antwort da ist.
    Nur zwischen 8 und 19 Uhr, je Lead höchstens eine Mail in 20 Stunden, jede Stufe genau einmal."""
    from zoneinfo import ZoneInfo
    from . import funnelcheck, funneldoi, sperre
    from .routes_folgemails import token_fuer
    if not 8 <= (datetime.now(ZoneInfo("Europe/Berlin")).hour if stunde is None else stunde) < 19:
        return
    auftraege = []
    with tx("system") as cur:
        doi = "AND l.doi_bestaetigt_am IS NOT NULL" if funneldoi.pflicht(cur) else ""   # Double-Opt-In: nur bestätigte Adressen
        cur.execute("SELECT id, folge_tage, folge_betreffe, folge_texte FROM lead_kampagnen WHERE folge_aktiv AND cardinality(folge_tage) > 0")
        for k in cur.fetchall():
            for stufe, tag in enumerate(k["folge_tage"], start=1):
                cur.execute(f"""SELECT l.id, l.firma, l.ansprechpartner, l.email, l.website FROM leads l
                               WHERE l.kampagne_id=%s AND l.email IS NOT NULL AND NOT l.abgemeldet AND l.kunden_id IS NULL AND l.status IN ('neu','kontaktiert') {doi}
                                 AND EXISTS (SELECT 1 FROM lead_aktivitaeten a WHERE a.lead_id = l.id AND a.art = 'consent')
                                 AND NOT EXISTS (SELECT 1 FROM lead_aktivitaeten a WHERE a.lead_id = l.id AND a.art IN ('antwort','termin'))
                                 AND coalesce(l.kampagne_seit, l.erstellt_am) < now() - make_interval(days => %s) AND coalesce(l.kampagne_seit, l.erstellt_am) > now() - interval '90 days'
                                 AND (SELECT count(*) FROM lead_funnel_folge f WHERE f.lead_id = l.id) = %s
                                 AND NOT EXISTS (SELECT 1 FROM lead_funnel_folge f WHERE f.lead_id = l.id AND f.gesendet_am > now() - interval '20 hours')
                               ORDER BY l.erstellt_am LIMIT 20""", (k["id"], tag, stufe - 1))
                for l in cur.fetchall():
                    cur.execute("INSERT INTO lead_funnel_folge (lead_id, stufe) VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING lead_id", (l["id"], stufe))
                    if not cur.fetchone():
                        continue
                    cur.execute("SELECT ergebnis FROM lead_checks WHERE lead_id=%s AND status='fertig' ORDER BY erstellt_am DESC LIMIT 1", (l["id"],))
                    c = cur.fetchone()
                    werte = funnelcheck.platzhalter(l, c and c["ergebnis"] if c and (c["ergebnis"] or {}).get("punkte") else None)
                    if sperre.treffer(cur, email=l["email"]):
                        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,'automatisch')", (l["id"], f"Nachfass-Mail {stufe} nicht verschickt: Adresse steht auf der Sperrliste"))
                        continue
                    auftraege.append((l["id"], stufe, l["email"], funnelcheck.fuellen(k["folge_betreffe"][stufe - 1], werte), funnelcheck.fuellen(k["folge_texte"][stufe - 1], werte), token_fuer(cur, l["id"])))
    for lid, stufe, an, betreff, text, tok in auftraege:
        with mailfreigabe.mit_folge({"typ": "lead_aktivitaet", "lead_id": str(lid), "text": f"Nachfass-Mail {stufe} der Kampagne"}):
            res = mailer.funnel_mail(an, betreff, text, tok)
        ok, grund = res
        if ok and getattr(res, "vorgemerkt", False):
            with tx("system") as cur:
                cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,'automatisch')", (lid, f"Nachfass-Mail {stufe} zur Freigabe vorgemerkt (noch nicht gesendet)"))
        elif ok:
            with tx("system") as cur:
                cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'mail_gesendet',%s,'automatisch')", (lid, f"Nachfass-Mail {stufe} der Kampagne"))
        if not ok:
            with tx("system") as cur:
                cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,'automatisch')", (lid, f"Nachfass-Mail {stufe} nicht zugestellt: {grund[:200]}"))


def provisionsvorschau(cfg):
    """Ab dem 2. des Monats: Vorschau der Provisionen des Vormonats ausrechnen und dem Admin melden (gebucht wird erst nach dem Klick im Portal)."""
    jetzt = datetime.now(timezone.utc)
    if jetzt.day < 2 or jetzt.hour < 7:
        return
    vormonat = (jetzt.replace(day=1) - timedelta(days=1)).replace(day=1)
    if not _marker("provvorschau-" + vormonat.strftime("%Y-%m")):
        return
    from .routes_verwaltung import BERECHNUNG
    with tx("system") as cur:
        cur.execute("SELECT count(*) AS n FROM provisionsregeln WHERE art='laufend' AND status='freigegeben'")
        if cur.fetchone()["n"] == 0:
            return
        cur.execute("SELECT count(*) AS n FROM provisionen WHERE monat=%s", (vormonat.date(),))
        if cur.fetchone()["n"]:
            return
        cur.execute("SELECT wert FROM konfiguration WHERE schluessel='provision.nachlauf_monate' ORDER BY version DESC LIMIT 1")
        nl = cur.fetchone()
        try:
            nachlauf = int(str(nl["wert"]).strip('"')) if nl else 6
        except ValueError:
            nachlauf = 6
        cur.execute(BERECHNUNG, {"m": vormonat.date().isoformat(), "nachlauf": nachlauf})
        zeilen = cur.fetchall()
        an = admin_empfaenger(cur)
        ids = push.admins(cur)
    if not zeilen or not an:
        return
    summe = sum(int(z["betrag_cent"]) for z in zeilen) / 100
    text = f"Für {vormonat:%m/%Y} ergeben sich {len(zeilen)} Provisionspositionen mit zusammen {summe:,.2f} €.".replace(",", "X").replace(".", ",").replace("X", ".")
    mailer.senden(an, f"Provisionen {vormonat:%m/%Y}: Vorschau liegt bereit", text + f"\n\nBitte prüfen und im Portal unter Vertrieb → Provisionen berechnen:\n{config.BASE_URL}/admin#vertrieb" + mailer.SIGNATUR)
    push.senden(ids, "Provisions-Vorschau", text, "/admin#vertrieb", "provision")


def anruf_pushes(cfg):
    """Jede Minute: Push aufs Handy 1 Stunde und 5 Minuten vor einem vereinbarten Anruf. Gemeint sind gebuchte Erstgespräche und am Lead
    vereinbarte Rückrufzeiten. Es geht an den zuständigen Vertriebler, bei Leads ohne Zuständigen an die Admins."""
    from . import push
    from .leadkontakt import TZ
    jetzt = datetime.now(timezone.utc)
    mit_pruefung = "l.status NOT IN ('verloren','gewonnen','gesperrt','tot','consent_ausstehend')"
    with tx("system") as cur:
        cur.execute(f"""SELECT 'lead' AS art, l.id AS id, l.id AS lead_id, l.firma, l.telefon, l.rueckruf_am AS start, (l.rueckruf_push & 1) > 0 AS fertig60, (l.rueckruf_push & 2) > 0 AS fertig5, l.vertriebspartner_id, l.closer_id
                        FROM leads l WHERE l.rueckruf_am IS NOT NULL AND l.rueckruf_push < 3 AND l.rueckruf_am > now() - interval '2 minutes' AND l.rueckruf_am <= now() + interval '61 minutes' AND {mit_pruefung}
                        UNION ALL
                        SELECT 'termin', g.id, g.lead_id, coalesce(l.firma, g.name), coalesce(l.telefon, g.telefon), g.start, g.push_60, g.push_5, l.vertriebspartner_id, l.closer_id
                        FROM gespraechstermine g LEFT JOIN leads l ON l.id = g.lead_id
                        WHERE g.status='gebucht' AND NOT (g.push_60 AND g.push_5) AND g.start > now() - interval '2 minutes' AND g.start <= now() + interval '61 minutes' LIMIT 60""")
        faellig = cur.fetchall()
        senden = []
        for z in faellig:
            minuten = (z["start"] - jetzt).total_seconds() / 60
            if minuten <= 5.5 and not z["fertig5"]:
                stufe = 5
            elif 5.5 < minuten <= 61 and not z["fertig60"]:
                stufe = 60
            else:
                continue
            if z["art"] == "lead":
                cur.execute("UPDATE leads SET rueckruf_push = CASE WHEN %s = 5 THEN 3 ELSE rueckruf_push | 1 END WHERE id=%s", (stufe, z["id"]))
            else:
                cur.execute("UPDATE gespraechstermine SET push_60 = true, push_5 = (push_5 OR %s = 5) WHERE id=%s", (stufe, z["id"]))
            ids = push.partner(cur, z["vertriebspartner_id"]) if z["vertriebspartner_id"] else push.admins(cur)
            if z["closer_id"]:   # der zugeteilte Closer bekommt dieselbe Erinnerung
                ids = ids + [i for i in push.partner(cur, z["closer_id"]) if i not in ids]
            senden.append((z, stufe, minuten, ids, bool(z["vertriebspartner_id"])))
    for z, stufe, minuten, ids, partner in senden:
        wann = "in 5 Minuten" if stufe == 5 else ("in 1 Stunde" if minuten >= 50 else f"in {max(6, round(minuten))} Minuten")
        titel = ("Anruf " if z["art"] == "lead" else "Erstgespräch ") + wann
        text = f"{z['firma']}" + (f" · {z['telefon']}" if z["telefon"] else "") + f" um {z['start'].astimezone(TZ):%H:%M} Uhr"
        url = ("/vertrieb" if partner else "/admin") + (f"#lead/{z['lead_id']}" if z["lead_id"] else "#heute")
        if ids:
            push.senden(ids, titel, text, url, f"anruf-{z['id']}", sofort=stufe == 5)


def vertrag_erinnern(cfg=None):
    with tx("system") as cur:
        cur.execute("""SELECT d.id, d.art, d.gesendet_an, d.erinnerungen, COALESCE(k.firma, p.name) AS wer,
                              COALESCE(NULLIF(d.daten->>'name',''), k.ansprechpartner, p.name) AS anrede
                       FROM vertragsdokumente d LEFT JOIN kunden k ON k.id = d.kunden_id LEFT JOIN vertriebspartner p ON p.id = d.partner_id
                       WHERE d.gesendet_am IS NOT NULL AND d.unterschrieben_am IS NULL AND d.datei IS NULL AND d.widerrufen_am IS NULL AND d.erinnerungen < 2
                         AND COALESCE(d.erinnert_am, d.gesendet_am) < now() - interval '7 days'
                         AND (k.status IN ('onboarding','aktiv','pausiert') OR p.status IN ('anfrage','aktiv','pausiert'))
                       ORDER BY d.gesendet_am LIMIT 20""")
        todo = cur.fetchall()
    erledigt = []
    for r in todo:
        try:
            if (r["gesendet_an"] or "").strip():
                with mailfreigabe.mit_folge({"typ": "vertrag_erinnerung", "id": str(r["id"])}):
                    res = mailer.vertrag_erinnerung(r["gesendet_an"].strip(), r["anrede"], r["art"])
                if getattr(res, "vorgemerkt", False):
                    continue        # wartet auf Freigabe: Zähler zieht die Freigabe nach (N03)
            with tx("system") as cur:
                cur.execute("UPDATE vertragsdokumente SET erinnert_am=now(), erinnerungen=erinnerungen+1 WHERE id=%s", (r["id"],))
            erledigt.append(r)
        except Exception:  # noqa: BLE001
            log.exception("Vertrags-Erinnerung %s", r["id"])
    if erledigt:
        with tx("system") as cur:
            an = (cfg or {}).get("alarm_email")
            if not an:
                cur.execute("SELECT email FROM benutzer WHERE rolle='admin' AND aktiv ORDER BY erstellt_am LIMIT 1")
                x = cur.fetchone()
                an = x and x["email"]
        if an:
            zeilen = [f"- {r['wer']}: {'Referenzvertrag' if r['art'] == 'referenz' else 'Handelsvertretervertrag'} ({r['erinnerungen'] + 1}. Erinnerung)" for r in erledigt]
            mailer.senden(an, "Verträge noch offen: Erinnerungen verschickt", "Diese Verträge sind noch nicht bestätigt, die Empfänger wurden erinnert:\n\n" + "\n".join(zeilen) +
                          "\n\nÜbersicht im Portal: Admin → Verträge." + mailer.SIGNATUR)


def vertrieb_erinnern():
    from . import push
    with tx("system") as cur:
        cur.execute("SELECT id, name, email FROM vertriebspartner WHERE status='aktiv' AND erinnerung_mail AND email IS NOT NULL AND (erinnerung_am IS NULL OR erinnerung_am < current_date) LIMIT 200")
        partner = cur.fetchall()
    for p in partner:
        try:
            with tx("system") as cur:
                cur.execute("""SELECT firma, ort, wiedervorlage_am, letzter_kontakt_am, status FROM leads
                               WHERE vertriebspartner_id=%s AND status NOT IN ('verloren','gewonnen','gesperrt','tot','consent_ausstehend')
                                 AND (wiedervorlage_am <= current_date OR (status='kontaktiert' AND wiedervorlage_am IS NULL AND letzter_kontakt_am < now() - interval '7 days'))
                               ORDER BY wiedervorlage_am NULLS LAST, letzter_kontakt_am LIMIT 50""", (p["id"],))
                leads = cur.fetchall()
                cur.execute("UPDATE vertriebspartner SET erinnerung_am=current_date WHERE id=%s", (p["id"],))
                cur.execute("SELECT id FROM benutzer WHERE vertriebspartner_id=%s AND aktiv", (p["id"],))
                ids = [r["id"] for r in cur.fetchall()]
            if not leads:
                continue
            mailer.vertrieb_nachfassen((p["email"] or "").strip(), p["name"], leads)
            push.senden(ids, "Heute nachfassen", f"{len(leads)} Leads warten auf dich", "/vertrieb#heute", "nachfassen")
        except Exception:  # noqa: BLE001
            log.exception("Vertriebs-Erinnerung %s", p["id"])
