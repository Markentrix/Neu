"""Go-live-Checkliste und Abnahmeprotokoll. Das Team arbeitet eine Checkliste ab, der Kunde bestätigt die Abnahme im Portal.
Nach der Abnahme ist das Protokoll unveränderlich. Es löst nichts automatisch aus: Die Schlussrechnung stellt das Team selbst (Aufgabe)."""
from fastapi import HTTPException

from . import pdf, rechtstexte

VORLAGEN = {
    "website": ["Impressum vorhanden und vollständig", "Datenschutzerklärung vorhanden und zur Seite passend", "Einwilligungsabfrage (Cookies, eingebundene Dienste) geprüft",
                "Kontaktformular getestet: Nachricht kommt an", "Darstellung am Handy und am Computer geprüft", "Domain und Zertifikat (https) laufen", "Google-Unternehmensprofil verknüpft",
                "Alte Seiten sind weitergeleitet oder abgeschaltet", "Zugänge und Unterlagen übergeben", "Betreuung nach dem Start ist geklärt"],
    "ki": ["Testläufe oder Testanrufe durchgeführt", "Begrüßung und Texte vom Kunden freigegeben", "Weiterleitung bei Notfällen und unklaren Fällen eingerichtet", "Kundenzugang zum Portal eingerichtet",
           "Vertrag zur Auftragsverarbeitung (AVV) bestätigt", "Einweisung des Kunden durchgeführt", "Betreuung nach dem Start ist geklärt"],
    "sonstiges": ["Leistung gemäß Angebot erbracht", "Unterlagen und Zugänge übergeben", "Einweisung durchgeführt"],
}
ART_NAME = {"website": "Website", "ki": "KI-Automatisierung", "sonstiges": "Sonstiges"}


def vorlage(art: str) -> list:
    return [{"text": t, "status": "offen", "notiz": ""} for t in VORLAGEN.get(art, VORLAGEN["sonstiges"])]


def punkte_pruefen(punkte) -> list:
    out = []
    for p in punkte or []:
        t = " ".join(str(p.get("text", "")).split())[:300]
        if not t:
            continue
        s = p.get("status", "offen")
        if s not in ("offen", "erledigt", "entfaellt"):
            raise HTTPException(400, "Status eines Punktes: offen, erledigt oder entfällt.")
        out.append({"text": t, "status": s, "notiz": " ".join(str(p.get("notiz", "")).split())[:300]})
    if not out:
        raise HTTPException(400, "Die Checkliste braucht mindestens einen Punkt.")
    if len(out) > 40:
        raise HTTPException(400, "Höchstens 40 Punkte.")
    return out


def offene(punkte) -> int:
    return sum(1 for p in punkte if p["status"] == "offen")


STATUS_NAME = {"entwurf": "In Vorbereitung", "zur_abnahme": "Wartet auf Ihre Bestätigung", "abgenommen": "Abgenommen", "mit_maengeln": "Mit Hinweisen zurückgegeben"}


def protokoll_pdf(cur, a: dict) -> tuple[bytes, str]:
    f = rechtstexte.firma(cur)
    cur.execute("SELECT firma, kundennummer FROM kunden WHERE id=%s", (a["kunden_id"],))
    k = cur.fetchone()
    inhalt = [pdf.p("Abnahmeprotokoll", pdf.H1), pdf.p(f"{a['titel']} · {k['firma']} (Kundennr. {k['kundennummer']})", pdf.KLEIN), pdf.Spacer(1, 10),
              pdf.p(f"Projektart: {ART_NAME.get(a['projektart'], '')}. Stand: {STATUS_NAME.get(a['status'], a['status'])}."), pdf.Spacer(1, 8)]
    zeilen = [["Prüfpunkt", "Ergebnis", "Anmerkung"]]
    for p in a["punkte"]:
        zeilen.append([p["text"], {"erledigt": "erledigt", "entfaellt": "entfällt", "offen": "offen"}[p["status"]], p.get("notiz") or ""])
    inhalt.append(pdf.tabelle(zeilen[0], zeilen[1:], breiten=[100 * pdf.mm, 25 * pdf.mm, 45 * pdf.mm]))
    inhalt.append(pdf.Spacer(1, 12))
    if a["status"] == "abgenommen":
        inhalt.append(pdf.p(f"Der Auftraggeber hat die Leistung am {pdf.datum(a['abgenommen_am'])} um {a['abgenommen_am'].astimezone().strftime('%H:%M')} Uhr im Kundenportal abgenommen. "
                            f"Bestätigt von: {a['abgenommen_von']}."))
        if a.get("maengel"):
            inhalt.append(pdf.p("Vorbehalt bzw. Anmerkung bei der Abnahme: " + a["maengel"]))
    elif a["status"] == "mit_maengeln":
        inhalt.append(pdf.p(f"Der Auftraggeber hat die Abnahme am {pdf.datum(a['abgenommen_am'])} nicht bestätigt und folgende Hinweise gegeben: {a['maengel']}"))
    else:
        inhalt.append(pdf.p("Die Abnahme ist noch nicht bestätigt."))
    inhalt.append(pdf.Spacer(1, 6))
    inhalt.append(pdf.p("Dieses Protokoll wurde im Kundenportal erzeugt. Bestätigung mit Name, Zeitpunkt und technischer Kennung (IP-Adresse) ist im System gespeichert.", pdf.KLEIN))
    daten = pdf.dokument("Abnahmeprotokoll", f"Abnahmeprotokoll {a['titel']}", inhalt, f, "")
    return daten, f"Abnahmeprotokoll-{k['kundennummer']}.pdf"
