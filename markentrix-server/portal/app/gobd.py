"""Aufbewahrung und Verfahrensdokumentation (GoBD-Entwurf): Fristen je Belegart, Lückenprüfung der Nummernkreise, Dokument als PDF.
Alle Aussagen über das Portal stammen aus dem Ablauf im Code. Die Fristen sind eine Orientierung und müssen vom Steuerberater bestätigt werden."""
import re
from datetime import date

from . import pdf, rechtstexte

# (Belegart, Beispiele im Portal, Jahre, Grundlage, im Portal)
AUFBEWAHRUNG = [
    ("Ausgangsrechnungen, Stornos, Zahlungseingänge", "Rechnungen und Stornorechnungen, Zahlungen zu Rechnungen, E-Rechnung-XML", 8, "§ 147 Abs. 1 Nr. 4 und Abs. 3 AO (Buchungsbelege)", True),
    ("Eingangsrechnungen und Ausgabenbelege", "Ausgaben mit Beleg-Datei, E-Rechnung (PDF/XML) im Eingang", 8, "§ 147 Abs. 1 Nr. 4 und Abs. 3 AO (Buchungsbelege)", True),
    ("Angebote, Verträge, Geschäftsbriefe", "Angebote, Datenschutz-Verträge (AVV), Abnahmeprotokolle, Mails mit Kunden", 6, "§ 147 Abs. 1 Nr. 2, 3 und Abs. 3 AO, § 257 HGB (Handels- und Geschäftsbriefe)", True),
    ("Bücher, Aufzeichnungen, Jahresabschlüsse", "liegen beim Steuerberater bzw. in der Buchhaltung, nicht im Portal", 10, "§ 147 Abs. 1 Nr. 1 und Abs. 3 AO", False),
]
HINWEIS_FRIST = ("Die Frist läuft ab dem Ende des Kalenderjahres, in dem der Beleg entstanden ist. Die Zahlen sind eine Orientierung (Stand der Regeln nach dem Bürokratieentlastungsgesetz IV) "
                 "und müssen vom Steuerberater bestätigt werden. Nach Ablauf muss geprüft werden, ob die Daten gelöscht werden (Datenschutz). Das Portal löscht Belege nie von selbst.")
NUMMER = re.compile(r"-(\d{4})-(\d+)$")


def aufbewahren_bis(datum: date, jahre: int) -> date:
    return date(datum.year + jahre, 12, 31)


def luecken(nummern: list[str]) -> dict:
    """Prüft je Jahr, ob die laufenden Nummern von 1 bis zur größten ohne Lücke und ohne Doppel vergeben sind."""
    je_jahr: dict[int, list[int]] = {}
    unlesbar = []
    for n in nummern:
        m = NUMMER.search(n or "")
        if not m:
            unlesbar.append(n)
            continue
        je_jahr.setdefault(int(m.group(1)), []).append(int(m.group(2)))
    out = []
    for jahr in sorted(je_jahr):
        z = sorted(je_jahr[jahr])
        fehlt = [i for i in range(1, z[-1] + 1) if i not in set(z)]
        doppelt = sorted({i for i in z if z.count(i) > 1})
        out.append({"jahr": jahr, "anzahl": len(z), "hoechste": z[-1], "fehlen": fehlt[:20], "doppelt": doppelt[:20], "ok": not fehlt and not doppelt})
    return {"jahre": out, "unlesbar": unlesbar[:20]}


def pruefung(cur) -> dict:
    heute = date.today()
    cur.execute("SELECT art, nummer, datum FROM belege WHERE nummer IS NOT NULL")
    z = cur.fetchall()
    arten = {}
    for art in ("rechnung", "angebot"):
        nr = [r["nummer"] for r in z if r["art"] == art]
        arten[art] = {"anzahl": len(nr), **luecken(nr)}
    rech = [r["datum"] for r in z if r["art"] == "rechnung" and r["datum"]]
    aelteste = min(rech) if rech else None
    abgelaufen = sum(1 for d in rech if aufbewahren_bis(d, 8) < heute)
    cur.execute("SELECT count(*) AS n, min(datum) AS ab FROM ausgaben")
    a = cur.fetchone()
    return {"belege": arten, "aelteste_rechnung": aelteste, "aelteste_rechnung_bis": aufbewahren_bis(aelteste, 8) if aelteste else None, "rechnungen_frist_abgelaufen": abgelaufen,
            "ausgaben": a["n"], "aelteste_ausgabe": a["ab"], "aufbewahrung": [{"art": x[0], "beispiele": x[1], "jahre": x[2], "grundlage": x[3], "im_portal": x[4]} for x in AUFBEWAHRUNG],
            "hinweis": HINWEIS_FRIST}


