"""Zeitleiste: alles, was bei einem Kunden oder Lead passiert ist, an einer Stelle (Mails, Anmeldungen, Aufträge, Anfragen, Aufgaben, Termine, Rechnungsschritte, Notizen),
dazu „Als Nächstes“: offene Aufgaben, anstehende Termine und offene Rechnungen. Nur lesen."""
from fastapi import APIRouter, Depends, HTTPException
from psycopg import errors

from .db import tx
from .security import require_admin, require_vertrieb

router = APIRouter(prefix="/api")

AUDIT_TEXT = {"beleg_gesendet": "Beleg per Mail gesendet", "rechnung_bezahlt": "Rechnung als bezahlt gebucht", "rechnung_storniert": "Rechnung storniert", "angebot_erinnert": "Angebot nachgefasst",
              "terminvorschlag_nachgefasst": "Terminvorschlag nachgefasst", "mail_zurueck": "Mail als Rückläufer markiert", "mail_zurueck_aufgehoben": "Rückläufer-Markierung aufgehoben",
              "rechnungen_export": "Rechnungen exportiert", "datev_export": "DATEV-Export erstellt"}
AUDIT_TEXT.update({
    "lead_zusammenfassung_gesendet": "Zusammenfassung Erstgespräch gesendet", "lead_zusammenfassung_entwurf": "Zusammenfassung Erstgespräch vorbereitet",
    "lead_leitfaden": "Gesprächsleitfaden erstellt",
    "lead_closer": "Closer zugeteilt", "vertrieb_rollen_einstellung": "Rollen und Provisionsaufteilung geändert",
    "lead_gespraechsbogen": "Gesprächsbogen gespeichert",
    "aktuelles_neu": "Aktuelles: Meldung angelegt", "aktuelles_geaendert": "Aktuelles: Meldung geändert", "aktuelles_geloescht": "Aktuelles: Meldung gelöscht",
    "agb_bestaetigt": "AGB bestätigt", "agb_geaendert": "AGB geändert", "agb_hochgeladen": "AGB hochgeladen",
    "modul_geschaltet": "Modul geschaltet", "modul_angefragt": "Modul angefragt", "website_hochgeladen": "Website hochgeladen",
    "website_angelegt": "Website angelegt", "website_geloescht": "Website gelöscht", "website_wiederhergestellt": "Website wiederhergestellt", "website_aus_sicherung": "Website aus Sicherung wiederhergestellt",
    "website_zurueck": "Website auf frühere Fassung zurückgesetzt", "website_bezahlt": "Website bezahlt", "website_anzahlung_erhalten": "Anzahlung erhalten", "website_anzahlung_erstattet": "Anzahlung erstattet",
    "website_buchung_bestaetigt": "Terminbuchung bestätigt", "website_buchung_abgelehnt": "Terminbuchung abgelehnt", "website_termin_manuell": "Termin von Hand eingetragen", "website_quittung_gesendet": "Quittung gesendet",
    "website_gutschein_code": "Gutschein-Code vergeben", "website_gutschein_storno": "Gutschein storniert", "website_gutschein_zahlungslink": "Zahlungslink für Gutschein gesendet", "website_sprachen": "Website-Sprachen geändert",
    "website_dienste_analytics": "Besucherstatistik geändert", "website_dienste_bewertungen": "Google-Bewertungen geändert", "website_dienste_bewertungsanfrage": "Bewertungsanfrage geändert", "website_dienste_fotos": "Fotos geändert",
    "website_dienste_kalender": "Kalender angebunden", "website_dienste_kalender_entfernt": "Kalender getrennt", "website_dienste_logo": "Logo geändert", "website_dienste_mail": "Website-Mails geändert",
    "website_dienste_paypal": "PayPal geändert", "website_dienste_smtp": "Mail-Versand der Website geändert", "website_dienste_smtp_entfernt": "Mail-Versand der Website entfernt",
    "domain_angelegt": "Domain angelegt", "domain_geaendert": "Domain geändert", "domain_geloescht": "Domain gelöscht", "dns_anleitung_gesendet": "DNS-Anleitung gesendet",
    "vertrag_erstellt": "Vertrag erstellt", "vertrag_gesendet": "Vertrag gesendet", "vertrag_online_bestaetigt": "Vertrag online bestätigt", "vertrag_geloescht": "Vertrag gelöscht", "vertrag_unterschrieben_abgelegt": "Unterschriebenen Vertrag abgelegt",
    "avv_erstellt": "AVV erstellt", "avv_gesendet": "AVV gesendet", "avv_hochgeladen": "AVV hochgeladen", "avv_online_bestaetigt": "AVV online bestätigt", "avv_portal_freigegeben": "AVV im Portal freigegeben", "avv_entwurf_geloescht": "AVV-Entwurf gelöscht",
    "beleg_angelegt": "Beleg angelegt", "beleg_ausgestellt": "Beleg ausgestellt", "beleg_geaendert": "Beleg geändert", "beleg_geloescht": "Beleg gelöscht", "beleg_terminvorschlaege": "Terminvorschläge zum Beleg",
    "angebot_angenommen": "Angebot angenommen", "angebot_kopiert": "Angebot kopiert", "angebot_verlaengert": "Angebot verlängert", "angebot_grund": "Grund zum Angebot vermerkt", "angebotsanfrage": "Angebot angefragt", "angebotsanfrage_status": "Angebotsanfrage bearbeitet",
    "rechnung_aus_angebot": "Rechnung aus Angebot erstellt", "mahnung": "Mahnung erstellt", "lastschrift_export": "Lastschrift exportiert", "lastschrift_zurueck": "Lastschrift zurückgebucht",
    "sepa_mandat_erteilt": "SEPA-Mandat erteilt", "sepa_mandat_widerrufen": "SEPA-Mandat widerrufen",
    "paket_angelegt": "Paket angelegt", "paket_bestaetigt": "Paket bestätigt", "paket_abgelehnt": "Paket abgelehnt", "paket_dazugebucht": "Paket dazugebucht", "paket_geaendert": "Paket geändert", "paket_geloescht": "Paket gelöscht", "startpaket": "Startpaket angelegt", "startpaket_mail": "Startpaket-Mail gesendet",
    "buchung_angelegt": "Buchung angelegt", "buchung_geaendert": "Buchung geändert", "kuendigung": "Kündigung eingegangen", "kuendigung_zurueckgenommen": "Kündigung zurückgenommen", "kuendigungswunsch_bearbeitet": "Kündigungswunsch bearbeitet",
    "preisaenderung_angekuendigt": "Preisänderung angekündigt", "preisaenderung_angelegt": "Preisänderung angelegt", "preisaenderung_abgebrochen": "Preisänderung abgebrochen", "preisanfrage": "Preis angefragt", "preisanfrage_genehmigt": "Preisanfrage genehmigt", "preisanfrage_abgelehnt": "Preisanfrage abgelehnt",
    "kunde_angelegt": "Kunde angelegt", "kunde_geaendert": "Kundendaten geändert", "kunde_status": "Kundenstatus geändert", "stammdaten_geaendert": "Stammdaten geändert", "kunde_export": "Kundendaten exportiert", "kunde_datenexport_selbst": "Datenexport selbst angefordert",
    "kunde_vertriebler_zugeordnet": "Vertriebler zugeordnet", "lead_zu_kunde": "Aus Lead zum Kunden gemacht", "kontakt_erfasst": "Kontakt erfasst", "kontakt_geloescht": "Kontakt gelöscht",
    "ticket_erstellt": "Auftrag erstellt", "ticket_erstellt_team": "Auftrag vom Team erstellt", "ticket_antwort": "Antwort zum Auftrag", "ticket_geaendert": "Auftrag geändert", "aufgabe_erstellt": "Aufgabe erstellt",
    "unterlage_hochgeladen": "Unterlage hochgeladen", "unterlage_hochgeladen_team": "Unterlage vom Team hochgeladen", "unterlage_geloescht": "Unterlage gelöscht", "unterlage_geloescht_team": "Unterlage vom Team gelöscht",
    "kundenfreigabe_angefragt": "Freigabe angefragt", "kundenfreigabe_neue_version": "Neue Fassung zur Freigabe", "kundenfreigabe_zurueckgezogen": "Freigabe zurückgezogen", "vorschau_freigabe_angefragt": "Vorschau zur Freigabe gesendet",
    "bericht_erstellt": "Bericht erstellt", "bericht_gesendet": "Bericht gesendet", "bericht_texte": "Berichtstexte geändert", "briefing_abgeschickt": "Briefing abgeschickt", "onboarding_punkt": "Onboarding-Punkt erledigt", "onboarding_punkt_neu": "Onboarding-Punkt angelegt",
    "bewertungsbitte_freigegeben": "Bewertungsbitte freigegeben", "bewertungslink_gesetzt": "Bewertungslink gesetzt", "eigene_seite_gespeichert": "Eigene Seite gespeichert",
    "zugang_aktiv": "Zugang aktiviert", "einladung_erzeugt": "Einladung erzeugt", "passwort_geaendert": "Passwort geändert", "passkey_eingerichtet": "Passkey eingerichtet", "passkey_entfernt": "Passkey entfernt", "team_eingeladen": "Teammitglied eingeladen", "team_geaendert": "Team geändert",
    "mail_freigegeben": "Mail freigegeben und gesendet", "mail_verworfen": "Mail verworfen", "shop_bestellung": "Shop-Bestellung", "shop_einstellungen": "Shop-Einstellungen geändert", "umfrage_beantwortet": "Umfrage beantwortet",
    "signatur_angelegt": "Zur Unterschrift gesendet", "signatur_gegengezeichnet": "Gegengezeichnet", "signatur_widerrufen": "Unterschrift widerrufen", "signatur_erinnert": "Unterschrift nachgefasst",
    "terminvorschlag_gesendet": "Terminvorschläge gesendet", "terminvorschlag_zurueckgezogen": "Terminvorschläge zurückgezogen", "beratung_gebucht": "Beratungsgespräch gebucht", "gespraech_verschoben": "Gespräch verschoben", "gespraech_abgesagt_admin": "Gespräch abgesagt",
    "statusseite_geschaltet": "Statusseite geschaltet", "statusmeldung_neu": "Statusmeldung veröffentlicht", "statusmeldung_beendet": "Statusmeldung beendet", "kalender_termin_neu": "Termin eingetragen", "kalender_termin_geloescht": "Termin gelöscht",
    "dsgvo_auskunft": "DSGVO-Auskunft", "dsgvo_loeschen": "DSGVO-Löschung", "dsgvo_anlegen": "DSGVO-Vorgang angelegt", "dsgvo_aendern": "DSGVO-Vorgang geändert", "kunden_bulk": "Sammelaktion", "kundenauszug_angefordert": "Kundenauszug angefordert",
})
VON = "CASE WHEN b.id IS NULL THEN 'automatisch' WHEN b.rolle='admin' THEN 'Team' WHEN b.rolle='vertrieb' THEN 'Vertrieb' ELSE 'Kunde' END"


