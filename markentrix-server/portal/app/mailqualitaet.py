"""Mail-Qualität: Abmelde-Header (RFC 8058) für Werbe- und Nachfass-Mails und eine Inhaltsprüfung gegen typische Spam-Merkmale.
Die Prüfung ist eine Orientierung, kein Spamfilter: Sie nennt, woran große Anbieter (Gmail, GMX, Outlook) sich stören."""
import re
from urllib.parse import urlparse

from . import config

KURZLINKS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd", "buff.ly", "cutt.ly", "rebrand.ly", "t.ly", "shorturl.at", "lnkd.in", "bit.do"}
SPAMWORTE = ["gratis", "kostenlos!", "garantiert", "gewinn", "jetzt kaufen", "nur heute", "letzte chance", "100 % ", "100% ", "risikofrei", "dringend", "verdienen sie", "klicken sie hier", "geld verdienen", "sofort handeln"]
_ABM = re.compile(r"https?://[^\s<>\"']+/api/public/abmelden\?t=[A-Za-z0-9_-]{10,100}")
_URL = re.compile(r"https?://[^\s<>\"')]+")


def abmelde_url(text: str) -> str | None:
    """Der Abmeldelink einer Lead-Mail (steht schon im Text), für die Kopfzeilen List-Unsubscribe."""
    m = _ABM.search(text or "")
    return m.group(0) if m else None


def kopfzeilen(text: str) -> dict:
    """List-Unsubscribe mit One-Click (RFC 8058); leer, wenn die Mail keinen Abmeldelink hat."""
    u = abmelde_url(text)
    if not u or not (u.startswith("https://") or _host(u) in ("localhost", "127.0.0.1")):   # One-Click verlangt https; http nur lokal (Tests)
        return {}
    return {"List-Unsubscribe": f"<{u}>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}


def _host(u: str) -> str:
    return (urlparse(u).hostname or "").lower().removeprefix("www.")


def pruefen(betreff: str, text: str, werbung: bool = True, anhang: bool = False, erstmail: bool = False) -> list[dict]:
    """Liste {stufe: 'hoch'|'mittel'|'info', text}. Leer = nichts Auffälliges."""
    out = []
    eigene = _host(config.BASE_URL)
    eigen = lambda host: host in (eigene, "markentrix.de") or host.endswith((".markentrix.de", "." + eigene))
    links = [u.rstrip(".,;") for u in _URL.findall(text or "")]
    kurz = [u for u in links if _host(u) in KURZLINKS]
    if kurz:
        out.append({"stufe": "hoch", "text": "Link-Verkürzer (" + _host(kurz[0]) + ") sind ein starkes Spam-Signal. Bitte den vollen Link verwenden."})
    fremd = sorted({_host(u) for u in links if _host(u) and not eigen(_host(u))})
    if fremd:
        out.append({"stufe": "mittel" if len(fremd) > 1 or erstmail else "info", "text": "Links auf andere Domains (" + ", ".join(fremd[:3]) + "). In Erstmails besser nur Links auf markentrix.de."})
    if len(links) > 3:
        out.append({"stufe": "mittel", "text": f"{len(links)} Links. Wenige (höchstens 2 bis 3) wirken persönlicher."})
    if anhang and erstmail:
        out.append({"stufe": "hoch", "text": "Anhang in einer Erstmail. Besser erst verlinken oder nach einer Antwort schicken."})
    if betreff and betreff.upper() == betreff and len(re.findall(r"[A-ZÄÖÜ]", betreff)) > 6:
        out.append({"stufe": "mittel", "text": "Betreff nur in Großbuchstaben."})
    if len(betreff or "") > 70:
        out.append({"stufe": "info", "text": "Betreff länger als 70 Zeichen, er wird am Handy abgeschnitten."})
    if re.search(r"[!?]{2,}|€{2,}|\$", (betreff or "") + " " + (text or "")):
        out.append({"stufe": "mittel", "text": "Mehrfache Ausrufe-/Fragezeichen oder Währungszeichen wirken wie Werbung."})
    gefunden = [w.strip() for w in SPAMWORTE if w in ((betreff or "") + " " + (text or "")).lower()]
    if gefunden:
        out.append({"stufe": "mittel", "text": "Typische Werbewörter: " + ", ".join(gefunden[:5]) + "."})
    if werbung and not abmelde_url(text):
        out.append({"stufe": "hoch", "text": "Kein Abmeldelink. Werbe- und Nachfass-Mails brauchen ihn (und die technische Abmelde-Kopfzeile, die dann automatisch gesetzt wird)."})
    if len(text or "") > 2500:
        out.append({"stufe": "info", "text": "Sehr langer Text. Kurze Mails (unter 150 Wörtern) landen seltener im Spam."})
    return out
