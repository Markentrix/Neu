"""Vertragsende: Datenexport (ZIP) und Löschung der Kundeninhalte.
Bewusst NICHT gelöscht werden Stammdaten (Name, Anschrift, Kundennummer), Rechnungen/Angebote/Verträge, Buchungen, Provisionen, AVV und das Audit-Log,
weil dafür gesetzliche Aufbewahrungspflichten gelten können (z. B. Rechnungen). Kontaktdaten der Ansprechperson werden entfernt."""
import io
import json
import shutil
import zipfile
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from . import berichte, belege, config, fotos, rechtstexte

EXPORT_TABELLEN = ["aktuelles", "galerie_alben", "galerie_einstellungen", "anfragen", "termine", "kontakte", "nachrichten", "anrufe", "chat_verlauf", "wissensbasis", "berichte", "bewertungsanfragen",
                   "content_plaene", "content_beitraege", "newsletter_kampagnen", "einwilligungen", "wochenangebote_uploads", "websites",
                   "angebote", "vertraege", "projekte", "buchungen", "belege", "avv", "agent_laeufe",
                   "tickets", "ticket_nachrichten", "kundenfreigaben", "zufriedenheit", "angebots_inhalte", "briefings", "kennzahlen_extern", "kunden_werkzeuge", "antwortvorlagen_kunde", "domains", "website_termine", "website_leistungen", "website_gutscheine", "shop_bestellungen", "shop_positionen", "shop_produkte", "shop_varianten", "shop_kategorien", "shop_farben", "shop_einstellungen", "shop_rabattcodes", "website_warteliste", "website_mitarbeiter", "website_sperrtage", "website_stamm_notizen", "kunden_umfragen", "kuendigungswuensche"]
# Selbstbedienungs-Export des Kunden: nur, was der Kunde auch im Portal sehen darf (entspricht den Richtlinien der Datenbank).
# Die Abfragen laufen mit Systemrechten, deshalb wird die Sichtbarkeit hier ausdrücklich nachgebaut.
KUNDE_SIEHT = {"ticket_nachrichten": "NOT intern", "belege": "status<>'entwurf'"}
KUNDE_OHNE_FELDER = {"belege": ("notiz",)}
# Inhalte, die bei der Löschung entfernt werden (Reihenfolge ist egal, es gibt keine Abhängigkeiten untereinander außer SET NULL / CASCADE)
LOESCH_TABELLEN = ["leistung_luecken", "umsetzungsuebergaben", "umsetzung_rueckfragen", "kunden_zugaenge", "galerie_alben", "galerie_eintraege", "galerie_einstellungen", "kunden_uebergabe", "aktuelles", "mail_ausgang", "kalender_eintraege", "postfach_eingang", "kunden_kontakte", "zeiteintraege", "login_protokoll", "mail_verlauf", "terminvorschlaege", "gespraechstermine", "empfehlungs_praemien", "kunden_tipps", "ticket_nachrichten", "website_termine", "website_warteliste", "website_gutscheine", "shop_bilder", "shop_produkte", "shop_varianten", "shop_kategorien", "shop_farben", "shop_einstellungen", "shop_rabattcodes", "kunden_betroffene", "website_meldungen", "website_ereignisse", "website_stat", "website_wacht", "website_qualitaet",
                   "website_leistung_aenderungen", "website_bewertung_sperre", "website_sperrtage", "website_stamm_notizen", "website_leistungen", "website_mitarbeiter", "website_dienste",
                   "domain_pruefung", "statusseiten", "kunden_umfragen", "kundenstimmen", "wissen_vorschlaege", "hilfe_rueckmeldungen", "onboarding_punkte", "workflow_fehler", "kosten_log",
                   "anfragen", "termine", "kontakte", "nachrichten", "anrufe", "chat_verlauf", "wissensbasis", "berichte", "bewertungsanfragen",
                   "content_plaene", "content_beitraege", "newsletter_kampagnen", "einwilligungen", "wochenangebote_uploads", "agent_laeufe",
                   "prompts", "freigaben", "projekte", "websites", "tickets", "kundenfreigaben", "zufriedenheit", "aufgaben", "dateien", "angebots_inhalte", "briefings", "kennzahlen_extern", "kunden_werkzeuge", "antwortvorlagen_kunde", "domains", "website_fotos"]