def _kunde_sql() -> str:
    return f"""
SELECT m.zeit, 'mail' AS art, m.betreff AS titel, 'an ' || m.an || CASE WHEN m.uebersprungen THEN ' (zurückgehalten)' WHEN m.zurueck THEN ' (Rückläufer)' WHEN NOT m.ok THEN ' (fehlgeschlagen)' ELSE '' END AS detail, 'automatisch/Team' AS von
  FROM mail_verlauf m WHERE m.kunden_id=%(id)s OR m.lead_id IN (SELECT id FROM leads WHERE kunden_id=%(id)s)
UNION ALL SELECT l.zeit, 'anmeldung', CASE WHEN l.ok THEN 'Anmeldung' ELSE 'Fehlgeschlagene Anmeldung' END, b.email || ' · ' || coalesce(l.geraet,''), 'Kunde'
  FROM login_protokoll l JOIN benutzer b ON b.id=l.benutzer_id WHERE l.kunden_id=%(id)s
UNION ALL SELECT a.zeit, 'aktion', a.aktion, coalesce(a.details->>'nummer', ''), {VON}
  FROM audit_log a LEFT JOIN benutzer b ON b.id=a.benutzer_id WHERE a.kunden_id=%(id)s AND a.aktion NOT LIKE 'login%%'
UNION ALL SELECT t.erstellt_am, 'auftrag', 'Auftrag ' || t.nummer || ': ' || t.betreff, t.art || ', ' || t.status, coalesce(t.ersteller_name, 'Kunde') FROM tickets t WHERE t.kunden_id=%(id)s
UNION ALL SELECT t.erledigt_am, 'auftrag', 'Auftrag ' || t.nummer || ' erledigt', t.betreff, 'Team' FROM tickets t WHERE t.kunden_id=%(id)s AND t.erledigt_am IS NOT NULL
UNION ALL SELECT n.erstellt_am, 'anfrage', 'Anfrage über ' || n.quelle, left(coalesce(n.nachricht,''), 140), 'Endkunde' FROM anfragen n WHERE n.kunden_id=%(id)s
UNION ALL SELECT a.erstellt_am, 'aufgabe', 'Aufgabe: ' || a.titel, coalesce(a.zustaendig,''), CASE WHEN a.quelle='auto' THEN 'automatisch' ELSE 'Team' END FROM aufgaben a WHERE a.kunden_id=%(id)s
UNION ALL SELECT a.erledigt_am, 'aufgabe', 'Aufgabe erledigt: ' || a.titel, '', coalesce(a.erledigt_von,'Team') FROM aufgaben a WHERE a.kunden_id=%(id)s AND a.erledigt_am IS NOT NULL
UNION ALL SELECT g.erstellt_am, 'termin', 'Beratungsgespräch gebucht für ' || to_char(g.start AT TIME ZONE 'Europe/Berlin', 'DD.MM.YYYY HH24:MI'), g.status, 'Kunde' FROM gespraechstermine g WHERE g.kunden_id=%(id)s OR g.lead_id IN (SELECT id FROM leads WHERE kunden_id=%(id)s)
UNION ALL SELECT v.erstellt_am, 'termin', 'Terminvorschläge gesendet', v.status, coalesce(v.erstellt_von,'Team') FROM terminvorschlaege v WHERE v.kunden_id=%(id)s OR v.lead_id IN (SELECT id FROM leads WHERE kunden_id=%(id)s)
UNION ALL SELECT x.zeit, 'notiz', initcap(replace(x.art,'_',' ')), left(coalesce(x.inhalt,''), 200), coalesce(x.von,'') FROM lead_aktivitaeten x WHERE x.lead_id IN (SELECT id FROM leads WHERE kunden_id=%(id)s)
UNION ALL SELECT p.zeit, 'mail', CASE WHEN p.art='rueckblaeufer' THEN 'Mail nicht zugestellt (Rückläufer)' ELSE 'Eingegangene Mail: ' || coalesce(p.betreff,'') END, left(coalesce(p.vorschau,''), 200), p.absender FROM postfach_eingang p WHERE p.kunden_id=%(id)s OR p.lead_id IN (SELECT id FROM leads WHERE kunden_id=%(id)s)
UNION ALL SELECT c.zeit, 'kontakt', initcap(c.kanal) || ' (' || c.richtung || ')', left(c.notiz, 200), coalesce(c.von,'Team') FROM kunden_kontakte c WHERE c.kunden_id=%(id)s
UNION ALL SELECT w.erstellt_am, 'mail', CASE WHEN w.status IN ('wartet','sendet') THEN 'Mail wartet auf deine Freigabe: ' ELSE 'Mail verworfen: ' END || w.betreff, 'an ' || w.an, 'automatisch' FROM mail_ausgang w WHERE w.status<>'gesendet' AND (w.kunden_id=%(id)s OR w.lead_id IN (SELECT id FROM leads WHERE kunden_id=%(id)s))
UNION ALL SELECT z.erstellt_am, 'zeit', z.minuten || ' Min. Arbeitszeit (' || z.art || ')', coalesce(z.taetigkeit,''), coalesce(z.von,'Team') FROM zeiteintraege z WHERE z.kunden_id=%(id)s"""


