"""E-Mail-Versand über den eigenen SMTP-Zugang (Einstellungen im Admin-Bereich)."""
import contextvars
import re
import smtplib
import ssl
from pathlib import Path
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from . import agb, betrieb, config, einstellungen, mailqualitaet, mailvorlage, verlauf, zustellung
from .db import tx


_LOGO: list = []
ADMIN_AKTION = contextvars.ContextVar("mk_mail_admin", default=False)   # True: die Mail wird gerade durch eine Admin-Aktion ausgelöst (Anfrage unter /api/admin/)
STANDARD_ADMIN = "Christian.Wien@markentrix.de"
STANDARD_RECHNUNG = "rechnung@markentrix.de"


def _block(cur_firma: dict, zeilen: list[str], adresse: str) -> str:
    anschrift = ", ".join(x for x in (cur_firma.get("strasse"), " ".join(y for y in (cur_firma.get("plz"), cur_firma.get("ort")) if y)) if x)
    tel = cur_firma.get("telefon")
    return "\n".join(zeilen + [x for x in (anschrift, ("Telefon: " + tel) if tel else "", adresse) if x])


def signatur_anpassen(text: str, firma: dict, adresse: str, art: str, an_admin: bool) -> str:
    """Ersetzt den Standard-Gruß am Ende durch die Signatur, die zur Absender-Adresse passt: persönlich (Inhaber) bei Admin-Mails,
    Rechnungswesen bei Rechnungen und Mahnungen. Texte ohne Standard-Gruß bleiben unverändert."""
    for alt in ("Ihr Markentrix-Team", "Dein Markentrix-Team"):
        i = text.rfind(alt)
        if i < 0:
            continue
        name = firma.get("name") or "Markentrix"
        if art in ("rechnung", "mahnung"):
            neu = _block(firma, [f"Ihr {name}-Team", "Rechnungswesen"], adresse)
        elif an_admin:
            neu = _block(firma, ["Christian Wien", name], adresse)
        else:
            return text
        return text[:i] + neu + text[i + len(alt):]
    return text


def absender_waehlen(c: dict, art: str) -> tuple[str, str | None]:
    """(Adresse, Anzeigename oder None). Rechnungen und Mahnungen: Rechnungs-Adresse. Website-Check und Interessenten-Mails: die allgemeine Absender-Adresse
    (info@). Sonst, wenn ein Admin die Mail auslöst (an Kunden oder Vertriebler): persönliche Adresse des Inhabers. Alles andere: allgemeine Adresse."""
    if art in ("rechnung", "mahnung"):
        return (c.get("absender_rechnung") or STANDARD_RECHNUNG).strip(), "Markentrix Rechnungen"
    if art != "lead" and ADMIN_AKTION.get():
        return (c.get("absender_admin") or STANDARD_ADMIN).strip(), "Christian Wien"
    return c["absender"], None


def _markentrix_logo():
    """Das „M“-Zeichen des Portals als eingebettetes Mail-Logo (einmal gelesen). Fehlt die Datei, geht die Mail ohne Logo raus."""
    if not _LOGO:
        try:
            ordner = Path(__file__).resolve().parent.parent / "static"
            datei = ordner / "funnel" / "logo-mail.png"
            _LOGO.append(("image", "png", (datei if datei.is_file() else ordner / "icons" / "icon-192.png").read_bytes()))
        except OSError:
            _LOGO.append(None)
    x = _LOGO[0]
    return (x[2], x[0], x[1]) if x else None


def konfiguriert() -> bool:
    with tx("system") as cur:
        c = einstellungen.lesen(cur, "smtp")
    return bool(c.get("host") and c.get("absender"))


def anhaenge(anhang) -> list:
    """Ein Anhang (Name, Daten, Typ), eine Liste davon oder nichts: immer als Liste."""
    if not anhang:
        return []
    return [anhang] if isinstance(anhang, tuple) else list(anhang)


class Versand(tuple):
    """Ergebnis eines Versandversuchs: verhält sich wie (ok, grund), trägt aber den eindeutigen Zustand mit.
    status: 'versendet' (SMTP hat angenommen), 'vorgemerkt' (wartet auf Freigabe, NICHT versendet), 'fehlgeschlagen', 'uebersprungen' (bewusst nicht gesendet).
    Fachliche Folgen (Versanddatum, Erinnerungszähler, Wiedervorlage) dürfen nur bei status == 'versendet' eintreten."""
    status: str

    def __new__(cls, ok: bool, grund: str, status: str):
        o = super().__new__(cls, (ok, grund))
        o.status = status
        return o

    @property
    def versendet(self) -> bool:
        return self.status == "versendet"

    @property
    def vorgemerkt(self) -> bool:
        return self.status == "vorgemerkt"


def senden(an: str, betreff: str, text: str, anhang: tuple[str, bytes, str] | None = None, reply_to: str | None = None,
           von_name: str | None = None, kunden_id=None, art: str = "system", vorlage: dict | None = None, html: tuple[str, bytes | None] | None = None, lead_id=None,
           automatisch: bool = False) -> tuple[bool, str]:
    """Gibt (ok, Fehlertext) zurück. Wirft nie. Das Ergebnis wird für die Betriebs-Ampel und das Zustell-Protokoll festgehalten.
    html = (fertiges HTML, PNG-Logo für cid:logo@mail oder None): eigenes Layout statt der Standard-Mailvorlage.
    automatisch=True + art="erinnerung": unterbleibt, wenn die Obergrenze (Admin → Einstellungen, Standard aus) für diesen Empfänger erreicht ist."""
    from . import mailfreigabe
    try:
        if mailfreigabe.abfangen(an, betreff, text, anhang, reply_to, von_name, kunden_id, art, vorlage, html, lead_id):
            return Versand(True, mailfreigabe.VORGEMERKT, "vorgemerkt")     # Hintergrundjob: Mail wartet auf deine Freigabe (Admin → Mail-Freigabe)
    except mailfreigabe.FreigabeFehler:
        return Versand(False, "Nicht gesendet: Die Mail konnte nicht zur Freigabe vorgemerkt werden.", "fehlgeschlagen")
    if automatisch and art == "erinnerung" and verlauf.erinnerung_gesperrt(an, kunden_id, lead_id):
        verlauf.notieren(an, betreff, art, False, "nicht gesendet: Obergrenze für Erinnerungen erreicht", kunden_id, lead_id, uebersprungen=True)
        return Versand(False, "Nicht gesendet: Obergrenze für Erinnerungen erreicht.", "uebersprungen")
    ok, grund = _senden(an, betreff, text, anhang, reply_to, von_name, vorlage, html, art)
    if grund != "E-Mail-Versand ist noch nicht eingerichtet.":
        zustellung.protokoll(kunden_id, art, an, ok, grund)
        verlauf.notieren(an, betreff, art, ok, grund, kunden_id, lead_id)
        betrieb.notieren("mail", {"ok_am": betrieb.jetzt()} if ok else {"fehler_am": betrieb.jetzt(), "fehler": grund[:200]})
    return Versand(ok, grund, "versendet" if ok else "fehlgeschlagen")