# Bewusst behalten (gesetzliche Aufbewahrung, Nachweis oder keine Kundeninhalte). Ein Prüftest (t105) verlangt, dass JEDE Tabelle mit kunden_id entweder in LOESCH_TABELLEN
# oder hier steht, damit neue Tabellen beim Vertragsende nicht vergessen werden. Neue Tabelle: hier mit Begründung eintragen oder in LOESCH_TABELLEN aufnehmen.
AUFBEWAHREN = {
    "buchung_umfang": "Vereinbarter Leistungsumfang: Vertragsgrundlage (Aufbewahrungsfrist vom Anwalt bestätigen lassen, bis dahin offen)",
    "buchung_umfang_staende": "Frühere Umfangsstände: Nachweis, was wann vereinbart war (Frist offen)",
    "buchung_aenderungen": "Vereinbarte Änderungen am Leistungsumfang: Nachweis (Frist offen)",
    "qualitaetspruefungen": "Qualitätsprüfung vor Veröffentlichung inkl. Ausnahmen: Nachweis (Frist offen)",
    "agb_zustimmungen": "Nachweis der Bestätigung der AGB (Rechenschaftspflicht, Frist vom Anwalt bestätigen lassen)",
    "abnahmen": "Abnahmeprotokolle: Nachweis der Abnahme (Gewährleistung, Fälligkeit der Schlussrechnung)",
    "beleg_zahlungen": "Zahlungseingänge zu Rechnungen: gesetzliche Aufbewahrung (mit den Rechnungen)",
    "belege": "Rechnungen und Angebote: gesetzliche Aufbewahrungsfrist (Frist vom Steuerberater/Anwalt bestätigen lassen)",
    "shop_bestellungen": "Shop-Bestellungen mit ausgestellter Rechnung, Stornobeleg oder Zahlungsnachweis bleiben (Originalnachweis samt Ausstellungsstand); alle übrigen Bestellungen und die Betriebsnotizen werden gelöscht (loeschen()). Frist offen: Steuerberatung/Anwalt",
    "shop_positionen": "Positionen der aufbewahrten Shop-Bestellungen (Teil des Beleges); Positionen gelöschter Bestellungen entfallen mit ihnen",
    "avv": "Auftragsverarbeitungsvertrag: Nachweis",
    "vertragsdokumente": "Verträge: gesetzliche Aufbewahrung und Nachweis",
    "signaturen": "Digitale Unterschrift: Nachweis zum Vertrag (Aufbewahrung wie der Vertrag)",
    "buchungen": "Buchhaltung",
    "ausgaben": "Eingangsbelege: gesetzliche Aufbewahrung (Zuordnung zum Kunden wird beim Löschen gelöst, der Beleg bleibt)",
    "provisionen": "Provisionsabrechnung gegenüber dem Vertriebler (Buchhaltung)",
    "abrechnungsplaene": "Abrechnung: Buchhaltung",
    "angebot_uebernahmen": "Angenommene Zusatzangebote und ihre Übernahme in die Umsetzung: Vertragsnachweis (Frist offen)",
    "abrechnung_klaerungen": "Entscheidungen zur Abrechnung (Nachberechnung, Planende): Nachweis zur Buchhaltung (Frist offen)",
    "sepa_mandate": "Lastschriftmandat: Nachweisfrist nach Vorgabe des Anwalts (offen)",
    "kunden_einwilligungen": "Nachweis erteilter Einwilligungen (Rechenschaftspflicht)",
    "uav_mitteilungen": "Nachweis von Änderungen der Unterauftragsverarbeiter",
    "preisaenderung_kunden": "Nachweis zugestellter Preisänderungen",
    "kuendigungswuensche": "Nachweis der Kündigung",
    "kunden_module": "Vertragshistorie (gebuchte Module)",
    "audit_log": "Protokoll wesentlicher Aktionen: eigene Frist (12 Monate, automatisch)",
    "mail_protokoll": "Zustell-Protokoll ohne Adresse und Inhalt (nur Domain): eigene Frist",
    "angebote": "Ältere Angebotsablage: Geschäftsunterlage, gesetzliche Aufbewahrung",
    "vertraege": "Verträge: gesetzliche Aufbewahrung und Nachweis",
    "benutzer": "Zugänge werden in loeschen() gesondert entfernt (nicht über diese Liste)",
    "leads": "Lead-Akte des Vertriebs: eigene Löschfristen (Job fristen_loeschen)",
}