LEAD_SQL = """
SELECT m.zeit, 'mail' AS art, m.betreff AS titel, 'an ' || m.an || CASE WHEN m.uebersprungen THEN ' (zurückgehalten)' WHEN m.zurueck THEN ' (Rückläufer)' WHEN NOT m.ok THEN ' (fehlgeschlagen)' ELSE '' END AS detail, 'automatisch/Team' AS von
  FROM mail_verlauf m WHERE m.lead_id=%(id)s
UNION ALL SELECT p.zeit, 'mail', CASE WHEN p.art='rueckblaeufer' THEN 'Mail nicht zugestellt (Rückläufer)' ELSE 'Eingegangene Mail: ' || coalesce(p.betreff,'') END, left(coalesce(p.vorschau,''), 200), p.absender FROM postfach_eingang p WHERE p.lead_id=%(id)s
UNION ALL SELECT w.erstellt_am, 'mail', CASE WHEN w.status IN ('wartet','sendet') THEN 'Mail wartet auf deine Freigabe: ' ELSE 'Mail verworfen: ' END || w.betreff, 'an ' || w.an, 'automatisch' FROM mail_ausgang w WHERE w.status<>'gesendet' AND w.lead_id=%(id)s
UNION ALL SELECT g.erstellt_am, 'termin', 'Beratungsgespräch gebucht für ' || to_char(g.start AT TIME ZONE 'Europe/Berlin', 'DD.MM.YYYY HH24:MI'), g.status, 'Lead' FROM gespraechstermine g WHERE g.lead_id=%(id)s
UNION ALL SELECT v.erstellt_am, 'termin', 'Terminvorschläge gesendet', v.status, coalesce(v.erstellt_von,'Team') FROM terminvorschlaege v WHERE v.lead_id=%(id)s
UNION ALL SELECT x.zeit, 'notiz', initcap(replace(x.art,'_',' ')), left(coalesce(x.inhalt,''), 200), coalesce(x.von,'') FROM lead_aktivitaeten x WHERE x.lead_id=%(id)s"""