def _senden(an: str, betreff: str, text: str, anhang: tuple[str, bytes, str] | None = None, reply_to: str | None = None,
            von_name: str | None = None, vorlage: dict | None = None, html: tuple[str, bytes | None] | None = None, art: str = "system") -> tuple[bool, str]:
    try:
        with tx("system") as cur:
            c = einstellungen.lesen(cur, "smtp")
        if not (c.get("host") and c.get("absender")):
            return False, "E-Mail-Versand ist noch nicht eingerichtet."
        msg = EmailMessage()
        von_adr, anzeige = absender_waehlen(c, art)
        if von_adr != c["absender"]:
            with tx("system") as cur:
                text = signatur_anpassen(text, einstellungen.lesen(cur, "firma") or {}, von_adr, art, art not in ("rechnung", "mahnung"))
        msg["From"] = formataddr((von_name or anzeige or c.get("absender_name") or "Markentrix", von_adr))
        if reply_to:
            msg["Reply-To"] = reply_to
        msg["To"] = an
        msg["Subject"] = re.sub(r"[\r\n]+", " ", betreff)   # Zeilenumbrüche (z. B. in Namen) dürfen den Versand nie verhindern
        msg["Date"] = formatdate(localtime=True)
        msg["Message-ID"] = make_msgid(domain=von_adr.split("@")[-1])
        for k, v in mailqualitaet.kopfzeilen(text).items():   # Lead-Mails mit Abmeldelink: List-Unsubscribe + One-Click
            msg[k] = v
        if html:   # eigenes Layout (z. B. Funnel-Mails im Markentrix-CI)
            msg.set_content(text)
            msg.add_alternative(html[0], subtype="html")
            if html[1]:
                msg.get_payload()[1].add_related(html[1], maintype="image", subtype="png", cid="<logo@mail>", disposition="inline")
        else:
            if not vorlage:   # Mail von Markentrix selbst: gleiches saubere Layout, Text und Gruß bleiben unverändert
                vorlage = {"firma": c.get("absender_name") or "Markentrix", "farbe": "#045268", "logo": _markentrix_logo(), "intern": True}
            mailvorlage.inhalt_setzen(msg, text, vorlage["firma"], vorlage.get("signatur"), vorlage.get("farbe"), vorlage.get("logo"), vorlage.get("extras"), vorlage.get("intern", False))
        for name, daten, mime in anhaenge(anhang):
            maintype, subtype = mime.split("/")
            msg.add_attachment(daten, maintype=maintype, subtype=subtype, filename=name)
        host, port, mode = c["host"], int(c.get("port") or 587), c.get("sicherung", "starttls")
        ctx = ssl.create_default_context()
        if mode == "ssl":
            s = smtplib.SMTP_SSL(host, port, timeout=20, context=ctx)
        else:
            s = smtplib.SMTP(host, port, timeout=20)
        with s:
            s.ehlo()
            if mode == "starttls":
                s.starttls(context=ctx)
                s.ehlo()
            if c.get("benutzer"):
                s.login(c["benutzer"], c.get("passwort", ""))
            s.send_message(msg)
        return True, ""
    except Exception as e:  # bewusst breit: der Aufrufer zeigt nur den Text an
        return False, f"{type(e).__name__}: {str(e)[:200]}"


SIGNATUR = "\n\nViele Grüße\nIhr Markentrix-Team"
SIGNATUR_DU = "\n\nViele Grüße\nDein Markentrix-Team"   # Vertriebler duzen wir, Kunden und Leads siezen wir


def einladung(an: str, name: str | None, link: str, rolle: str, tage: int, anhang: tuple[str, bytes, str] | None = None) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    du = rolle == "vertrieb"   # Vertriebler duzen wir (wie im Vertriebsportal), Kunden siezen wir
    if rolle == "kunde":
        wofuer = "Ihr Zugang zum Markentrix-Kundenportal ist eingerichtet."
    elif du:
        wofuer = ("Dein Zugang zum Markentrix-Vertriebsportal ist eingerichtet. Dort siehst du deine Leads, hältst fest, wer angerufen wurde oder einen Termin hat, "
                  "und behältst deine Kunden und Provisionen im Blick.")
    else:
        wofuer = "Ihr Zugang zum Markentrix-Portal ist eingerichtet."
    text = (f"{hallo}\n\n{wofuer}\n\nBitte lege über diesen Link dein Passwort fest " if du else f"{hallo}\n\n{wofuer}\n\nBitte legen Sie über diesen Link Ihr Passwort fest ")
    text += (f"(der Link ist {tage} Tage gültig und nur einmal nutzbar):\n\n{link}\n\n"
             + (f"Danach meldest du dich mit dieser E-Mail-Adresse unter {config.BASE_URL} an.\n\n" if du else f"Danach melden Sie sich mit dieser E-Mail-Adresse unter {config.BASE_URL} an.\n\n")
             + ("Tipp: Am Handy kannst du das Portal wie eine App nutzen. Öffne es dazu auf Android in Google Chrome bzw. auf dem iPhone in Safari. Nach der Anmeldung zeigt dir das Portal in wenigen Schritten mit Bildern, wie die Installation geht "
                if du else "Tipp: Am Handy können Sie das Portal wie eine App nutzen. Öffnen Sie es dazu auf Android in Google Chrome bzw. auf dem iPhone in Safari. Nach der Anmeldung zeigt Ihnen das Portal in wenigen Schritten mit Bildern, wie die Installation geht ")
             + "(Android: Menü ⋮ → „App installieren“, iPhone: Teilen → „Zum Home-Bildschirm“)."
             + (("\n\nIm Anhang findest du die Anleitung als PDF. Sie steht auch jederzeit im Portal zum Herunterladen bereit." if du else "\n\nIm Anhang finden Sie die Anleitung als PDF. Sie steht auch jederzeit im Portal zum Herunterladen bereit.") if anhang else "")
             + (SIGNATUR_DU if du else SIGNATUR))
    return senden(an, "Dein Zugang zum Markentrix-Vertriebsportal" if du else "Ihr Zugang zum Markentrix-Portal", text, anhang=anhang)


