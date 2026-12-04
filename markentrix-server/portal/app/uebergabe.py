"""Übergabe vom Setter an den Closer: eine Übersicht aus Lead-Stammdaten, nächstem Termin, Gesprächsbogen und den vier Übergabefeldern.
Beim Zum-Kunden-Machen wandert sie in die Kundenakte (kunden_uebergabe)."""
import json

TAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def termin_text(cur, lid) -> str:
    """Nächster gebuchter Termin des Leads („Freitag, 04.12.2026, 10:00 Uhr“), sonst leer."""
    cur.execute("""SELECT start AT TIME ZONE 'Europe/Berlin' AS lokal FROM gespraechstermine WHERE lead_id=%s AND status='gebucht' AND start > now() ORDER BY start LIMIT 1""", (str(lid),))
    r = cur.fetchone()
    if not r:
        return ""
    t = r["lokal"]
    return f"{TAGE[t.weekday()]}, {t:%d.%m.%Y}, {t:%H:%M} Uhr"


def _video(cur, lid) -> str:
    from . import videolink
    cur.execute("SELECT video_link FROM gespraechstermine WHERE lead_id=%s AND status='gebucht' AND start > now() ORDER BY start LIMIT 1", (str(lid),))
    r = cur.fetchone()
    return videolink.aufloesen(cur, lid, r["video_link"] if r else None)


def _zahlen(a: dict) -> str:
    teile = []
    if a.get("A") not in (None, ""):
        teile.append(f"{a['A']} Anfragen pro Woche nicht sofort beantwortet")
    if a.get("W") not in (None, ""):
        teile.append(f"Auftragswert {a['W']} €")
    if a.get("q") not in (None, ""):
        teile.append(f"{a['q']} echte Anfragen pro Woche")
    if a.get("r") not in (None, ""):
        teile.append(f"{a['r']} % bleiben als Gewinn")
    return "; ".join(teile)


def uebersicht(cur, lid) -> dict:
    cur.execute("""SELECT l.*, s.name AS setter_name, c.name AS closer_name FROM leads l
                   LEFT JOIN vertriebspartner s ON s.id=l.vertriebspartner_id LEFT JOIN vertriebspartner c ON c.id=l.closer_id WHERE l.id=%s""", (str(lid),))
    l = cur.fetchone()
    cur.execute("SELECT antworten FROM lead_gespraechsbogen WHERE lead_id=%s", (str(lid),))
    r = cur.fetchone()
    a = (r["antworten"] if r else {}) or {}
    quelle = (l["quelle"] or "").replace("_", " ")
    kanal = a.get("kanal")
    return {
        "betrieb": l["firma"], "ansprechpartner": l["ansprechpartner"] or "", "telefon": l["telefon"] or "", "email": l["email"] or "",
        "termin": termin_text(cur, lid), "videolink": _video(cur, lid), "quelle": quelle + (" · " + l["erstellt_am"].strftime("%d.%m.%Y") if l.get("erstellt_am") else ""),
        "gesehen": a.get("u_gesehen", ""), "zitate": a.get("u_zitate", ""), "einwaende": a.get("u_einwaende", ""), "hinweise": a.get("u_hinweise", ""),
        "zahlen": _zahlen(a), "kanal": kanal or "", "verlust": a.get("verlust", ""), "auffindbarkeit": a.get("auffindbarkeit", ""), "ablauf": a.get("ablauf", ""),
        "ziel": a.get("ziel", ""), "ziel_nach": a.get("ziel_nach", ""), "entscheidung": a.get("entscheidung", ""), "entscheidung_nach": a.get("entscheidung_nach", ""),
        "setter": l["setter_name"] or "", "closer": l["closer_name"] or "",
        "zugriff": [x for x in (("Setter: " + l["setter_name"]) if l["setter_name"] else "", ("Closer: " + l["closer_name"]) if l["closer_name"] else "", "Markentrix-Administration") if x],
    }


def in_kundenakte(cur, lead: dict, kunden_id):
    """Legt die Übergabe zum Zeitpunkt des Kundenwerdens in der Kundenakte ab (nur für Markentrix, nicht im Kundenportal)."""
    inh = uebersicht(cur, lead["id"])
    cur.execute("""INSERT INTO kunden_uebergabe (kunden_id, lead_id, inhalt) VALUES (%s,%s,%s::jsonb)
                   ON CONFLICT (kunden_id) DO UPDATE SET inhalt=EXCLUDED.inhalt""", (str(kunden_id), str(lead["id"]), json.dumps(inh, default=str)))