_UML = (("bestaetigt", "bestätigt"), ("geaendert", "geändert"), ("geloescht", "gelöscht"), ("zurueck", "zurück"), ("gesendet", "gesendet"), ("kuendig", "kündig"), ("fuer", "für"), ("ueber", "über"), ("pruef", "prüf"), ("loesch", "lösch"), ("aendern", "ändern"), ("oeffn", "öffn"))


def _lesbar(code: str) -> str:
    """Rückfall für Aktionen ohne eigenen Text: Unterstriche weg, gängige Umlaute, erster Buchstabe groß."""
    t = code.replace("_", " ").strip()
    for a, b in _UML:
        t = t.replace(a, b)
    return t[:1].upper() + t[1:]


def _lesen(cur, sql: str, oid: str, art: str | None, limit: int) -> list[dict]:
    cur.execute(f"SELECT * FROM ({sql}) z WHERE z.zeit IS NOT NULL AND (%(art)s::text IS NULL OR z.art = %(art)s) ORDER BY z.zeit DESC LIMIT %(n)s", {"id": oid, "art": art, "n": limit})
    out = []
    for r in cur.fetchall():
        if r["art"] == "aktion":
            r["titel"] = AUDIT_TEXT.get(r["titel"]) or _lesbar(r["titel"])
        out.append(r)
    return out