def passwort_zuruecksetzen(an: str, link: str) -> tuple[bool, str]:
    text = (f"Hallo,\n\nfür Ihr Konto wurde das Zurücksetzen des Passworts angefordert.\n\n"
            f"Über diesen Link legen Sie ein neues Passwort fest (gültig {config.RESET_HOURS} Stunden):\n\n{link}\n\n"
            "Wenn Sie das nicht angefordert haben, können Sie diese E-Mail ignorieren." + SIGNATUR)
    return senden(an, "Passwort zurücksetzen – Markentrix-Portal", text)


def neue_anfragen(an: str, firma: str, anfragen: list) -> tuple[bool, str]:
    zeilen = []
    for a in anfragen:
        zeilen.append(f"- {a.get('name') or 'Unbekannt'} ({a.get('kontakt') or 'ohne Kontaktangabe'}) über {a.get('quelle')}\n  {(a.get('nachricht') or '').strip()[:300]}")
    n = len(anfragen)
    text = (f"Hallo,\n\nüber {firma} " + ("ist eine neue Anfrage eingegangen:" if n == 1 else f"sind {n} neue Anfragen eingegangen:") +
            "\n\n" + "\n\n".join(zeilen) + f"\n\nAlle Anfragen sehen Sie im Portal: {config.BASE_URL}/app#anfragen" + SIGNATUR)
    return senden(an, "Neue Anfrage" if n == 1 else f"{n} neue Anfragen", text)


def termin_erinnerung(an: str, termine: list) -> tuple[bool, str]:
    zeilen = [f"- {t['beginn'].strftime('%d.%m.%Y um %H:%M')} Uhr: {t['titel']}" + (f" ({t['kontakt_name']})" if t.get("kontakt_name") else "") for t in termine]
    text = ("Hallo,\n\nzur Erinnerung, diese Termine stehen bald an:\n\n" + "\n".join(zeilen) + f"\n\nIhre Termine: {config.BASE_URL}/app#termine" + SIGNATUR)
    return senden(an, "Erinnerung: anstehende Termine", text)


def monatsbericht(an: str, firma: str, monat: str, pdf: bytes, dateiname: str, tipp: dict | None = None) -> tuple[bool, str]:
    text = (f"Hallo,\n\nanbei Ihr Monatsbericht für {monat}: was bei {firma} über Ihre Website, Anfragen und Automatisierungen gelaufen ist.\n\n"
            + (f"Unser Tipp für den nächsten Monat: {tipp['titel']}. {tipp['text']}\n\n" if tipp else "") +
            f"Den Bericht finden Sie auch jederzeit im Portal: {config.BASE_URL}/app#berichte\n\nBei Fragen melden Sie sich gern." + SIGNATUR)
    return senden(an, f"Ihr Monatsbericht {monat}", text, (dateiname, pdf, "application/pdf"))


def _mit(text: str, zusatz: str) -> str:
    """AGB-Hinweis vor die Grußformel setzen."""
    return text.replace(SIGNATUR, zusatz + SIGNATUR, 1) if zusatz and SIGNATUR in text else text + zusatz


AGB_ZEILE = "\n\nUnsere Allgemeinen Geschäftsbedingungen (AGB) finden Sie als PDF im Anhang."


def beleg(an: str, art: str, nummer: str, name: str | None, pdf_bytes: bytes, dateiname: str, faellig=None, angebot_link: bool = False, link: str | None = None, termine: str = "") -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    agb_pdf = agb.anhang()
    zusatz = AGB_ZEILE if agb_pdf else ""
    if art == "angebot":
        ziel = f"\n\nSie können es online ansehen und dort direkt annehmen: {link}" if link else (f"\n\nSie können es im Kundenportal ansehen und dort direkt annehmen: {config.BASE_URL}/app#belege" if angebot_link else "")
        if link:   # Nur der Link, ohne PDF-Anhang: So lässt sich nachvollziehen, ob das Angebot geöffnet wurde. Das PDF gibt es auf der Angebotsseite.
            text = (f"{hallo}\n\nunser Angebot {nummer} liegt für Sie bereit. Hier können Sie es ansehen, als PDF herunterladen und direkt annehmen:\n{link}"
                    + ("\n\n" + termine.strip() if termine else "") + "\n\nBei Fragen melden Sie sich gern." + SIGNATUR)
            return senden(an, f"Angebot {nummer}", _mit(text, zusatz), agb_pdf)
        text = f"{hallo}\n\nanbei unser Angebot {nummer}." + ziel + ("\n\n" + termine.strip() if termine else "") + "\n\nBei Fragen melden Sie sich gern." + SIGNATUR
        return senden(an, f"Angebot {nummer}", _mit(text, zusatz), [(dateiname, pdf_bytes, "application/pdf")] + ([agb_pdf] if agb_pdf else []))
    text = (f"{hallo}\n\nanbei erhalten Sie die Rechnung {nummer}." + (f"\nBitte überweisen Sie den Betrag bis zum {faellig:%d.%m.%Y}." if faellig else "")
            + ("\n\nDie Rechnungsdaten sind im PDF zusätzlich maschinenlesbar enthalten (E-Rechnung im Format ZUGFeRD), Ihre Buchhaltung kann sie direkt einlesen." if b"factur-x.xml" in pdf_bytes else "") +
            "\n\nBei Fragen melden Sie sich gern." + SIGNATUR)
    return senden(an, f"Rechnung {nummer}", _mit(text, zusatz), [(dateiname, pdf_bytes, "application/pdf")] + ([agb_pdf] if agb_pdf else []), art="rechnung")