def _json(o):
    if isinstance(o, (datetime, date)):
        return o.isoformat()
    if isinstance(o, Decimal):
        return float(o)
    if isinstance(o, (bytes, bytearray, memoryview)):
        return None
    return str(o)


def _upload_dir(kid) -> Path:
    return (config.UPLOAD_DIR / str(kid)).resolve()


# B15: Auftragsdaten im Export. Entscheidung des Inhabers: Vereinbartes geht an den Kunden, Internes bleibt intern, Nachweise werden aufbewahrt (Fristen legt der Anwalt fest),
# Zugangsdokumentation wird erst gelöscht, wenn alle Übergaben/Entzüge erledigt sind.
_UMFANG_KUNDE = ("buchung_id", "version", "umfang", "grenzen", "zuarbeit", "zusagen", "bestaetigt_am", "bestaetigt_von", "geaendert_am")
_AENDERUNG_KUNDE = ("id", "buchung_id", "art", "beschreibung", "neue_werte", "preis_einmalig_cent", "preis_monatlich_cent", "termin_wirkung", "wirksam_ab", "status",
                    "bestaetigung_art", "bestaetigung_nachweis", "bestaetigt_am", "angewendet_am", "erstellt_am")
_ZUGANG_KUNDE = ("art", "bezeichnung", "anbieter", "eigentuemer", "berechtigung", "kostentraeger", "erneuerung_am", "bei_vertragsende", "uebergabe_status", "erledigt_am", "erledigt_art")


def _auftragsdaten_dazu(z, cur, kid, fuer_kunde: bool) -> None:
    def nur(zeilen, felder):
        return [{k: r.get(k) for k in felder} for r in zeilen]
    manifest = []

    def ablegen(name, zeilen, art, kunde_sieht, nach_vertragsende, anmerkung=""):
        im_export = (not fuer_kunde) or kunde_sieht
        if im_export:
            z.writestr(f"daten/{name}.json", json.dumps(zeilen, default=_json, ensure_ascii=False, indent=1))
        manifest.append({"datei": f"daten/{name}.json", "inhalt": art, "anzahl": len(zeilen), "im_export": im_export, "fuer_kunden_sichtbar": kunde_sieht,
                         "nach_vertragsende": nach_vertragsende, "anmerkung": anmerkung})
    cur.execute("SELECT * FROM buchung_umfang WHERE buchung_id IN (SELECT id FROM buchungen WHERE kunden_id=%s) AND bestaetigt_am IS NOT NULL ORDER BY geaendert_am", (kid,))
    u = cur.fetchall()
    ablegen("leistungsumfang", nur(u, _UMFANG_KUNDE) if fuer_kunde else u, "Vereinbarter Leistungsumfang (bestätigte Stände)", True, "aufbewahrt (Vertragsgrundlage; Frist vom Anwalt festzulegen)")
    cur.execute("SELECT * FROM buchung_umfang_staende WHERE buchung_id IN (SELECT id FROM buchungen WHERE kunden_id=%s) ORDER BY 1", (kid,))
    ablegen("leistungsumfang_staende", cur.fetchall(), "Frühere Umfangsstände", True, "aufbewahrt (Nachweis; Frist offen)")
    cur.execute("SELECT * FROM buchung_aenderungen WHERE kunden_id=%s" + (" AND status IN ('bestaetigt','angewendet')" if fuer_kunde else "") + " ORDER BY erstellt_am", (kid,))
    a = cur.fetchall()
    ablegen("leistungsaenderungen", nur(a, _AENDERUNG_KUNDE) if fuer_kunde else a, "Vereinbarte Änderungen am Umfang mit Bestätigungsnachweis", True, "aufbewahrt (Nachweis; Frist offen)",
            "Im Kundenexport nur bestätigte/angewendete Änderungen ohne interne Umsetzungsnotizen.")
    cur.execute("SELECT * FROM kunden_zugaenge WHERE kunden_id=%s ORDER BY art, bezeichnung", (kid,))
    zg = cur.fetchall()
    ablegen("zugangsdokumentation", nur(zg, _ZUGANG_KUNDE) if fuer_kunde else zg, "Zugänge, Domains, Konten: Eigentum, Berechtigung, Übergabestand (keine Zugangsdaten)", True,
            "wird gelöscht, aber erst nach erledigter Übergabe/Entzug", "Interne Notizen, Verantwortliche und Ablageverweise nur im internen Export.")
    cur.execute("SELECT * FROM qualitaetspruefungen WHERE kunden_id=%s ORDER BY erstellt_am", (kid,))
    ablegen("qualitaetspruefungen", cur.fetchall(), "Qualitätsprüfungen inkl. Ausnahmen (intern)", False, "aufbewahrt (interner Nachweis; Frist offen)", "Nicht im Kundenexport: interne Arbeitsunterlage.")
    cur.execute("SELECT * FROM umsetzungsuebergaben WHERE kunden_id=%s ORDER BY auftrag_nr", (kid,))
    ablegen("umsetzungsuebergaben", cur.fetchall(), "Umsetzungsübergaben je Auftrag (intern)", False, "wird gelöscht", "Nicht im Kundenexport: interne Risiken und Sonderabsprachen.")
    cur.execute("SELECT * FROM umsetzung_rueckfragen WHERE kunden_id=%s ORDER BY gestellt_am", (kid,))
    ablegen("umsetzung_rueckfragen", cur.fetchall(), "Rückfragen zur Umsetzung (intern)", False, "wird gelöscht", "Nicht im Kundenexport: interne Abstimmung.")
    z.writestr("daten/AUFTRAGSDATEN_MANIFEST.json", json.dumps({"hinweis": "Welche Auftragsdaten im Export enthalten sind und was nach Vertragsende mit ihnen geschieht. Aufbewahrungsfristen sind nicht festgelegt und vom Anwalt zu bestätigen.",
                                                                "fuer_kunden_export": fuer_kunde, "eintraege": manifest}, ensure_ascii=False, indent=1))


