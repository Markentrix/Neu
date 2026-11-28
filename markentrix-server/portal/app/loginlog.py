"""Login-Protokoll: wer hat sich wann angemeldet, auch Fehlversuche. IP gekürzt, Gerät nur grob, 180 Tage Aufbewahrung."""
import logging
import re

from .db import tx

log = logging.getLogger("loginlog")
TAGE = 180


def ip_kurz(ip: str) -> str:
    """Datensparsam: IPv4 ohne letztes Byte, IPv6 nur die ersten 48 Bit."""
    ip = (ip or "").strip()
    if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", ip):
        return ip.rsplit(".", 1)[0] + ".0"
    if ":" in ip:
        teile = ip.split(":")[:3]
        return ":".join(teile) + "::"
    return ip[:40]


def geraet(ua: str) -> str:
    ua = ua or ""
    browser = next((n for k, n in (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"), ("Safari/", "Safari")) if k in ua), "Browser")
    system = next((n for k, n in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"), ("Mac OS X", "Mac"), ("Linux", "Linux")) if k in ua), "unbekannt")
    return f"{browser} auf {system}"


def notieren(benutzer_id, kunden_id, ok: bool, art: str, ip: str, user_agent: str, grund: str = "") -> None:
    """Wirft nie. Ohne bekannten Benutzer (falsche E-Mail) wird nichts gespeichert, damit keine fremden Adressen im Protokoll landen."""
    if not benutzer_id:
        return
    try:
        with tx("system") as cur:
            cur.execute("INSERT INTO login_protokoll (benutzer_id, kunden_id, ok, art, grund, ip, geraet) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        (benutzer_id, kunden_id, ok, art, grund or None, ip_kurz(ip), geraet(user_agent)[:60]))
    except Exception:  # noqa: BLE001
        log.debug("Login-Protokoll nicht geschrieben", exc_info=True)


def lesen(cur, benutzer_id=None, kunden_id=None, limit: int = 60) -> dict:
    """Nach Benutzer oder für alle Zugänge eines Kunden. Zählt Fehlversuche der letzten 7 Tage mit."""
    bed, p = ("l.benutzer_id = %s", (benutzer_id,)) if benutzer_id else ("l.kunden_id = %s", (kunden_id,))
    cur.execute(f"""SELECT l.zeit, l.ok, l.art, l.grund, l.ip, l.geraet, b.email, b.name FROM login_protokoll l JOIN benutzer b ON b.id = l.benutzer_id
                    WHERE {bed} ORDER BY l.zeit DESC LIMIT %s""", (*p, limit))
    eintraege = cur.fetchall()
    cur.execute(f"SELECT count(*) FILTER (WHERE NOT ok) AS fehler, count(*) FILTER (WHERE ok) AS erfolge FROM login_protokoll l WHERE {bed} AND zeit > now() - interval '7 days'", p)
    z = cur.fetchone()
    return {"eintraege": eintraege, "fehler_7_tage": z["fehler"], "erfolge_7_tage": z["erfolge"]}


def aufraeumen(cur) -> int:
    cur.execute("DELETE FROM login_protokoll WHERE zeit < now() - make_interval(days => %s)", (TAGE,))
    return cur.rowcount