def lead_angebot(an: str, name: str | None, firma: str, nummer: str, pdf_bytes: bytes, dateiname: str, gueltig, link: str, absender: str, erinnerung: bool = False, termine: str = "") -> tuple[bool, str]:
    hallo = f"Guten Tag {name}," if name else "Guten Tag,"
    agb_pdf = agb.anhang()
    zusatz = AGB_ZEILE if agb_pdf else ""
    if erinnerung:
        text = (f"{hallo}\n\nwir wollten kurz nachfragen, ob Sie unser Angebot {nummer} für {firma} schon ansehen konnten.\n\n"
                f"Hier können Sie es online ansehen, als PDF herunterladen und direkt annehmen:\n{link}\n\n"
                + (f"Das Angebot ist gültig bis zum {gueltig:%d.%m.%Y}.\n\n" if gueltig else "")
                + "Falls Sie Fragen haben oder etwas angepasst werden soll, antworten Sie einfach auf diese Mail." + SIGNATUR)
        return senden(an, f"Erinnerung: Ihr Angebot {nummer} von {absender}", _mit(text, zusatz), agb_pdf)
    text = (f"{hallo}\n\nvielen Dank für Ihr Interesse. Unser Angebot {nummer} für {firma} liegt für Sie bereit.\n\n"
            f"Hier können Sie es ansehen, als PDF herunterladen und direkt annehmen:\n{link}\n\n"
            + termine
            + (f"Das Angebot ist gültig bis zum {gueltig:%d.%m.%Y}.\n\n" if gueltig else "")
            + "Bei Fragen melden Sie sich gern, wir sprechen alles in Ruhe durch." + SIGNATUR)
    return senden(an, f"Ihr Angebot {nummer} von {absender}", _mit(text, zusatz), agb_pdf)


def gespraech_erinnerung(an: str, name: str | None, wann: str, absagen: str, ort: str, stunden: int) -> tuple[bool, str]:
    hallo = f"Guten Tag {name}," if name else "Guten Tag,"
    wann_text = "morgen" if stunden >= 12 else "heute"
    text = (f"{hallo}\n\nkurze Erinnerung an unser Gespräch {wann_text}: {wann}.\n{ort}\n\n"
            f"Falls es nicht passt, sagen Sie bitte hier ab oder suchen Sie sich einen neuen Termin aus: {absagen}" + SIGNATUR)
    return senden(an, f"Erinnerung: Unser Gespräch {wann_text}, {wann}", text)


def angebot_bestaetigung(an: str, name: str | None, nummer: str) -> tuple[bool, str]:
    hallo = f"Guten Tag {name}," if name else "Guten Tag,"
    text = (f"{hallo}\n\nvielen Dank, wir haben Ihre Annahme des Angebots {nummer} erhalten und freuen uns auf die Zusammenarbeit.\n\n"
            "So geht es weiter: Wir melden uns innerhalb von ein bis zwei Werktagen persönlich bei Ihnen, klären die letzten Fragen und legen Ihren Zugang an. "
            "Sie bekommen dann eine Einladung zu Ihrem Kundenportal, in dem Sie alles Weitere ausfüllen und verfolgen können.\n\n"
            "Wenn Sie vorher etwas wissen möchten, antworten Sie einfach auf diese Mail." + SIGNATUR)
    return senden(an, f"Ihre Annahme von Angebot {nummer}: so geht es weiter", text)


def avv(an: str, name: str | None, pdf_bytes: bytes) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    text = (f"{hallo}\n\nanbei erhalten Sie den Vertrag zur Auftragsverarbeitung (AVV) nach Art. 28 DSGVO. Er regelt, wie wir personenbezogene Daten in Ihrem Auftrag verarbeiten.\n\n"
            "Bitte unterschreiben Sie ihn und senden Sie uns ihn unterschrieben zurück (Scan oder Foto genügt)." + SIGNATUR)
    return senden(an, "Vertrag zur Auftragsverarbeitung (AVV)", text, ("Auftragsverarbeitungsvertrag.pdf", pdf_bytes, "application/pdf"))


def vertrag_dokument(an: str, name: str | None, art: str, pdf_bytes: bytes, dateiname: str) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    if art == "referenz":
        text = (f"{hallo}\n\nanbei erhalten Sie unseren Referenzvertrag. Damit dürfen wir Ihr Projekt in unserer Eigenwerbung zeigen, aber nur, was Sie ausdrücklich freigeben.\n\n"
                "So geht es: Kreuzen Sie in Anlage 1 nur die Punkte an, die für Sie in Ordnung sind (alles andere bleibt tabu), und unterschreiben Sie. Das Formular lässt sich am Bildschirm ausfüllen. "
                "Senden Sie es uns anschließend unterschrieben zurück (Scan oder Foto genügt). Einfacher geht es direkt in Ihrem Portal: Dort können Sie Ihre Auswahl treffen und den Vertrag mit einem Klick bestätigen, " + f"{config.BASE_URL}/app#vertraege\n\n"
                "Das ist freiwillig und völlig unabhängig von Ihrem Auftrag. Sie können es jederzeit ohne Begründung widerrufen, ohne dass Ihnen daraus ein Nachteil entsteht." + SIGNATUR)
        betreff = "Referenzvertrag: Ihre Freigabe für unsere Referenzen"
    else:
        text = (f"{hallo}\n\nanbei erhalten Sie den Handelsvertretervertrag für Ihre Zusammenarbeit mit Markentrix.\n\n"
                "Bitte lesen Sie ihn in Ruhe, ergänzen Sie Ihre Angaben (Anlage 3 mit den Fragen zu Ihrer Selbständigkeit) und unterschreiben Sie ihn. "
                "Das Formular lässt sich am Bildschirm ausfüllen. Senden Sie es uns anschließend unterschrieben zurück (Scan oder Foto genügt). Einfacher geht es direkt in Ihrem Partnerportal: Dort tragen Sie Ihre Angaben ein und bestätigen den Vertrag mit einem Klick, " + f"{config.BASE_URL}/vertrieb#vertrag. Bei Fragen melden Sie sich jederzeit." + SIGNATUR)
        betreff = "Handelsvertretervertrag Markentrix"
    return senden(an, betreff, text, (dateiname, pdf_bytes, "application/pdf"), art="vertrag")