def zugaenge_offen(cur, kid) -> list[str]:
    """Zugänge, die vor Löschung der Dokumentation noch geklärt werden müssen: Übergabe/Entzug festgelegt, aber nicht erledigt; Vorgehen bei Vertragsende ungeklärt („unklar“);
    Eigentümer unbekannt. Mit begründeter Ausnahme (Volladmin, Audit) zählt ein Zugang nicht mehr. „Bewusst behalten“ ist eine Entscheidung und blockiert nicht, sofern der Eigentümer bekannt ist."""
    cur.execute("""SELECT bezeichnung,
                          CASE WHEN bei_vertragsende='unklar' THEN 'Vorgehen bei Vertragsende ungeklärt'
                               WHEN eigentuemer='unbekannt' THEN 'Eigentümer ungeklärt'
                               ELSE 'Übergabe bzw. Entzug noch offen' END AS grund
                   FROM kunden_zugaenge WHERE kunden_id=%s AND loeschausnahme_am IS NULL
                    AND (bei_vertragsende='unklar' OR eigentuemer='unbekannt' OR (bei_vertragsende IN ('uebergeben','entziehen') AND uebergabe_status='offen')) ORDER BY bezeichnung""", (kid,))
    return [f"{r['bezeichnung']} ({r['grund']})" for r in cur.fetchall()]


FINANZ_TABELLEN = ("angebote", "belege", "shop_bestellungen", "shop_positionen")   # B11: nur mit Bereich „finanzen“ im Admin-Export


