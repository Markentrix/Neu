"""Admin-Cockpit „Was braucht heute mich?“: nur Dinge, die eine Entscheidung oder einen Anstoß von dir brauchen, je mit einer Aktion."""
from fastapi import APIRouter, Depends, HTTPException

from .db import tx
from .routes_vertriebsteam import team
from .security import require_admin

admin = APIRouter(prefix="/api/admin")


def _punkt(art, titel, text, prio, aktion):
    return {"art": art, "titel": titel, "text": text, "prio": prio, "aktion": aktion}


@admin.get("/braucht-mich")
def braucht_mich(user: dict = Depends(require_admin)):
    punkte = []
    for t in team(user)["team"]:
        if t["ampel"] == "rot":
            kann = t["hat_zugang"]
            punkte.append(_punkt("vertriebler", t["name"], t["hinweis"], 1, {"typ": "erinnern", "id": t["id"], "text": "Erinnern"} if kann else {"typ": "link", "href": "#partner/" + str(t["id"]), "text": "Öffnen"}))
        elif t["rolle_offen"]:
            punkte.append(_punkt("rolle", t["name"], "Fragebogen abgegeben: Rolle bestätigen (Vorschlag: " + (t["vorschlag"] or "?") + ")", 2, {"typ": "link", "href": "#partner/" + str(t["id"]), "text": "Bestätigen"}))
    with tx("admin") as cur:
        cur.execute("SELECT count(*) AS n FROM leads WHERE status='neu'")
        n = cur.fetchone()["n"]
        if n:
            punkte.append(_punkt("leads", f"{n} neue{'r' if n == 1 else ''} Lead{'' if n == 1 else 's'}", "Noch niemand hat sie angefasst.", 1, {"typ": "link", "href": "#leads?status=neu", "text": "Anrufen"}))
        cur.execute("""SELECT count(*) AS n, coalesce(sum(betrag_cent),0) AS summe FROM provisionen WHERE status='berechnet'""")
        pv = cur.fetchone()
        if pv["n"]:
            punkte.append(_punkt("provisionen", f"{pv['n']} Provisionen warten auf Freigabe", "Im Monatsabschluss prüfen und freigeben.", 2, {"typ": "link", "href": "#monatsabschluss", "text": "Abschluss starten"}))
        cur.execute("""SELECT f.id, f.titel, k.firma, k.id AS kid, (current_date - f.angefragt_am::date) AS tage FROM kundenfreigaben f JOIN kunden k ON k.id=f.kunden_id
                       WHERE f.status='wartet' AND f.angefragt_am < now() - interval '3 days' ORDER BY f.angefragt_am LIMIT 5""")
        for z in cur.fetchall():
            punkte.append(_punkt("freigabe", z["firma"], f"Freigabe „{z['titel']}“ wartet seit {z['tage']} Tagen beim Kunden", 2, {"typ": "link", "href": "#kunde/" + str(z["kid"]), "text": "Öffnen"}))
        cur.execute("""SELECT id, titel, faellig_am FROM aufgaben WHERE status='offen' AND faellig_am < current_date AND (zustaendig IS NULL OR zustaendig=%s) ORDER BY faellig_am LIMIT 5""", (user.get("email"),))
        for z in cur.fetchall():
            punkte.append(_punkt("aufgabe", z["titel"], "Überfällig seit " + z["faellig_am"].strftime("%d.%m."), 2, {"typ": "erledigt", "id": z["id"], "text": "Erledigt"}))
        cur.execute("""SELECT id, titel, auto_schluessel FROM aufgaben WHERE status='offen' AND (auto_schluessel LIKE 'abschluss-%%' OR auto_schluessel LIKE 'closer-gesucht-%%') ORDER BY erstellt_am LIMIT 8""")
        for z in cur.fetchall():
            gesucht = z["auto_schluessel"].startswith("closer-gesucht-")
            punkte.append(_punkt("abschluss" if not gesucht else "closer", z["titel"], "Closer gesucht: Kein anderer Closer frei, bitte im Lead zuteilen." if gesucht else "Der Kunde sagt Ja: Kunden anlegen, Vertrag prüfen.", 1, {"typ": "erledigt", "id": z["id"], "text": "Erledigt"}))
        cur.execute("""SELECT l.id, l.firma, v.name AS closer, (extract(epoch FROM now() - l.closer_zugeteilt_am) / 3600)::int AS std FROM leads l JOIN vertriebspartner v ON v.id = l.closer_id
                       WHERE l.closer_gesehen_am IS NULL AND l.closer_zugeteilt_am < now() - interval '24 hours' AND l.status NOT IN ('gewonnen','verloren','tot','gesperrt','consent_ausstehend') ORDER BY l.closer_zugeteilt_am LIMIT 5""")
        for z in cur.fetchall():
            punkte.append(_punkt("uebergabe", z["firma"], f"Übergabe an {z['closer']} seit {z['std']} Stunden nicht geöffnet", 2, {"typ": "link", "href": "#leads", "text": "Öffnen"}))
        cur.execute("""SELECT b.id, b.nummer, k.firma, (current_date - b.faellig_am) AS tage FROM belege b JOIN kunden k ON k.id=b.kunden_id
                       WHERE b.art='rechnung' AND b.status IN ('gestellt','versendet') AND b.faellig_am < current_date AND b.nummer IS NOT NULL ORDER BY b.faellig_am LIMIT 5""")
        for z in cur.fetchall():
            punkte.append(_punkt("rechnung", z["firma"], f"Rechnung {z['nummer']} seit {z['tage']} Tagen überfällig", 1, {"typ": "link", "href": "#beleg/" + str(z["id"]), "text": "Öffnen"}))
        cur.execute("SELECT count(*) AS n FROM hilfe_rueckmeldungen WHERE art='fehler' AND NOT geloest AND status='offen'")
        f = cur.fetchone()["n"]
        if f:
            punkte.append(_punkt("fehler", f"{f} Fehlermeldung{'' if f == 1 else 'en'} von Nutzern", "Jemand ist im Portal auf einen Fehler gestoßen.", 1, {"typ": "link", "href": "#uebersicht", "text": "Ansehen"}))
    punkte.sort(key=lambda p: p["prio"])
    return {"punkte": punkte, "anzahl": len(punkte)}