def vertrag_kopie(an: str, name: str | None, art: str, pdf_bytes: bytes, dateiname: str) -> tuple[bool, str]:
    was = "Referenzvertrag" if art == "referenz" else "Handelsvertretervertrag"
    text = (f"Hallo {name or ''},\n\nvielen Dank, Sie haben den {was} im Portal bestätigt. Anbei erhalten Sie Ihre Kopie mit dem Bestätigungsprotokoll auf der letzten Seite. Bitte bewahren Sie sie auf."
            + ("\n\nSie können die Freigabe jederzeit ohne Angabe von Gründen widerrufen, im Portal unter „Referenzvertrag“ oder per Mail." if art == "referenz" else "") + SIGNATUR)
    return senden(an, f"Ihre Kopie: {was} bestätigt", text, (dateiname, pdf_bytes, "application/pdf"), art="vertrag")


def vertrag_online_team(an: str, wer: str, art: str, name: str, link: str) -> tuple[bool, str]:
    was = "Referenzvertrag" if art == "referenz" else "Handelsvertretervertrag"
    t = f"{wer} hat den {was} im Portal bestätigt (durch {name}).\n\nAnsehen im Admin-Bereich: {config.BASE_URL}{link}\n\n(automatische Meldung des Portals)"
    return senden(an, f"{was} bestätigt: {wer}", t)


def referenz_widerruf_team(an: str, firma: str, hinweis: str, link: str) -> tuple[bool, str]:
    t = (f"{firma} hat die Referenz-Freigabe im Portal widerrufen.\n" + (f"Hinweis des Kunden: {hinweis}\n" if hinweis else "") +
         f"\nBitte alle freigegebenen Inhalte (Website, Social Media, Verzeichnisse, Präsentationen) innerhalb von 7 Tagen entfernen (§ 7 Referenzvertrag).\n\nAnsehen: {config.BASE_URL}{link}\n\n(automatische Meldung des Portals)")
    return senden(an, f"Referenz widerrufen: {firma}", t)


def vertrag_erinnerung(an: str, name: str | None, art: str) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    if art == "referenz":
        text = (f"{hallo}\n\nwir haben Ihnen vor einigen Tagen den Referenzvertrag geschickt. Falls Sie ihn noch ansehen möchten: Das geht in Ihrem Portal mit wenigen Klicks, {config.BASE_URL}/app#vertraege\n\n"
                "Das ist völlig freiwillig. Wenn Sie keine Referenz freigeben möchten, brauchen Sie nichts zu tun. Sie haben keinerlei Nachteile." + SIGNATUR)
        betreff = "Erinnerung: Referenzvertrag (freiwillig)"
    else:
        text = (f"{hallo}\n\nder Handelsvertretervertrag für Ihre Zusammenarbeit mit Markentrix liegt noch unbestätigt bei Ihnen. Sie können ihn direkt im Partnerportal ausfüllen und bestätigen, {config.BASE_URL}/vertrieb#vertrag\n\n"
                "Bei Fragen melden Sie sich jederzeit." + SIGNATUR)
        betreff = "Erinnerung: Handelsvertretervertrag"
    return senden(an, betreff, text)


def umfrage_unzufrieden(an: str, firma: str, nr: str, punkte: int, kommentar: str, kid: str) -> tuple[bool, str]:
    t = (f"{firma} ({nr}) hat in der Zufriedenheitsumfrage {punkte} von 10 Punkten gegeben.\n" + (f"Kommentar: {kommentar}\n" if kommentar else "") +
         f"\nBitte zeitnah persönlich melden und nachfragen, was nicht gut läuft.\n\nKunde im Admin-Bereich: {config.BASE_URL}/admin#kunde/{kid}\n\n(automatische Meldung des Portals)")
    return senden(an, f"Unzufriedener Kunde: {firma} ({punkte}/10)", t)


def umfrage_einladung(an: str, name: str | None) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    text = (f"{hallo}\n\nSie haben zugestimmt, dass wir Sie gelegentlich per Mail um Ihre Meinung bitten. Wie zufrieden sind Sie mit uns? Die Antwort dauert zehn Sekunden: {config.BASE_URL}/app\n\n"
            f"Die Zustimmung können Sie jederzeit in den Einstellungen des Portals widerrufen." + SIGNATUR)
    return senden(an, "Wie zufrieden sind Sie mit Markentrix?", text)


def umfrage_projekt_einladung(an: str, name: str | None) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    text = (f"{hallo}\n\nIhr Projekt ist abgeschlossen. Sie haben zugestimmt, dass wir Sie gelegentlich per Mail um Ihre Meinung bitten. Wie zufrieden sind Sie mit dem Ergebnis und der Zusammenarbeit? "
            f"Die Antwort dauert zehn Sekunden: {config.BASE_URL}/app\n\nDie Zustimmung können Sie jederzeit in den Einstellungen des Portals widerrufen." + SIGNATUR)
    return senden(an, "Wie zufrieden sind Sie mit Ihrem Projekt?", text)


def abnahme_bitte(an: str, name: str | None, titel: str) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    text = (f"{hallo}\n\nIhr Projekt „{titel}“ ist fertig und wartet auf Ihre Abnahme. Die Prüfliste, die wir abgearbeitet haben, sehen Sie im Portal. "
            f"Dort können Sie die Abnahme mit einem Klick bestätigen oder uns Hinweise geben: {config.BASE_URL}/app" + SIGNATUR)
    return senden(an, f"Bitte Abnahme bestätigen: {titel}", text)


def vertrieb_nachfassen(an: str, name: str | None, leads: list) -> tuple[bool, str]:
    zeilen = []
    for l in leads[:10]:
        wann = f"Wiedervorlage {l['wiedervorlage_am']:%d.%m.}" if l["wiedervorlage_am"] else "seit über einer Woche kein Kontakt"
        zeilen.append(f"- {l['firma']}" + (f" ({l['ort']})" if l["ort"] else "") + f": {wann}")
    mehr = f"\n… und {len(leads) - 10} weitere" if len(leads) > 10 else ""
    text = (f"Guten Morgen {(name or '').split()[0] if name else ''},\n\nheute warten {len(leads)} Leads auf dein Nachfassen:\n\n" + "\n".join(zeilen) + mehr +
            f"\n\nIm Portal (Heute anrufen) kannst du direkt anrufen und das Ergebnis festhalten: {config.BASE_URL}/vertrieb#heute\n\nDiese Erinnerung kannst du im Portal unter „Konto“ ausschalten." + SIGNATUR_DU)
    return senden(an, f"Heute nachfassen: {len(leads)} Leads", text)