def export_zip(cur, kid, fuer_kunde: bool = False, mit_finanzen: bool = True) -> bytes:
    """Mit fuer_kunde=True (Selbstbedienung im Kundenportal) fehlen interne Team-Notizen."""
    cur.execute("SELECT * FROM kunden WHERE id=%s", (kid,))
    k = cur.fetchone()
    if not k:
        return b""
    k.pop("logo", None)
    if fuer_kunde:
        for feld in ("notizen", "vertriebspartner_id"):
            k.pop(feld, None)
    puffer = io.BytesIO()
    f = rechtstexte.firma(cur)
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("LIESMICH.txt", f"Datenexport für {k['firma']} ({k['kundennummer']}), erstellt am {datetime.now():%d.%m.%Y %H:%M}.\n\n"
                   "daten/    alle gespeicherten Daten als JSON-Dateien (eine Datei je Bereich); daten/AUFTRAGSDATEN_MANIFEST.json nennt Umfang, Änderungen und Zugänge und was damit nach Vertragsende geschieht\n"
                   "belege/   Angebote und Rechnungen als PDF\n"
                   "berichte/ Monatsberichte als PDF\n"
                   "avv/      Auftragsverarbeitungsvertrag (unterschrieben)\n"
                   "uploads/  hochgeladene Dateien (z. B. Wochenangebote)\n"
                   "galerie/  Fotos und Videos Ihrer Galerie als Originaldateien\n"
                   "fotos/    Fotos, die Besucher Ihrer Website zu Anfragen und Terminen hochgeladen haben (werden nach der eingestellten Frist automatisch gelöscht)\n"
                   "dateien/  Dokumentenablage und Anhänge aus Nachrichten und Freigaben\n"
                   "websites/ die Dateien Ihrer Website(n)\n"
                   "shop/     Produktbilder Ihres Online-Shops (shop/MANIFEST.json nennt, was enthalten ist)\n")
        z.writestr("daten/kunde.json", json.dumps(k, default=_json, ensure_ascii=False, indent=1))
        cur.execute("SELECT id, email, name, rolle, kunden_rolle, aktiv, letzter_login, erstellt_am FROM benutzer WHERE kunden_id=%s", (kid,))
        z.writestr("daten/zugaenge.json", json.dumps(cur.fetchall(), default=_json, ensure_ascii=False, indent=1))
        for t in EXPORT_TABELLEN:
            if not mit_finanzen and t in FINANZ_TABELLEN:
                continue
            cur.execute(f"SELECT * FROM {t} WHERE kunden_id=%s" + (f" AND {KUNDE_SIEHT[t]}" if fuer_kunde and t in KUNDE_SIEHT else ""), (kid,))  # t stammt aus der festen Liste oben
            zeilen = cur.fetchall()
            if fuer_kunde:   # interne Felder gehören dem Team, nicht dem Kunden
                for zeile in zeilen:
                    for feld in KUNDE_OHNE_FELDER.get(t, ()):
                        zeile.pop(feld, None)
            z.writestr(f"daten/{t}.json", json.dumps(zeilen, default=_json, ensure_ascii=False, indent=1))
        _auftragsdaten_dazu(z, cur, kid, fuer_kunde)
        if not mit_finanzen:
            z.writestr("belege/HINWEIS.txt", "Angebote, Rechnungen und Shop-Bestellungen sind in diesem Export nicht enthalten (Bereich Angebote, Rechnungen & Preise erforderlich).")
        cur.execute("SELECT id, nummer, art FROM belege WHERE kunden_id=%s AND status<>'entwurf' AND nummer IS NOT NULL AND %s", (kid, mit_finanzen))
        for b in cur.fetchall():
            try:
                daten, name = belege.beleg_pdf(cur, b["id"], f)
                z.writestr(f"belege/{name}", daten)
            except Exception:
                z.writestr(f"belege/{b['nummer']}-FEHLER.txt", "Das PDF konnte nicht erzeugt werden. Die Daten stehen in daten/belege.json.")
        cur.execute("SELECT id FROM berichte WHERE kunden_id=%s AND art='monatsbericht'", (kid,))
        for b in cur.fetchall():
            try:
                daten, name = berichte.pdf_erzeugen(cur, b["id"], f)
                z.writestr(f"berichte/{name}", daten)
            except Exception:
                pass
        cur.execute("SELECT id, datei, datei_name, unterschrieben_am FROM avv WHERE kunden_id=%s AND datei IS NOT NULL", (kid,))
        for a in cur.fetchall():
            z.writestr(f"avv/{a['unterschrieben_am']}-{(a['datei_name'] or 'AVV')}", bytes(a["datei"]))
        cur.execute("SELECT id, name, bereich, kategorie, daten FROM dateien WHERE kunden_id=%s" + (" AND sichtbar_kunde" if fuer_kunde else ""), (kid,))
        for d in cur.fetchall():
            z.writestr(f"dateien/{d['bereich']}/{str(d['id'])[:8]}-{d['name']}", bytes(d["daten"]))
        # Galerie: Metadaten (ohne Binärdaten) als JSON, die Originaldateien lesbar im Ordner galerie/
        cur.execute("SELECT id, art, mime, titel, beschreibung, album, groesse, w, h, dauer_s, aktiv, sort, erstellt_am, geaendert_am FROM galerie_eintraege WHERE kunden_id=%s ORDER BY sort, erstellt_am", (kid,))
        z.writestr("daten/galerie_eintraege.json", json.dumps(cur.fetchall(), default=_json, ensure_ascii=False, indent=1))
        cur.execute("SELECT id FROM galerie_eintraege WHERE kunden_id=%s ORDER BY sort, erstellt_am", (kid,))
        for g in cur.fetchall():   # eine Datei nach der anderen, damit nicht alle Videos gleichzeitig im Speicher liegen
            cur.execute("SELECT id, mime, titel, daten FROM galerie_eintraege WHERE id=%s", (g["id"],))
            e = cur.fetchone()
            endung = {"image/webp": "webp", "video/mp4": "mp4", "video/webm": "webm"}.get(e["mime"], "bin")
            z.writestr(f"galerie/{str(e['id'])[:8]}-{(e['titel'] or 'datei')[:40].replace('/', '-')}.{endung}", bytes(e["daten"]))
        _shop_bilder_dazu(z, cur, kid)
        _websites_dazu(z, cur, kid)
        cur.execute("SELECT id, typ, daten FROM website_fotos WHERE kunden_id=%s AND loeschen_am IS NOT NULL ORDER BY erstellt_am", (kid,))
        for fo in cur.fetchall():
            z.writestr(f"fotos/{str(fo['id'])[:8]}.{fotos.ENDUNG.get(fo['typ'], 'bin')}", bytes(fo["daten"]))
        basis = _upload_dir(kid)
        cur.execute("SELECT id, dateiname, dateipfad FROM wochenangebote_uploads WHERE kunden_id=%s", (kid,))
        for u in cur.fetchall():
            p = Path(u["dateipfad"]).resolve()
            if p.is_file() and p.is_relative_to(basis):
                z.write(p, f"uploads/{str(u['id'])[:8]}-{u['dateiname']}")
    return puffer.getvalue()


