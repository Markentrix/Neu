"""Verzeichnis der Verarbeitungstätigkeiten nach Art. 30 DSGVO (Entwurf für den Anwalt).
Die Standardeinträge beschreiben, was das Portal tatsächlich verarbeitet (aus Code, Löschkonzept und AVV abgeleitet); der Admin kann Notizen und eigene Tätigkeiten ergänzen."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from . import avv_text, einstellungen, pdf, rechtstexte
from .db import tx
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin/verzeichnis")

# Teil A: Markentrix als Verantwortlicher (Art. 30 Abs. 1). Felder: Zweck, Betroffene, Daten, Rechtsgrundlage, Empfänger, Löschfrist
EIGENE = [
    {"id": "kunden", "name": "Kunden- und Vertragsverwaltung", "zweck": "Anbahnung, Abschluss und Abwicklung von Verträgen, Support, Abnahmen",
     "betroffene": "Ansprechpartner und Inhaber von Kundenbetrieben", "daten": "Name, Firma, Anschrift, E-Mail, Telefon, Vertrags-, Angebots- und Supportdaten, Zugangsdaten",
     "grundlage": "Art. 6 Abs. 1 lit. b DSGVO (Vertrag)", "empfaenger": "Hosting (Hetzner), E-Mail (Google), Steuerberater",
     "frist": "Vertragsdaten 6 Jahre (Geschäftsbriefe), nach Vertragsende Offboarding: Inhalte und Benutzer gelöscht, Stammdaten anonymisiert"},
    {"id": "buchhaltung", "name": "Rechnungswesen und Zahlungen", "zweck": "Rechnungsstellung, Zahlungsüberwachung, Mahnwesen, SEPA-Lastschrift, Steuerberater-Export",
     "betroffene": "Kunden, Lieferanten", "daten": "Rechnungs- und Zahlungsdaten, IBAN und Mandatsdaten, Belege",
     "grundlage": "Art. 6 Abs. 1 lit. b und c DSGVO (Vertrag, gesetzliche Pflicht)", "empfaenger": "Steuerberater, Zahlungsdienstleister",
     "frist": "Rechnungen und Buchungsbelege 8 Jahre (Orientierung, Steuerberater bestätigt); Löschung nur nach Prüfung"},
    {"id": "leads", "name": "Neukunden-Akquise (Leads, Vertrieb)", "zweck": "Ansprache und Betreuung von Interessenten, Angebote, Terminbuchung",
     "betroffene": "Inhaber und Mitarbeiter von Betrieben (Interessenten)", "daten": "Name, Firma, Telefon, E-Mail, Webseite, Gesprächsnotizen, Anrufprotokoll, Verlauf",
     "grundlage": "Art. 6 Abs. 1 lit. f DSGVO (berechtigtes Interesse, Rechtsprüfung durch Anwalt offen), bei Funnel-Anfragen lit. a (Einwilligung)",
     "empfaenger": "Vertriebspartner (nur eigene Leads), Hosting (Hetzner), E-Mail (Google)", "frist": "12 Monate nach letzter Aktivität; verlorene Leads 365 Tage; Sperrliste bleibt bestehen"},
    {"id": "funnel", "name": "Website-Check (Landingpage)", "zweck": "Automatische Prüfung der Website eines Interessenten, Ergebnis per Mail, Nachfassen",
     "betroffene": "Interessenten, die das Formular ausfüllen", "daten": "Name, E-Mail, Telefon, Website, Prüfergebnis, Einwilligung mit Zeitpunkt",
     "grundlage": "Art. 6 Abs. 1 lit. a DSGVO (Einwilligung)", "empfaenger": "Hosting (Hetzner), optional Google PageSpeed (Webseiten-Adresse)", "frist": "wie Leads (12 Monate); Abmeldung jederzeit über Link"},
    {"id": "partner", "name": "Vertriebspartner (Handelsvertreter)", "zweck": "Vertrag, Einarbeitung, Provisionsabrechnung, Verpflichtung auf Vertraulichkeit",
     "betroffene": "Vertriebspartner, Praktikanten", "daten": "Name, Kontakt, Vertragsdaten, Bankverbindung (nur mit Vertrag), Provisionen, Fragebogen-Auswertung, Bestätigungen mit Zeitpunkt und IP",
     "grundlage": "Art. 6 Abs. 1 lit. b DSGVO (Vertrag), Fragebogen: Art. 6 Abs. 1 lit. f", "empfaenger": "Steuerberater (Provisionen), Hosting (Hetzner)",
     "frist": "Provisionsabrechnungen 8 Jahre (Orientierung); Bestätigungen bis Vertragsende plus Verjährungsfrist, Anwalt bestätigt"},
    {"id": "sicherheit", "name": "Benutzerkonten und IT-Sicherheit", "zweck": "Anmeldung, Zwei-Faktor, Missbrauchsabwehr, Nachvollziehbarkeit",
     "betroffene": "Alle Benutzer (Kunden, Vertrieb, Admin)", "daten": "E-Mail, Name, Passwort-Hash, Login-Protokoll (gekürzte IP, Gerät), Audit-Log, Sitzungen",
     "grundlage": "Art. 6 Abs. 1 lit. f DSGVO, Art. 32 DSGVO", "empfaenger": "Hosting (Hetzner)", "frist": "Login-Protokoll 180 Tage, Audit-Log 12 Monate, Sitzungen bis Ablauf"},
    {"id": "mail", "name": "E-Mail-Versand und Kommunikation", "zweck": "Versand von Angeboten, Rechnungen, Hinweisen und Nachrichten; Zustellkontrolle",
     "betroffene": "Kunden, Leads, Vertriebspartner", "daten": "Empfängeradresse, Betreff, Zeitpunkt, Zustellstatus; Mailinhalte in Postfach und Portal",
     "grundlage": "Art. 6 Abs. 1 lit. b und f DSGVO", "empfaenger": "E-Mail-Anbieter (Google)", "frist": "Mail-Protokoll 90 Tage, Nachrichten im Portal nach Löschkonzept"},
    {"id": "datenschutz", "name": "Datenschutzorganisation", "zweck": "Betroffenenanfragen, Datenpannen-Register, Löschkonzept, Verträge zur Auftragsverarbeitung",
     "betroffene": "Betroffene, die Anfragen stellen; Betroffene einer Datenpanne", "daten": "Anfragedaten, Vorfallbeschreibung, Nachweise",
     "grundlage": "Art. 6 Abs. 1 lit. c DSGVO (Art. 12 bis 22, 33, 34)", "empfaenger": "Aufsichtsbehörde (im Meldefall), Anwalt", "frist": "Register wird nicht gelöscht (Nachweis, Rechenschaftspflicht)"},
]
# Teil B: Markentrix als Auftragsverarbeiter für Kunden (Art. 30 Abs. 2)
AUFTRAG = [
    {"id": "a_portal", "name": "Kundenportal und Anfragenverwaltung", "kategorien": "Anfragen, Kontakte, Termine, Nachrichten, Dokumente des Kunden", "betroffene": "Kunden und Interessenten der Auftraggeber"},
    {"id": "a_web", "name": "Website-Dienste (Kontaktformular, Terminbuchung, Statistik, Shop, Gutscheine)", "kategorien": "Name, Kontaktdaten, Wunschtermin, Bestelldaten, Gutscheindaten, Besuchsstatistik ohne Cookies", "betroffene": "Website-Besucher und Kunden der Auftraggeber"},
    {"id": "a_ki", "name": "KI-Assistent und Telefon-Assistent", "kategorien": "Chat- und Gesprächsinhalte, Rufnummern, Zusammenfassungen", "betroffene": "Anrufer und Chat-Nutzer der Auftraggeber"},
]
DRITTLAND = "Übermittlungen in Drittländer nur über die in der Liste der Unterauftragsverarbeiter genannten Anbieter mit Garantien (Data Privacy Framework oder Standardvertragsklauseln)."
TOM = "Technische und organisatorische Maßnahmen: siehe Anlage der AVV (Zugriffsschutz mit Rollen und Zwei-Faktor, Verschlüsselung der Verbindung, mandantengetrennte Datenbank mit Zeilensicherheit, Protokollierung, tägliche Sicherung mit Wiederherstellungstest)."


def _lesen(cur) -> dict:
    w = einstellungen.lesen(cur, "verzeichnis") or {}
    return {"notizen": w.get("notizen") or {}, "eigene": w.get("eigene") or [], "geprueft_am": w.get("geprueft_am") or "", "geprueft_von": w.get("geprueft_von") or ""}


def daten(cur) -> dict:
    w = _lesen(cur)
    f = rechtstexte.firma(cur)
    cur.execute("SELECT count(*) AS n FROM kunden WHERE status <> 'beendet'")
    kunden = cur.fetchone()["n"]
    return {
        "verantwortlicher": {"name": f.get("name") or "", "inhaber": f.get("inhaber") or "", "anschrift": ", ".join(x for x in (f.get("strasse"), " ".join(y for y in (f.get("plz"), f.get("ort")) if y)) if x), "email": f.get("email") or ""},
        "eigene": [{**e, "notiz": w["notizen"].get(e["id"], ""), "standard": True} for e in EIGENE] + [{**e, "standard": False, "notiz": w["notizen"].get(e["id"], "")} for e in w["eigene"]],
        "auftrag": [{**e, "notiz": w["notizen"].get(e["id"], "")} for e in AUFTRAG], "auftraggeber_anzahl": kunden,
        "dienstleister": [{"name": u[0], "zweck": u[1], "modul": u[2], "ort": u[3], "garantien": u[4]} for u in avv_text.UNTERAUFTRAGSVERARBEITER],
        "drittland": DRITTLAND, "tom": TOM, "geprueft_am": w["geprueft_am"], "geprueft_von": w["geprueft_von"],
        "hinweis": "Entwurf, aus den tatsächlichen Abläufen des Portals abgeleitet. Rechtsgrundlagen und Fristen bitte vom Anwalt prüfen lassen.",
    }


@router.get("")
def lesen(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return daten(cur)


class EigeneIn(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    zweck: str = Field(max_length=500)
    betroffene: str = Field(default="", max_length=300)
    daten: str = Field(default="", max_length=500)
    grundlage: str = Field(default="", max_length=300)
    empfaenger: str = Field(default="", max_length=300)
    frist: str = Field(default="", max_length=300)


class VerzeichnisIn(BaseModel):
    notizen: dict[str, str] = Field(default_factory=dict, max_length=60)
    eigene: list[EigeneIn] = Field(default_factory=list, max_length=30)
    geprueft_am: str = Field(default="", max_length=10)
    geprueft_von: str = Field(default="", max_length=120)


@router.put("")
def speichern(d: VerzeichnisIn, user: dict = Depends(require_admin)):
    if d.geprueft_am:
        try:
            date.fromisoformat(d.geprueft_am)
        except ValueError:
            raise HTTPException(400, "Das Prüfdatum ist ungültig.")
    ids = {e["id"] for e in EIGENE} | {e["id"] for e in AUFTRAG}
    eigene = [{**e.model_dump(), "id": f"x{i + 1}"} for i, e in enumerate(d.eigene)]
    notizen = {k: v.strip()[:1000] for k, v in d.notizen.items() if v.strip() and (k in ids or k in {e["id"] for e in eigene})}
    with tx("admin") as cur:
        einstellungen.schreiben(cur, "verzeichnis", {"notizen": notizen, "eigene": eigene, "geprueft_am": d.geprueft_am, "geprueft_von": d.geprueft_von.strip()})
        audit(cur, user, "verzeichnis_gespeichert", None, {"eigene": len(eigene)})
    return {"ok": True}


@router.get("/verzeichnis.pdf")
def pdf_datei(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        d = daten(cur)
        f = rechtstexte.firma(cur)
    v = d["verantwortlicher"]
    inhalt = [pdf.p("Verzeichnis der Verarbeitungstätigkeiten (Entwurf)", pdf.H1), pdf.p(f"Stand: {pdf.datum(date.today())} · Art. 30 DSGVO", pdf.KLEIN), pdf.Spacer(1, 6),
              pdf.p("1. Verantwortlicher", pdf.H2), pdf.p(f"{v['name']}, Inhaber: {v['inhaber']}, {v['anschrift']}, {v['email']}"),
              pdf.p("2. Verarbeitungstätigkeiten als Verantwortlicher (Art. 30 Abs. 1)", pdf.H2)]
    for e in d["eigene"]:
        inhalt += [pdf.p(e["name"], pdf.H2)]
        inhalt.append(pdf.tabelle(["Merkmal", "Angabe"], [["Zweck", e["zweck"]], ["Betroffene", e["betroffene"]], ["Daten", e["daten"]], ["Rechtsgrundlage", e["grundlage"]],
                                                         ["Empfänger", e["empfaenger"]], ["Löschfrist", e["frist"]]] + ([["Notiz", e["notiz"]]] if e["notiz"] else []), breiten=[35 * pdf.mm, 135 * pdf.mm]))
    inhalt.append(pdf.p("3. Verarbeitung im Auftrag für Kunden (Art. 30 Abs. 2)", pdf.H2))
    inhalt.append(pdf.p(f"Auftraggeber: aktuell {d['auftraggeber_anzahl']} Kunden (Liste im Portal unter Kunden, Verträge unter Datenschutz-Verträge). Die Kategorien der Verarbeitung:"))
    inhalt.append(pdf.tabelle(["Tätigkeit", "Kategorien", "Betroffene"], [[e["name"], e["kategorien"], e["betroffene"]] for e in d["auftrag"]], breiten=[55 * pdf.mm, 70 * pdf.mm, 45 * pdf.mm]))
    inhalt += [pdf.p(d["drittland"]), pdf.p(d["tom"]), pdf.p("4. Eingesetzte Dienstleister (Unterauftragsverarbeiter)", pdf.H2),
               pdf.tabelle(["Dienstleister", "Zweck", "Standort", "Garantien"], [[u["name"], u["zweck"], u["ort"], u["garantien"]] for u in d["dienstleister"]], breiten=[40 * pdf.mm, 55 * pdf.mm, 35 * pdf.mm, 40 * pdf.mm]),
               pdf.Spacer(1, 8), pdf.p(f"Zuletzt geprüft: {d['geprueft_am'] or 'noch nicht'} {('von ' + d['geprueft_von']) if d['geprueft_von'] else ''}", pdf.KLEIN),
               pdf.p("Markentrix", pdf.TXT), pdf.p("Dieser Text wurde mit KI-Unterstützung vorbereitet.", pdf.KLEIN)]
    return Response(pdf.dokument("Verzeichnis der Verarbeitungstätigkeiten", "Verzeichnis der Verarbeitungstätigkeiten (Entwurf)", inhalt, f, ""), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="Verarbeitungsverzeichnis-{date.today().isoformat()}.pdf"'})