def avv_portal(an: str, name: str | None) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    text = (f"{hallo}\n\nder Vertrag zur Auftragsverarbeitung (AVV) nach Art. 28 DSGVO liegt in Ihrem Portal zur Bestätigung bereit. "
            f"Sie können ihn dort lesen und mit einem Klick bestätigen, Drucken und Unterschreiben ist nicht nötig.\n\n{config.BASE_URL}/app#avv" + SIGNATUR)
    return senden(an, "Vertrag zur Auftragsverarbeitung: bitte bestätigen", text)


def website_aktualisiert(an: str, name: str | None, domain: str, hinweis: str, kid=None) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    was = f"\n\nDas haben wir geändert:\n{hinweis}" if hinweis.strip() else ""
    text = (f"{hallo}\n\ndas Update Ihrer Website {domain} ist online.{was}\n\nBitte schauen Sie kurz drüber: https://{domain}\n\n"
            f"Wenn Ihnen etwas auffällt oder noch etwas fehlt, schreiben Sie uns einfach im Portal unter „Nachrichten“: {config.BASE_URL}/app#nachrichten" + SIGNATUR)
    return senden(an, f"Ihre Website ist aktualisiert: {domain}", text, kunden_id=kid, art="website")


def website_online(an: str, name: str | None, domain: str, hinweis: str, kid=None) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    extra = f"\n\n{hinweis.strip()}" if hinweis.strip() else ""
    text = (f"{hallo}\n\nIhre neue Website ist online: https://{domain}{extra}\n\nSie ist ab sofort für alle erreichbar. Bitte schauen Sie sich alles in Ruhe an, auch am Handy. "
            f"Kleine Wünsche und Korrekturen schicken Sie uns bitte im Portal unter „Nachrichten“: {config.BASE_URL}/app#nachrichten\n\n"
            f"Tipp: Tragen Sie die neue Adresse in Ihre E-Mail-Signatur, auf Visitenkarten und in Ihr Google-Unternehmensprofil ein." + SIGNATUR)
    return senden(an, f"Ihre neue Website ist online: {domain}", text, kunden_id=kid, art="website")


def avv_erinnerung_kunde(an: str, name: str | None) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    text = (f"{hallo}\n\nkleine Erinnerung: Der Vertrag zur Auftragsverarbeitung (AVV) wartet in Ihrem Portal noch auf Ihre Bestätigung. "
            f"Es dauert nur einen Klick: {config.BASE_URL}/app#avv\n\nOhne diesen Vertrag dürfen wir keine Daten Ihrer Kundinnen und Kunden verarbeiten." + SIGNATUR)
    return senden(an, "Erinnerung: AVV bitte bestätigen", text)


def willkommen_start(an: str, name: str | None, firma: str, punkte: list[str]) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    liste = "\n".join("- " + p for p in punkte)
    text = (f"{hallo}\n\nschön, dass {firma} dabei ist! Damit wir zügig starten können, brauchen wir von Ihnen:\n\n{liste}\n\n"
            f"So geht es weiter:\n"
            f"1. Sie erledigen die Punkte oben direkt im Portal: {config.BASE_URL}/app\n"
            f"2. Wir prüfen Ihre Angaben und melden uns bei Rückfragen, in der Regel innerhalb von zwei Werktagen.\n"
            f"3. Danach bauen wir auf und zeigen Ihnen das Ergebnis zur Freigabe. Im Portal sehen Sie jederzeit, wer gerade am Zug ist.\n\n"
            f"Bei Fragen schreiben Sie uns einfach über „Nachrichten“ im Portal." + SIGNATUR)
    return senden(an, f"Willkommen bei Markentrix: so starten wir für {firma}", text)


def avv_bestaetigt_team(an: str, firma: str, kundennummer: str, name: str, kid: str) -> tuple[bool, str]:
    t = (f"{firma} ({kundennummer}) hat den AVV im Portal bestätigt (durch {name}).\n\nAnsehen im Admin-Bereich: {config.BASE_URL}/admin#kunde/{kid}" + "\n\n(automatische Meldung des Portals)")
    return senden(an, f"AVV bestätigt: {firma}", t)


def uav_aenderung(an: str, name: str | None, art: str, uav: str, leistung: str, wirksam: str, hinweis: str) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    was = "ein zusätzlicher Unterauftragsverarbeiter" if art == "neu" else "ein Wechsel eines Unterauftragsverarbeiters"
    text = (f"{hallo}\n\nnach Ziffer 5 unseres Vertrags zur Auftragsverarbeitung (AVV) informieren wir Sie vorab über eine geplante Änderung: {was}.\n\n"
            f"Unternehmen: {uav}\nLeistung: {leistung}\nGeplant ab: {wirksam}\n" + (f"\n{hinweis}\n" if hinweis else "") +
            f"\nSie können der Änderung bis zu diesem Datum aus wichtigem datenschutzrechtlichem Grund widersprechen, direkt im Portal unter „Datenschutz-Vertrag“: {config.BASE_URL}/app#avv\n"
            "Ohne Widerspruch gilt die Änderung als genehmigt. Bis zu einer Klärung setzen wir den neuen Anbieter für Sie nicht ein." + SIGNATUR)
    return senden(an, f"Information zur Auftragsverarbeitung: Änderung bei Unterauftragsverarbeitern ({uav})", text)


def uav_widerspruch_team(an: str, firma: str, kundennummer: str, uav: str, name: str, grund: str, kid: str) -> tuple[bool, str]:
    t = (f"{firma} ({kundennummer}) widerspricht der Änderung bei Unterauftragsverarbeitern: {uav}\n\nEingelegt von: {name}\nBegründung: {grund}\n\n"
         f"Der neue Anbieter darf für diesen Kunden nicht eingesetzt werden, bis das geklärt ist.\nAdmin-Bereich: {config.BASE_URL}/admin#kunde/{kid}" + "\n\n(automatische Meldung des Portals)")
    return senden(an, f"Widerspruch gegen Unterauftragsverarbeiter: {firma}", t)