WEBSITE_MAX = 200 * 1024 * 1024


def _shop_bilder_dazu(z, cur, kid):
    """N08: Produktbilder des Online-Shops. Metadaten ohne Binärdaten als JSON, die Bilder selbst unter shop/bilder/<Artikel>/, eines nach dem anderen (kein Gesamtladen).
    shop/MANIFEST.json nennt je Bild exportiert/fehlgeschlagen (mit Grund), damit nichts stillschweigend fehlt."""
    cur.execute("""SELECT b.id, b.produkt_id, p.schluessel, b.groesse, b.w, b.h, b.alt, b.sort, b.erstellt_am FROM shop_bilder b
                   LEFT JOIN shop_produkte p ON p.id = b.produkt_id WHERE b.kunden_id=%s ORDER BY p.schluessel, b.sort, b.erstellt_am""", (kid,))
    bilder = cur.fetchall()
    z.writestr("daten/shop_bilder.json", json.dumps(bilder, default=_json, ensure_ascii=False, indent=1))
    manifest = {"erwartet": len(bilder), "exportiert": [], "fehlgeschlagen": [], "ausgeschlossen": []}
    for b in bilder:
        pfad = f"shop/bilder/{b['schluessel'] or 'ohne-artikel'}/{str(b['id'])[:8]}-{b['sort']}.webp"
        try:
            cur.execute("SELECT daten FROM shop_bilder WHERE id=%s", (b["id"],))
            zeile = cur.fetchone()
            if not zeile or zeile["daten"] is None:
                raise ValueError("Bilddaten fehlen in der Datenbank")
            daten = bytes(zeile["daten"])
            if b["groesse"] and len(daten) != b["groesse"]:
                raise ValueError(f"Größe weicht ab ({len(daten)} statt {b['groesse']} Bytes)")
            z.writestr(pfad, daten)
            manifest["exportiert"].append({"id": str(b["id"]), "datei": pfad, "bytes": len(daten)})
        except Exception as e:
            manifest["fehlgeschlagen"].append({"id": str(b["id"]), "artikel": b["schluessel"], "grund": str(e)[:200]})
    manifest["vollstaendig"] = not manifest["fehlgeschlagen"] and len(manifest["exportiert"]) == manifest["erwartet"]
    z.writestr("shop/MANIFEST.json", json.dumps(manifest, ensure_ascii=False, indent=1))
    if manifest["fehlgeschlagen"]:
        z.writestr("shop/FEHLER.txt", "Einzelne Produktbilder konnten nicht in den Export gepackt werden. Die Liste steht in shop/MANIFEST.json.")


