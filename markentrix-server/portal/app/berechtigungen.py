"""Admin: Übersicht „Wer darf was“. Wird beim Aufruf aus den tatsächlich registrierten Schnittstellen gelesen (nicht von Hand gepflegt),
damit sie nie vom Code abweicht."""
from collections import Counter, defaultdict

from fastapi import APIRouter, Depends, Request
from fastapi.routing import APIRoute

from . import security
from .security import require_admin

router = APIRouter(prefix="/api/admin/berechtigungen")

SCHUTZ = {  # Name der Prüffunktion -> (Schlüssel, Beschreibung)
    "require_voll": ("admin_voll", "Admin mit vollem Zugriff (Mitarbeiter und Rechte)"),
    "require_admin": ("admin", "Admin (bei Mitarbeitern nach Bereich eingeschränkt)"),
    "require_inhaber": ("kunde_inhaber", "Kunde: nur Inhaber"),
    "require_inhaber_oder_buero": ("kunde_buero", "Kunde: Inhaber oder Büro"),
    "require_kunde": ("kunde", "Kunde (alle Rollen; Büro und Empfang je nach Bereich eingeschränkt)"),
    "require_vertrieb": ("vertrieb", "Vertriebler"),
    "current_user": ("angemeldet", "Angemeldet (jede Rolle, eigene Daten)"),
}
REIHE = ["admin_voll", "admin", "kunde_inhaber", "kunde_buero", "kunde", "vertrieb", "angemeldet", "oeffentlich"]


def _namen(dep) -> set:
    out = set()
    for d in dep.dependencies:
        if getattr(d.call, "__name__", "") in SCHUTZ:
            out.add(d.call.__name__)
        out |= _namen(d)
    return out


def _routen(app):
    """(Pfad, Methoden, Abhängigkeiten) aller Schnittstellen, auch aus eingebundenen Routern (neuere FastAPI-Versionen verpacken sie)."""
    for r in app.routes:
        if isinstance(r, APIRoute):
            yield r.path, r.methods, r.dependant
        elif hasattr(r, "effective_route_contexts"):
            for c in r.effective_route_contexts():
                if getattr(c, "dependant", None) is not None:
                    yield c.path, c.methods, c.dependant


def schutz_von(dependant) -> str:
    gefunden = _namen(dependant)
    for name in SCHUTZ:          # strengste Prüfung zuerst (Reihenfolge des Dictionaries)
        if name in gefunden:
            return SCHUTZ[name][0]
    return "oeffentlich"


@router.get("")
def uebersicht(request: Request, user: dict = Depends(require_admin)):
    zaehler = Counter()
    bereiche = defaultdict(Counter)
    offen = []
    for pfad, methoden, dep in _routen(request.app):
        if not pfad.startswith("/api/"):
            continue
        s = schutz_von(dep)
        zaehler[s] += 1
        if s in ("admin", "admin_voll"):
            bereiche[security.recht_fuer_pfad(pfad) or "immer"][pfad.split("/")[3] if len(pfad.split("/")) > 3 else ""] += 1
        if s == "oeffentlich":
            offen.append({"pfad": pfad, "methoden": sorted(m for m in methoden if m not in ("HEAD", "OPTIONS"))})
    beschr = {v[0]: v[1] for v in SCHUTZ.values()} | {"oeffentlich": "Ohne Anmeldung (Website-Bausteine, Funnel, Links aus Mails, Webhooks)"}
    return {
        "rollen": [{"schluessel": k, "beschreibung": beschr[k], "anzahl": zaehler.get(k, 0)} for k in REIHE],
        "bereiche": [{"schluessel": k, "name": n, "module": sorted(bereiche.get(k, {}))} for k, n in {**security.RECHTE, "immer": "Immer erlaubt (Übersicht, Suche, Aufgaben)"}.items()],
        "mitarbeiter_hinweis": "Mitarbeiter mit eingeschränkten Rechten sehen nur die Bereiche, die der Inhaber freigibt. Alle anderen Admin-Bereiche gelten als „Einstellungen & Protokoll“.",
        "oeffentlich": sorted(offen, key=lambda x: x["pfad"]),
        "kunde_rollen": {"inhaber": "alles im Kundenportal", "buero": sorted(security.BUERO_ERLAUBT), "empfang": sorted(security.EMPFANG_ERLAUBT)},
        "hinweis": "Aus den registrierten Schnittstellen gelesen. Gezählt werden Schnittstellen, nicht Seiten.",
    }
