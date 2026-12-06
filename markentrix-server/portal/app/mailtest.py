"""Mail-Qualitäts-Check vor dem Start: schickt dem Admin Beispiele der wichtigsten Vertriebsmails (Einladung, Willkommen, Closer-Zuteilung, Nachfassen, Gesprächserinnerung)
und prüft SPF, DKIM, DMARC der Absenderdomain. So sieht man Spam-Ordner, Absender, Anrede und Signatur, bevor echte Einladungen rausgehen."""
from datetime import date

from fastapi import APIRouter, Depends

from . import config, einstellungen, mailer, willkommen, zustellung
from .db import tx
from .security import audit, rate_limit, require_admin

router = APIRouter(prefix="/api/admin/mailtest")


def _beispiele(an: str) -> list[tuple[str, callable]]:
    link = config.BASE_URL + "/einladung?token=BEISPIEL"
    return [
        ("Einladung an Vertriebler", lambda: mailer.einladung(an, "Beispiel", link, "vertrieb", 7)),
        ("Willkommen nach der Anmeldung", lambda: mailer.senden(an, "Willkommen bei Markentrix: deine ersten Schritte", willkommen.mailtext("Beispiel"))),
        ("Closer-Zuteilung", lambda: mailer.senden(an, "Neuer Lead für dich: Beispiel GmbH", "Hallo Beispiel,\n\nDir wurde der Lead „Beispiel GmbH“ als Closer zugeteilt. Die Übergabe mit allen Infos und den Gesprächstermin findest du im Portal:\n"
                                                    + config.BASE_URL + "/vertrieb\n\nViele Grüße\nDein Markentrix-Team")),
        ("Nachfass-Erinnerung", lambda: mailer.vertrieb_nachfassen(an, "Beispiel Vertrieb", [{"firma": "Beispiel GmbH", "ort": "Celle", "wiedervorlage_am": date.today()}])),
        ("Gesprächserinnerung an einen Interessenten", lambda: mailer.gespraech_erinnerung(an, "Frau Beispiel", "morgen um 10:00 Uhr", config.BASE_URL + "/api/public/buchung/absagen?t=BEISPIEL", "Videocall (Beispiel)", 24)),
    ]


@router.post("/vertrieb")
def vertriebsmails(user: dict = Depends(require_admin)):
    rate_limit("mailtest:" + user["email"], 5, 600)
    if not mailer.konfiguriert():
        return {"ok": False, "fehler": "Der E-Mail-Versand ist noch nicht eingerichtet (Einstellungen → E-Mail-Versand).", "mails": [], "dns": None}
    ergebnis = []
    for titel, fn in _beispiele(user["email"]):
        try:
            ok, grund = fn()
        except Exception as e:  # noqa: BLE001
            ok, grund = False, str(e)[:200]
        ergebnis.append({"titel": titel, "ok": bool(ok), "fehler": "" if ok else str(grund)[:200]})
    with tx("admin") as cur:
        absender = (einstellungen.lesen(cur, "smtp") or {}).get("absender", "")
        audit(cur, user, "mailtest_vertrieb", None, {"ok": sum(1 for e in ergebnis if e["ok"]), "gesamt": len(ergebnis)})
    dns = None
    if "@" in absender:
        try:
            dns = zustellung.pruefen_domain(absender.rsplit("@", 1)[1])
        except Exception:  # noqa: BLE001
            dns = None
    return {"ok": all(e["ok"] for e in ergebnis), "an": user["email"], "absender": absender, "mails": ergebnis, "dns": dns}