def _arten(art: str | None) -> str | None:
    if art and art not in ("mail", "anmeldung", "aktion", "auftrag", "anfrage", "aufgabe", "termin", "notiz", "zeit", "kontakt"):
        raise HTTPException(400, "Unbekannte Art.")
    return art or None


@router.get("/admin/kunden/{kid}/zeitleiste")
def kunde(kid: str, art: str | None = None, limit: int = 150, user: dict = Depends(require_admin)):
    art = _arten(art)
    with tx("system") as cur:
        try:
            cur.execute("SELECT 1 FROM kunden WHERE id=%s", (kid,))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Kunde nicht gefunden.")
        if not cur.fetchone():
            raise HTTPException(404, "Kunde nicht gefunden.")
        eintraege = _lesen(cur, _kunde_sql(), kid, art, max(10, min(limit, 500)))
        cur.execute("SELECT titel, faellig_am, zustaendig FROM aufgaben WHERE kunden_id=%s AND status='offen' ORDER BY faellig_am NULLS LAST, erstellt_am LIMIT 8", (kid,))
        aufgaben = cur.fetchall()
        cur.execute("SELECT start, name FROM gespraechstermine WHERE (kunden_id=%s OR lead_id IN (SELECT id FROM leads WHERE kunden_id=%s)) AND status='gebucht' AND start > now() ORDER BY start LIMIT 3", (kid, kid))
        termine = cur.fetchall()
        cur.execute("SELECT nummer, brutto_cent, faellig_am FROM belege WHERE kunden_id=%s AND art='rechnung' AND status IN ('gestellt','versendet') ORDER BY faellig_am NULLS LAST LIMIT 5", (kid,))
        rechnungen = cur.fetchall()
    return {"eintraege": eintraege, "naechste": {"aufgaben": aufgaben, "termine": termine, "rechnungen": rechnungen}}


@router.get("/admin/leads/{lid}/zeitleiste")
def lead(lid: str, art: str | None = None, limit: int = 150, user: dict = Depends(require_admin)):
    art = _arten(art)
    with tx("system") as cur:
        try:
            cur.execute("SELECT 1 FROM leads WHERE id=%s", (lid,))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Lead nicht gefunden.")
        if not cur.fetchone():
            raise HTTPException(404, "Lead nicht gefunden.")
        return {"eintraege": _lesen(cur, LEAD_SQL, lid, art, max(10, min(limit, 500))), "naechste": {"aufgaben": [], "termine": [], "rechnungen": []}}


@router.get("/vertrieb/leads/{lid}/zeitleiste")
def vertrieb_lead(lid: str, user: dict = Depends(require_vertrieb)):
    with tx("system") as cur:
        try:
            cur.execute("SELECT 1 FROM leads WHERE id=%s AND vertriebspartner_id=%s", (lid, user["vertriebspartner_id"]))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Lead nicht gefunden.")
        if not cur.fetchone():
            raise HTTPException(404, "Lead nicht gefunden.")
        return {"eintraege": _lesen(cur, LEAD_SQL, lid, None, 150), "naechste": {"aufgaben": [], "termine": [], "rechnungen": []}}