def onboarding_erinnerung_kunde(an: str, name: str | None, offen: list[str]) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    text = (f"{hallo}\n\nfür einen guten Start fehlt uns von Ihnen noch Folgendes: bitte " + " und ".join(offen) + f".\n\nDas geht direkt im Portal: {config.BASE_URL}/app\n\nWenn Sie Hilfe brauchen, schreiben Sie uns einfach dort eine Nachricht." + SIGNATUR)
    return senden(an, "Für Ihren Start fehlt noch etwas", text)


def lead_folge(an: str, name: str | None, firma: str, betreff: str, text: str, token: str) -> tuple[bool, str]:
    kopf = {"name": name or "Sie", "firma": firma, "buchen": config.BASE_URL.rstrip("/") + "/buchen"}
    try:
        body = text.format(**kopf)
    except (KeyError, IndexError, ValueError):
        body = text
    abmelden = config.BASE_URL.rstrip("/") + "/api/public/abmelden?t=" + token
    return senden(an, betreff, body + SIGNATUR + f"\n\n--\nSie möchten dazu nichts mehr von uns erhalten? Hier abmelden: {abmelden}")


def _funnel_logo() -> bytes | None:
    try:
        return (Path(__file__).resolve().parent.parent / "static" / "funnel" / "logo-mail.png").read_bytes()
    except OSError:
        return None


def funnel_mail(an: str, betreff: str, text: str, token: str, anhang: tuple[str, bytes, str] | None = None,
                html_text: str | None = None, ergebnis: dict | None = None) -> tuple[bool, str]:
    """Mail an einen Funnel-Lead (Ergebnis des Website-Checks oder Nachfass-Mail): fertiger Text, Gruß vom Team und Abmeldelink.
    HTML im Markentrix-CI; html_text = derselbe Text mit Markierung für die Ergebnis-Karte (sonst text)."""
    from . import funnelmail
    abmelden = config.BASE_URL.rstrip("/") + "/api/public/abmelden?t=" + token
    try:
        with tx("system") as cur:
            firma = einstellungen.lesen(cur, "firma") or {}
        logo = _funnel_logo()
        html = (funnelmail.html_mail(html_text or text, firma, abmelden, config.BASE_URL.rstrip("/") + "/impressum", ergebnis, "logo@mail" if logo else None), logo)
    except Exception:  # noqa: BLE001 - ohne gestaltete Fassung geht die Mail im Standard-Layout raus
        html = None
    return senden(an, betreff, text.rstrip() + SIGNATUR + f"\n\n--\nSie möchten dazu nichts mehr von uns erhalten? Hier abmelden: {abmelden}", anhang=anhang, art="lead", html=html)


def kunden_feedback(an: str, name: str | None) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    text = (f"{hallo}\n\nSie sind jetzt seit gut einem Monat bei uns. Wie läuft es aus Ihrer Sicht? Im Portal können Sie uns in zehn Sekunden eine Bewertung geben, "
            f"und jederzeit eine Nachricht schreiben, wenn etwas fehlt: {config.BASE_URL}/app" + SIGNATUR)
    return senden(an, "Wie läuft es bei Ihnen?", text)


def mahn_text(titel: str, nummer: str, name: str | None = None) -> str:
    """Vorgeschlagener Mailtext zur Zahlungserinnerung oder Mahnung (vor dem Versand bearbeitbar)."""
    hallo = f"Guten Tag {name}," if name else "Guten Tag,"
    return (f"{hallo}\n\nzur Rechnung {nummer} finden Sie im Anhang eine {titel}." + "\n\nSollte sich die Zahlung mit dieser Nachricht überschnitten haben, betrachten Sie sie bitte als gegenstandslos." + SIGNATUR)


def mahnung(an: str, titel: str, nummer: str, pdf_bytes: bytes, dateiname: str, text: str | None = None, name: str | None = None) -> tuple[bool, str]:
    return senden(an, f"{titel} zu Rechnung {nummer}", text or mahn_text(titel, nummer, name), (dateiname, pdf_bytes, "application/pdf"), art="mahnung")


# ---------------------------------------------------------------- Zusammenarbeit (Nachrichten, Freigaben, Aufgaben)
def _kurz(text: str, n: int = 400) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else text[:n].rstrip() + " …"


def ticket_neu_team(an: str, nr: str, firma: str, kundennummer: str, betreff: str, art: str, text: str) -> tuple[bool, str]:
    t = (f"Neue Nachricht von {firma} ({kundennummer}), {art}:\n\n{nr}: {betreff}\n\n{_kurz(text)}\n\n"
         f"Antworten im Admin-Bereich: {config.BASE_URL}/admin#postfach" + "\n\n(automatische Meldung des Portals)")
    return senden(an, f"Neu: {nr} {betreff} ({firma})", t)


def ticket_antwort_team(an: str, nr: str, firma: str, betreff: str, text: str) -> tuple[bool, str]:
    t = (f"{firma} hat auf {nr} ({betreff}) geantwortet:\n\n{_kurz(text)}\n\nAdmin-Bereich: {config.BASE_URL}/admin#postfach" + "\n\n(automatische Meldung des Portals)")
    return senden(an, f"Antwort: {nr} {betreff} ({firma})", t)


def ticket_antwort_kunde(an: str, name: str | None, nr: str, betreff: str, text: str, erledigt: bool = False) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    t = (f"{hallo}\n\nzu Ihrer Nachricht {nr} ({betreff}) gibt es eine Antwort von uns:\n\n{_kurz(text)}\n\n" +
         ("Wir haben die Anfrage damit als erledigt markiert. Wenn noch etwas offen ist, antworten Sie einfach im Portal.\n\n" if erledigt else "") +
         f"Sie können direkt im Portal antworten: {config.BASE_URL}/app#nachrichten" + SIGNATUR)
    return senden(an, f"Antwort zu {nr}: {betreff}", t)


def ticket_erledigt_kunde(an: str, name: str | None, nr: str, betreff: str) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    t = (f"{hallo}\n\nIhre Anfrage {nr} ({betreff}) ist erledigt.\n\nWenn noch etwas offen ist, antworten Sie einfach im Portal, dann öffnen wir sie wieder. "
         f"Über eine kurze Bewertung freuen wir uns: {config.BASE_URL}/app#nachrichten" + SIGNATUR)
    return senden(an, f"Erledigt: {nr} {betreff}", t)


