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
    d = {
        "betrieb": l["firma"], "ansprechpartner": l["ansprechpartner"] or "", "telefon": l["telefon"] or "", "email": l["email"] or "",
        "termin": termin_text(cur, lid), "videolink": _video(cur, lid), "quelle": quelle + (" · " + l["erstellt_am"].strftime("%d.%m.%Y") if l.get("erstellt_am") else ""),
        "gesehen": a.get("u_gesehen", ""), "zitate": a.get("u_zitate", ""), "einwaende": a.get("u_einwaende", ""), "hinweise": a.get("u_hinweise", ""),
        "zahlen": _zahlen(a), "kanal": kanal or "", "verlust": a.get("verlust", ""), "auffindbarkeit": a.get("auffindbarkeit", ""), "ablauf": a.get("ablauf", ""),
        "ziel": a.get("ziel", ""), "ziel_nach": a.get("ziel_nach", ""), "entscheidung": a.get("entscheidung", ""), "entscheidung_nach": a.get("entscheidung_nach", ""),
        "setter": l["setter_name"] or "", "closer": l["closer_name"] or "",
        "ort": (l.get("ort") or ""), "branche": (l.get("branche") or ""), "website": (l.get("website") or ""), "rahmen": a.get("rahmen", ""), "u_ansprechpartner": a.get("u_ansprechpartner", ""), "u_leistung": a.get("u_leistung", ""), "zusagen": a.get("u_zusagen", ""), "quellen": {k[:-7]: v for k, v in a.items() if k.endswith("_quelle")}, "zugriff": [x for x in (("Setter: " + l["setter_name"]) if l["setter_name"] else "", ("Closer: " + l["closer_name"]) if l["closer_name"] else "", "Markentrix-Administration") if x],
    }
    status = l.get("uebergabe_status") or (("uebergeben" if not l.get("closer_gesehen_am") else "uebernommen") if l.get("closer_id") else None)
    d["uebergabe_status"] = status
    d["rueckfrage"] = l.get("uebergabe_rueckfrage") or ""
    d["naechste_aktion_bei"] = {"uebergeben": "closer", "uebernommen": "closer", "rueckfrage": "setter"}.get(status or "", "")
    d["naechste_aktion"] = {"uebergeben": "Der Closer prüft die Übergabe und übernimmt sie oder fragt nach.", "uebernommen": "Der Closer führt das Beratungsgespräch.",
                            "rueckfrage": "Der Setter ergänzt die Übergabe zur Rückfrage des Closers."}.get(status or "", "")
    d["bereiche"] = bereiche(d)
    d["zusammenfassung"] = zusammenfassung(d)
    return d



def in_kundenakte(cur, lead: dict, kunden_id):
    """Legt die Übergabe zum Zeitpunkt des Kundenwerdens in der Kundenakte ab (nur für Markentrix, nicht im Kundenportal)."""
    inh = uebersicht(cur, lead["id"])
    cur.execute("""INSERT INTO kunden_uebergabe (kunden_id, lead_id, inhalt) VALUES (%s,%s,%s::jsonb)
                   ON CONFLICT (kunden_id) DO UPDATE SET inhalt=EXCLUDED.inhalt""", (str(kunden_id), str(lead["id"]), json.dumps(inh, default=str)))


# ---- Strukturierte Übergabe für den Closer (Bereiche A bis G), Zusammenfassung, Herkunft der Angaben und Prüfung vor dem Übergeben ----
QUELLE_TEXT = {"bestaetigt": "Vom Interessenten bestätigt", "einschaetzung": "Einschätzung des Setters", "offen": "Noch zu klären"}
# Felder, die immer eine Einschätzung des Setters sind (nicht im Wortlaut des Interessenten)
_EINSCHAETZUNG = {"gesehen", "hinweise", "u_leistung"}


def _quelle(u: dict, schluessel: str, wert: str) -> str:
    """Herkunft einer Angabe: leer = noch zu klären; sonst die gewählte Herkunft, Standard „vom Interessenten bestätigt“."""
    if not str(wert or "").strip():
        return "offen"
    if schluessel in _EINSCHAETZUNG:
        return "einschaetzung"
    q = (u.get("quellen") or {}).get(schluessel)
    return q if q in QUELLE_TEXT else "bestaetigt"


def _ziel_text(u: dict, k: str) -> str:
    return " – ".join(x for x in (u.get(k, ""), u.get(k + "_nach", "")) if x)