@admin.get("/kunden/{kid}/naechster-schritt")
def kunde_naechster_schritt(kid: str, user: dict = Depends(require_admin)):
    """Der eine nächste Schritt für diesen Kunden (der erste Treffer von oben): überfällige Rechnung, wartende Freigabe, ungelesene Nachricht, Onboarding, fehlender Datenschutz-Vertrag."""
    from .routes_avv import fehlende
    with tx("admin") as cur:
        try:
            cur.execute("SELECT id, firma, status FROM kunden WHERE id=%s", (kid,))
        except Exception:
            raise HTTPException(404, "Kunde nicht gefunden.")
        k = cur.fetchone()
        if not k:
            raise HTTPException(404, "Kunde nicht gefunden.")
        cur.execute("""SELECT id, nummer, (current_date - faellig_am) AS tage FROM belege WHERE kunden_id=%s AND art='rechnung' AND status IN ('gestellt','versendet')
                       AND faellig_am < current_date AND nummer IS NOT NULL ORDER BY faellig_am LIMIT 1""", (kid,))
        r = cur.fetchone()
        if r:
            return {"schritt": {"art": "rechnung", "titel": f"Rechnung {r['nummer']} ist seit {r['tage']} Tagen überfällig", "text": "Zahlungserinnerung prüfen oder Zahlungseingang bestätigen.", "link": "#beleg/" + str(r["id"]), "knopf": "Rechnung öffnen"}}
        cur.execute("""SELECT id FROM tickets WHERE kunden_id=%s AND status <> 'erledigt' AND team_ungelesen ORDER BY geaendert_am LIMIT 1""", (kid,))
        t = cur.fetchone()
        if t:
            return {"schritt": {"art": "nachricht", "titel": "Eine Nachricht des Kunden wartet auf Antwort", "text": "Ungelesen im Postfach.", "link": "#postfach/" + str(t["id"]), "knopf": "Antworten"}}
        cur.execute("""SELECT titel, (current_date - angefragt_am::date) AS tage FROM kundenfreigaben WHERE kunden_id=%s AND status='wartet' AND angefragt_am < now() - interval '3 days' ORDER BY angefragt_am LIMIT 1""", (kid,))
        f = cur.fetchone()
        if f:
            return {"schritt": {"art": "freigabe", "titel": f"Freigabe „{f['titel']}“ wartet seit {f['tage']} Tagen", "text": "Beim Kunden nachfragen, damit es weitergeht.", "link": "#freigaben", "knopf": "Freigaben ansehen"}}
        cur.execute("SELECT count(*) AS n FROM onboarding_punkte WHERE kunden_id=%s AND NOT erledigt", (kid,))
        n = cur.fetchone()["n"]
        if k["status"] == "onboarding" and n:
            return {"schritt": {"art": "onboarding", "titel": f"Onboarding: {n} Punkt{'e' if n != 1 else ''} offen", "text": "Die offenen Punkte im Abschnitt „Onboarding“ weiter unten abarbeiten.", "link": "#onboarding", "knopf": "Onboarding-Übersicht"}}
        if any(str(x["id"]) == str(kid) for x in fehlende(cur)):
            return {"schritt": {"art": "avv", "titel": "Der Datenschutz-Vertrag (AVV) fehlt", "text": "Im Abschnitt „Datenschutz-Vertrag“ weiter unten erstellen und senden.", "link": "", "knopf": ""}}
    return {"schritt": None}