def dokument(cur) -> tuple[bytes, str]:
    f = rechtstexte.firma(cur)
    heute = date.today()
    teile = [
        ("1. Zweck und Geltungsbereich",
         f"Diese Dokumentation beschreibt, wie {f['name'] or 'das Unternehmen'} Angebote, Rechnungen, Zahlungen und Ausgabenbelege im Markentrix-Portal erstellt, verarbeitet, protokolliert und aufbewahrt. "
         "Sie ist ein Entwurf und muss vom Steuerberater geprüft werden."),
        ("2. Entstehung von Angeboten und Rechnungen",
         "Angebote und Rechnungen werden als Entwurf angelegt. Solange der Beleg ein Entwurf ist, kann er geändert oder gelöscht werden. Erst beim Ausstellen vergibt das Portal die Belegnummer. "
         "Sie wird je Belegart und Kalenderjahr fortlaufend hochgezählt (Format: Präfix-Jahr-laufende Nummer). Ausgestellte Belege werden im Portal nicht mehr geändert; eine Korrektur erfolgt durch "
         "Storno und neuen Beleg. Die Anschrift des Empfängers wird zum Zeitpunkt des Ausstellens im Beleg festgehalten. Für Rechnungen kann ein XML-Datensatz für die E-Rechnung erzeugt werden."),
        ("3. Zahlungen und Mahnungen",
         "Zahlungseingänge werden zur Rechnung erfasst (Betrag, Datum). Der Status einer Rechnung ergibt sich daraus. Mahnstufen werden zur Rechnung gespeichert; der automatische Versand von Zahlungserinnerungen ist nur aktiv, wenn er eingeschaltet wurde."),
        ("4. Eingehende Belege (Ausgaben)",
         "Ausgaben werden mit Beleg-Datei erfasst (PDF, Bild oder XML). Bei einer E-Rechnung (ZUGFeRD oder XRechnung) werden die Felder direkt aus den Daten der Datei gelesen, die Original-Datei bleibt als Beleg gespeichert."),
        ("5. Protokollierung und Zugriff",
         "Wichtige Vorgänge (zum Beispiel das Ausstellen eines Belegs) werden mit Benutzer und Zeitpunkt in einem Protokoll gespeichert, das für die Anwendung nicht änderbar ist. "
         "Der Zugriff auf Finanzdaten ist an Rechte gebunden. Die Anmeldung kann mit Zwei-Faktor-Schutz abgesichert werden."),
        ("6. Datensicherung",
         "Die Datenbank wird täglich gesichert; ein Wiederherstellungstest läuft wöchentlich. Ob eine zusätzliche externe Sicherung eingerichtet ist, steht im Systemstatus des Portals."),
        ("7. Auswertung und Datenzugriff",
         "Rechnungen lassen sich als CSV, als ZIP mit den Belegen und im DATEV-Format exportieren. Damit stehen die Daten für den Steuerberater und für Prüfungen in auswertbarer Form bereit."),
        ("8. Aufbewahrung und Löschung",
         "Belege werden vom Portal nicht gelöscht. Beim Ende einer Kundenbeziehung werden Kontaktdaten entfernt, Belege bleiben wegen der Aufbewahrungspflicht erhalten (siehe Löschkonzept). "
         "Die Fristen stehen in der folgenden Tabelle."),
    ]
    inhalt = [pdf.p("Verfahrensdokumentation (Entwurf)", pdf.H1), pdf.p(f"Stand: {pdf.datum(heute)} · {f['name'] or ''}", pdf.KLEIN), pdf.Spacer(1, 8)]
    for titel, text in teile:
        inhalt += [pdf.p(titel, pdf.H2), pdf.p(text)]
    inhalt.append(pdf.tabelle(["Belegart", "Frist", "Grundlage"], [[x[0], f"{x[2]} Jahre", x[3]] for x in AUFBEWAHRUNG], breiten=[60 * pdf.mm, 20 * pdf.mm, 90 * pdf.mm]))
    inhalt += [pdf.Spacer(1, 6), pdf.p(HINWEIS_FRIST, pdf.KLEIN),
               pdf.p("9. Offene Punkte vor der Verwendung", pdf.H2),
               pdf.p("Vom Steuerberater prüfen lassen: Fristen, Beschreibung der Abläufe, Zuständigkeiten und die Frage, ob die Dokumentation für den Betrieb ausreicht. "
                     "Verantwortliche Person und Änderungshistorie dieses Dokuments bitte ergänzen."),
               pdf.Spacer(1, 10), pdf.p("Markentrix", pdf.TXT), pdf.p("Dieser Text wurde mit KI-Unterstützung vorbereitet.", pdf.KLEIN)]
    return pdf.dokument("Verfahrensdokumentation", "Verfahrensdokumentation (Entwurf)", inhalt, f, ""), f"Verfahrensdokumentation-{heute.isoformat()}.pdf"