def bereiche(u: dict) -> list:
    """Die sieben Bereiche der Übergabe. Jedes Feld hat label, wert und quelle; die Oberfläche zeigt nur Felder mit Inhalt und sammelt die offenen unter „Noch zu klären“."""
    def f(label, schluessel, wert=None, offen_zeigen=False):
        w = u.get(schluessel, "") if wert is None else wert
        return {"label": label, "wert": w, "quelle": _quelle(u, schluessel, w), "zeigen_wenn_leer": offen_zeigen}
    return [
        {"id": "A", "titel": "Unternehmen", "felder": [f("Firmenname", "betrieb", u.get("betrieb")), f("Branche", "branche"), f("Standort und Einzugsgebiet", "ort"), f("Website", "website")]},
        {"id": "B", "titel": "Ansprechpartner", "felder": [f("Name", "ansprechpartner"), f("Funktion und Rolle bei der Entscheidung", "u_ansprechpartner"),
                                                             f("Kontakt", "telefon", " · ".join(x for x in (u.get("telefon"), u.get("email")) if x)), f("Weitere Entscheider", "entscheidung", _ziel_text(u, "entscheidung"), True)]},
        {"id": "C", "titel": "Bedarf und Ziel", "felder": [f("Konkretes Anliegen", "verlust"), f("Gewünschte Verbesserung", "ziel", _ziel_text(u, "ziel"), True), f("Wichtigste aktuelle Schwierigkeit", "ablauf"), f("Vermuteter Leistungsbereich (vorläufig)", "u_leistung")]},
        {"id": "D", "titel": "Ausgangslage", "felder": [f("Weg zu neuen Kunden", "auffindbarkeit"), f("Kanal der verpassten Anfragen", "kanal"), f("Zahlen", "zahlen"), f("Das hat der Setter gesehen", "gesehen")]},
        {"id": "E", "titel": "Kaufbereitschaft und Rahmen", "felder": [f("Anlass, Start und Rahmen (Budget)", "rahmen", None, True), f("Entscheidungsprozess", "entscheidung", _ziel_text(u, "entscheidung"), True)]},
        {"id": "F", "titel": "Gesprächsverlauf", "felder": [f("Aussagen in seinen Worten", "zitate"), f("Einwände", "einwaende"), f("Hinweise des Setters", "hinweise"), f("Intern bestätigte Zusagen", "zusagen")]},
        {"id": "G", "titel": "Termin und nächste Aktion", "felder": [f("Termin", "termin"), f("Video-Link", "videolink"), f("Setter", "setter"), f("Zuständiger Closer", "closer", None, True)]},
    ]


def zusammenfassung(u: dict) -> list:
    """Kurze Zusammenfassung für den Closer in vier Sätzen, nur aus vorhandenen Angaben; Fehlendes steht ehrlich bei „Noch zu klären“."""
    def kurz(t, n=200):
        t = " ".join(str(t or "").split())
        return t if len(t) <= n else t[:n - 1].rstrip() + "…"
    ziel = kurz(_ziel_text(u, "ziel")) or kurz(u.get("verlust"))
    offen = [x for x, v in (("Budget und Zeitpunkt", u.get("rahmen")), ("Entscheidungsprozess", _ziel_text(u, "entscheidung")), ("Ziel", _ziel_text(u, "ziel"))) if not str(v or "").strip()]
    zeilen = [f"Das Unternehmen {u.get('betrieb') or ''} möchte {ziel}." if ziel else f"Das Unternehmen {u.get('betrieb') or ''}: Ein Ziel ist noch nicht festgehalten."]
    zeilen.append(f"Aktuell besteht das Problem: {kurz(u.get('verlust') or u.get('ablauf'))}." if (u.get("verlust") or u.get("ablauf")) else "Das aktuelle Problem ist noch nicht festgehalten.")
    zeilen.append(f"Der Ansprechpartner erwartet vom Gespräch: {kurz(_ziel_text(u, 'ziel') or u.get('u_ansprechpartner'))}." if (_ziel_text(u, "ziel") or u.get("u_ansprechpartner")) else "Was der Ansprechpartner vom Gespräch erwartet, ist noch zu klären.")
    zeilen.append("Noch zu klären: " + (", ".join(offen) if offen else "nichts Wesentliches offen") + ".")
    return zeilen


def pruefung(cur, lid, closer_id=None) -> dict:
    """Mindestangaben vor dem Übergeben (müssen vorhanden sein) und Hinweise (blockieren nicht). Rückgabe: mindest [{id,text,ok}], fehlt [Text], hinweise [Text]."""
    u = uebersicht(cur, lid)
    cur.execute("SELECT status, telefon, email FROM leads WHERE id=%s", (str(lid),))
    l = cur.fetchone() or {}
    termin_noetig = l.get("status") == "termin"
    bedarf = any(str(u.get(k) or "").strip() for k in ("verlust", "ziel", "ablauf", "auffindbarkeit", "gesehen", "zitate"))
    interesse = l.get("status") in ("antwort", "termin", "angebot") or bool(u.get("termin"))
    mindest = [
        {"id": "unternehmen", "text": "Unternehmen ist erkennbar", "ok": bool(str(u.get("betrieb") or "").strip())},
        {"id": "ansprechpartner", "text": "Ansprechpartner ist erreichbar (Telefon oder E-Mail)", "ok": bool((l.get("telefon") or "").strip() or (l.get("email") or "").strip())},
        {"id": "bedarf", "text": "Gesprächsanlass oder Bedarf ist festgehalten (Gesprächsbogen oder Übergabe)", "ok": bedarf},
        {"id": "interesse", "text": "Interesse am Beratungsgespräch ist dokumentiert (Antwort des Interessenten oder gebuchter Termin)", "ok": interesse},
    ]
    if termin_noetig:
        mindest.append({"id": "termin", "text": "Der abgestimmte Termin ist gebucht", "ok": bool(u.get("termin"))})
    mindest.append({"id": "closer", "text": "Ein Closer ist ausgewählt", "ok": bool(closer_id)})
    hinweise = []
    if not str(u.get("rahmen") or "").strip():
        hinweise.append("Budget und Zeitpunkt sind noch zu klären. Das ist kein Hindernis, der Closer sieht es als offen.")
    if not str(_ziel_text(u, "entscheidung")).strip():
        hinweise.append("Der Entscheidungsprozess ist noch zu klären. Das ist kein Hindernis, der Closer sieht es als offen.")
    if not str(u.get("ansprechpartner") or "").strip():
        hinweise.append("Ein Name des Ansprechpartners fehlt. Der Closer weiß sonst nicht, wen er anspricht.")
    return {"mindest": mindest, "fehlt": [m["text"] for m in mindest if not m["ok"] and m["id"] != "closer"], "hinweise": hinweise}