def freigabe_anfrage_kunde(an: str, name: str | None, titel: str, link: str | None = None) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    t = (f"{hallo}\n\nwir bitten um Ihre Freigabe: {titel}\n\n")
    if link:
        t += (f"Direkt ansehen und freigeben, ohne Anmeldung (Link 14 Tage gültig):\n{link}\n\n"
              f"Oder im Portal: {config.BASE_URL}/app#freigaben" + SIGNATUR)
    else:
        t += ("Bitte sehen Sie es sich im Portal an und geben Sie es frei oder teilen Sie uns mit, was geändert werden soll: "
              f"{config.BASE_URL}/app#freigaben" + SIGNATUR)
    return senden(an, f"Bitte um Freigabe: {titel}", t)


def freigabe_erinnerung_kunde(an: str, name: str | None, titel: str) -> tuple[bool, str]:
    hallo = f"Hallo {name}," if name else "Hallo,"
    t = (f"{hallo}\n\nzur Erinnerung: Wir warten noch auf Ihre Freigabe für \"{titel}\".\n\nIm Portal geht es mit zwei Klicks: {config.BASE_URL}/app#freigaben" + SIGNATUR)
    return senden(an, f"Erinnerung: Freigabe {titel}", t)


def freigabe_entschieden_team(an: str, firma: str, titel: str, status: str, kommentar: str | None, wer: str) -> tuple[bool, str]:
    ergebnis = "freigegeben" if status == "freigegeben" else "abgelehnt (Änderungswunsch)"
    t = (f"{firma} hat \"{titel}\" {ergebnis} (durch {wer}).\n" + (f"\nKommentar: {kommentar}\n" if kommentar else "") +
         f"\nAdmin-Bereich: {config.BASE_URL}/admin#freigaben" + "\n\n(automatische Meldung des Portals)")
    return senden(an, f"Freigabe {ergebnis}: {titel} ({firma})", t)


def aufgaben_digest_team(an: str, aufgaben: list) -> tuple[bool, str]:
    """Sammelmail „neue Aufgaben“. Jeder Eintrag: Text oder {'titel', 'detail': [Zeilen], 'link'} (was genau offen ist und wohin man klicken muss)."""
    teile = []
    for i, a in enumerate(aufgaben, 1):
        if isinstance(a, str):
            a = {"titel": a, "detail": [], "link": f"{config.BASE_URL}/admin#aufgaben"}
        teile.append(f"{i}. {a['titel']}\n" + "".join(z + "\n" for z in a.get("detail") or []) + (a.get("link") or ""))
    t = (f"Neue Aufgaben im Portal ({len(aufgaben)}):\n\n" + "\n\n".join(teile) + f"\n\nAlle Aufgaben: {config.BASE_URL}/admin#aufgaben" + "\n\n(automatische Meldung des Portals)")
    return senden(an, f"{len(aufgaben)} neue Aufgabe" + ("n" if len(aufgaben) != 1 else ""), t)


def stammdaten_geaendert_team(an: str, firma: str, kundennummer: str, aenderung: str) -> tuple[bool, str]:
    t = f"{firma} ({kundennummer}) hat Stammdaten im Portal geändert:\n\n{aenderung}\n\nBitte bei Rechnungen und Verträgen beachten.\n\n(automatische Meldung des Portals)"
    return senden(an, f"Stammdaten geändert: {firma}", t)


def briefing_team(an: str, firma: str, kundennummer: str, kid: str) -> tuple[bool, str]:
    t = (f"{firma} ({kundennummer}) hat das Briefing abgeschickt.\n\nAnsehen im Admin-Bereich: {config.BASE_URL}/admin#kunde/{kid}" + "\n\n(automatische Meldung des Portals)")
    return senden(an, f"Briefing abgeschickt: {firma}", t)


def website_check_team(an: str, name: str, firma: str, email: str, website: str, score, neu: bool, lead_id: str) -> tuple[bool, str]:
    t = (f"{'Neuer Lead' if neu else 'Wiederholter Website-Check'} über markentrix.de:\n\nName: {name or '-'}\nFirma: {firma}\nE-Mail: {email}\nGeprüfte Website: {website or '-'}\nErgebnis: {score if score is not None else '-'} von 100\n\n"
         f"Ansehen im Admin-Bereich: {config.BASE_URL}/admin#lead/{lead_id}" + "\n\n(automatische Meldung des Portals)")
    return senden(an, f"{'Neuer Lead' if neu else 'Website-Check'}: {firma} ({website or 'ohne Website'})", t)


def mandat_bestaetigt(an: str, name: str | None, referenz: str, iban_ende: str, glaeubiger_id: str, firma: str) -> tuple[bool, str]:
    text = (f"{'Hallo ' + name + ',' if name else 'Guten Tag,'}\n\nSie haben {firma} ein SEPA-Lastschriftmandat erteilt. Zur Bestätigung:\n\n"
            f"Mandatsreferenz: {referenz}\nGläubiger-Identifikationsnummer: {glaeubiger_id}\nKonto: ...{iban_ende}\n\n"
            "Rechnungen werden künftig von diesem Konto eingezogen. Vor jedem Einzug erhalten Sie eine Ankündigung mit Betrag und Datum. "
            "Sie können das Mandat jederzeit im Kundenportal unter Angebote & Rechnungen widerrufen." + SIGNATUR)
    return senden(an, "Bestätigung Ihres SEPA-Lastschriftmandats", text)


def lastschrift_vorab(an: str, name: str | None, positionen: list, datum, referenz: str, glaeubiger_id: str, firma: str) -> tuple[bool, str]:
    summe = sum(p[1] for p in positionen)
    zeilen = "\n".join(f"- Rechnung {n}: {c / 100:.2f} EUR".replace(".", ",") for n, c in positionen)
    text = (f"{'Hallo ' + name + ',' if name else 'Guten Tag,'}\n\nwir ziehen am {datum:%d.%m.%Y} per SEPA-Lastschrift ein:\n\n{zeilen}\n"
            f"Gesamt: {summe / 100:.2f} EUR\n\n".replace(".", ",") +
            f"Mandatsreferenz: {referenz}\nGläubiger-Identifikationsnummer: {glaeubiger_id}\nEinzug durch: {firma}\n\n"
            "Bitte sorgen Sie für ausreichende Deckung auf dem Konto." + SIGNATUR)
    return senden(an, f"Ankündigung Lastschrift am {datum:%d.%m.%Y}", text)