def _websites_dazu(z, cur, kid):
    """Dateien der Live-Websites des Kunden (ohne Symlinks, höchstens 200 MB insgesamt)."""
    import os
    cur.execute("SELECT domain FROM websites WHERE kunden_id=%s AND art='live' AND domain IS NOT NULL", (kid,))
    gesamt = 0
    for w in cur.fetchall():
        wurzel = (config.SITES_ROOT / "live" / w["domain"])
        if wurzel.is_symlink() or not wurzel.is_dir():
            continue
        for root, dirs, files in os.walk(wurzel):
            dirs[:] = [d for d in dirs if not (Path(root) / d).is_symlink() and d not in (".vorversionen",)]
            for f in files:
                p = Path(root) / f
                if p.is_symlink() or not p.is_file() or f == "site.json":
                    continue
                gesamt += p.stat().st_size
                if gesamt > WEBSITE_MAX:
                    z.writestr("websites/ZU-GROSS.txt", "Die Website ist größer als 200 MB und wurde nicht vollständig in den Export gepackt. Wir stellen sie auf Wunsch gesondert bereit.")
                    return
                z.write(p, f"websites/{w['domain']}/{p.relative_to(wurzel).as_posix()}")


SHOP_BELEG_BEDINGUNG = "(rechnung_nummer IS NOT NULL OR storno_nummer IS NOT NULL OR bezahlt_am IS NOT NULL)"     # Rechnung, Stornobeleg oder vermerkte Zahlung = Nachweis


def shop_bestellungen_bereinigen(cur, kid) -> int:
    """Erhält Bestellungen mit Rechnung, Stornobeleg oder Zahlungsnachweis samt Positionen unverändert (Ausstellungsstände bleiben) und entfernt nur Betriebsnotizen, Telefon und
    Lieferdetails, die kein Beleginhalt sind. Alle anderen Bestellungen werden mit ihren Positionen gelöscht. Fristen werden nicht festgelegt (aufbewahrung_bis bleibt leer, bis sie geklärt sind)."""
    cur.execute(f"DELETE FROM shop_bestellungen WHERE kunden_id=%s AND NOT {SHOP_BELEG_BEDINGUNG}", (kid,))      # Positionen folgen per CASCADE
    n = cur.rowcount
    cur.execute(f"UPDATE shop_bestellungen SET telefon=NULL, anmerkung=NULL, notiz=NULL, sendungsnummer=NULL, abholtermin=NULL WHERE kunden_id=%s AND {SHOP_BELEG_BEDINGUNG}", (kid,))
    return n


def loeschen(cur, kid, durch: str) -> dict:
    """Entfernt die Inhalte. Gibt Zähler und die Domains der Websites zurück (deren Ordner räumt der Worker auf). Dateien löscht der Aufrufer NACH dem Commit."""
    cur.execute("SELECT domain, art FROM websites WHERE kunden_id=%s", (kid,))
    sites = cur.fetchall()
    zaehler = {}
    for t in LOESCH_TABELLEN:
        cur.execute(f"DELETE FROM {t} WHERE kunden_id=%s", (kid,))  # feste Liste, keine Benutzereingabe
        zaehler[t] = cur.rowcount
    zaehler["shop_bestellungen"] = shop_bestellungen_bereinigen(cur, kid)
    cur.execute("DELETE FROM benutzer WHERE kunden_id=%s", (kid,))
    zaehler["benutzer"] = cur.rowcount
    cur.execute("""UPDATE kunden SET ansprechpartner=NULL, email=NULL, telefon=NULL, notizen=NULL, benachr_email=NULL, logo=NULL, logo_typ=NULL, branding_farbe=NULL,
                   status='beendet', geloescht_am=now() WHERE id=%s""", (kid,))
    for t, n in zaehler.items():
        if n:
            cur.execute("INSERT INTO loeschprotokoll (tabelle, geloescht_anzahl, ausgeloest_durch) VALUES (%s,%s,%s)", (f"{t} (Kunde {kid})", n, durch))
    return {"zaehler": zaehler, "websites": sites}


def dateien_entfernen(kid) -> bool:
    """Löscht den Upload-Ordner des Kunden. True, wenn danach nichts mehr da ist; False bei Fehlern (Aufrufer hält den Rest fest und wiederholt)."""
    basis = _upload_dir(kid)
    if basis.is_dir() and basis.parent == config.UPLOAD_DIR.resolve():
        try:
            shutil.rmtree(basis)
        except OSError:
            shutil.rmtree(basis, ignore_errors=True)
    return not basis.exists()
