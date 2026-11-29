"""Digitale Unterschrift per Link (einfache elektronische Signatur): Token, Einmalcode, Bild-Prüfung, Nachweis-Seite, Prüfsummen.
Kein Fremddienst. Der Nachweis besteht aus Prüfsumme des Dokuments, bestätigter E-Mail-Adresse (Einmalcode), Zeitpunkt, gekürzter IP und Gerät."""
import base64
import hashlib
import hmac
import io
import secrets
import struct
from datetime import datetime
from zoneinfo import ZoneInfo

from pypdf import PdfReader, PdfWriter
from reportlab.platypus import Image

from . import pdf as pdflib

GUELTIG_TAGE = 14
CODE_MINUTEN = 10
MAX_VERSUCHE = 5
MAX_BILD = 150_000
ART_TITEL = {"avv": "Vertrag zur Auftragsverarbeitung (AVV)", "handelsvertreter": "Handelsvertretervertrag"}


def sha(b: bytes | str) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def neues_token() -> tuple[str, str]:
    t = secrets.token_urlsafe(32)
    return t, sha(t)


def neuer_code() -> str:
    return f"{secrets.randbelow(10**6):06d}"


def code_hash(code: str, token_hash: str) -> str:
    return sha(token_hash + ":" + code.strip())


def code_stimmt(code: str, token_hash: str, gespeichert: str | None) -> bool:
    return bool(gespeichert) and hmac.compare_digest(code_hash(code, token_hash), gespeichert)


def bild_pruefen(daten_url: str | None) -> bytes | None:
    """Unterschrift als PNG (data-URL). Gibt None zurück, wenn keine mitgeschickt wurde; wirft ValueError bei ungültigen Daten."""
    if not daten_url:
        return None
    try:
        roh = base64.b64decode(daten_url.split(",")[-1], validate=True)
    except Exception as e:  # noqa: BLE001
        raise ValueError("Die Unterschrift konnte nicht gelesen werden.") from e
    if len(roh) > MAX_BILD:
        raise ValueError("Die Unterschrift ist zu groß.")
    if not roh.startswith(b"\x89PNG\r\n\x1a\n") or len(roh) < 33:
        raise ValueError("Die Unterschrift muss ein PNG-Bild sein.")
    breite, hoehe = struct.unpack(">II", roh[16:24])
    if not (50 <= breite <= 1600 and 20 <= hoehe <= 800):
        raise ValueError("Die Unterschrift hat eine ungültige Größe.")
    return roh


def maskiert(email: str) -> str:
    a, _, d = (email or "").partition("@")
    return (a[:2] + "***@" + d) if d else "***"


def lokal(z: datetime | None) -> str:
    return z.astimezone(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y, %H:%M Uhr") if z else "–"


def nachweis_pdf(dokument: bytes, s: dict, firma: dict, gegen_name: str | None = None, gegen_zeit: datetime | None = None) -> bytes:
    """Hängt dem Dokument die Signaturprotokoll-Seite an (mit Unterschriftsbild, falls vorhanden)."""
    titel = ART_TITEL[s["art"]]
    zeilen = [["Dokument", titel], ["Prüfsumme des Dokuments (SHA-256)", s["dokument_hash"]], ["Unterzeichner", f"{s['unterschrift_name']}, {s['unterschrift_ort']}"],
              ["E-Mail-Adresse", f"{s['empfaenger_email']} (per Einmalcode bestätigt am {lokal(s['code_geprueft_am'])})"], ["Link geöffnet", lokal(s["geoeffnet_am"])],
              ["Unterschrieben", lokal(s["unterschrieben_am"])], ["IP-Adresse (gekürzt)", s["ip"] or "–"], ["Gerät", s["geraet"] or "–"],
              ["Versendet", f"{lokal(s['gesendet_am'])} durch {s['gesendet_von'] or 'Markentrix'}"]]
    zeilen.append(["Gegenzeichnung Markentrix", f"{gegen_name}, {lokal(gegen_zeit)}" if gegen_name else "Markentrix hat den Vertrag mit dem Versand angeboten und damit seine Erklärung abgegeben."])
    inhalt = [pdflib.p("Signaturprotokoll", pdflib.H1), pdflib.Spacer(1, 6),
              pdflib.p(f"Das Dokument „{titel}“ wurde über einen persönlichen Link gelesen und mit einer einfachen elektronischen Signatur unterschrieben. Der Link ging an die unten genannte Adresse, deren Besitz mit einem Einmalcode bestätigt wurde."),
              pdflib.Spacer(1, 8), pdflib.tabelle(["Angabe", "Wert"], zeilen, breiten=[150, 330]), pdflib.Spacer(1, 10)]
    if s.get("unterschrift_bild"):
        inhalt += [pdflib.p("Handschriftliche Unterschrift (am Bildschirm gezeichnet):"), Image(io.BytesIO(s["unterschrift_bild"]), width=200, height=200 * struct.unpack(">II", s["unterschrift_bild"][16:24])[1] / struct.unpack(">II", s["unterschrift_bild"][16:24])[0])]
    inhalt += [pdflib.Spacer(1, 8), pdflib.p("Die Prüfsumme gehört zu dem Dokument, wie es verschickt wurde. Wird der Text nachträglich verändert, stimmt sie nicht mehr überein. Die Seiten davor sind unverändert der Vertragstext.", pdflib.KLEIN)]
    zusatz = PdfReader(io.BytesIO(pdflib.dokument("Signaturprotokoll", titel, inhalt, firma)))
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(dokument)))
    for seite in zusatz.pages:
        w.add_page(seite)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()
