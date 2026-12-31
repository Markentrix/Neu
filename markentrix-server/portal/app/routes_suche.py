"""Globale Suche über Kunden, Leads, Belege, Aufgaben, eingegangene Mails und Notizen. Nur lesend, nur Admin."""
from fastapi import APIRouter, Depends, HTTPException

from . import aufgabenrecht
from .db import tx
from .security import darf_bereich, require_admin

router = APIRouter(prefix="/api/admin")
LIMIT = 8


def _muster(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


@router.get("/suche/alles")
def suche(q: str = "", user: dict = Depends(require_admin)):
    q = q.strip()
    if len(q) < 2:
        raise HTTPException(422, "Bitte mindestens 2 Zeichen eingeben.")
    if len(q) > 80:
        raise HTTPException(422, "Der Suchbegriff ist zu lang.")
    p = {"m": _muster(q), "n": LIMIT}
    with tx("admin") as cur:
        cur.execute("""SELECT id, kundennummer, firma, ansprechpartner, email, status FROM kunden
                       WHERE firma ILIKE %(m)s OR kundennummer ILIKE %(m)s OR email ILIKE %(m)s OR ansprechpartner ILIKE %(m)s OR telefon ILIKE %(m)s
                       ORDER BY firma LIMIT %(n)s""", p)
        kunden = cur.fetchall()
        cur.execute("""SELECT id, firma, ort, email, telefon, status FROM leads
                       WHERE firma ILIKE %(m)s OR email ILIKE %(m)s OR telefon ILIKE %(m)s OR ort ILIKE %(m)s ORDER BY erstellt_am DESC LIMIT %(n)s""", p)
        leads = cur.fetchall()
        cur.execute("""SELECT b.id, b.art, b.nummer, b.betreff, b.status, b.brutto_cent, k.firma, b.kunden_id FROM belege b LEFT JOIN kunden k ON k.id=b.kunden_id
                       WHERE b.nummer ILIKE %(m)s OR b.betreff ILIKE %(m)s ORDER BY b.erstellt_am DESC LIMIT %(n)s""", p)
        belege = cur.fetchall()
        sicht, sp = aufgabenrecht.sichtbar(user)
        cur.execute("SELECT a.id, a.titel, a.status, a.faellig_am, a.kunden_id FROM aufgaben a WHERE a.titel ILIKE %(m)s AND " + sicht + " ORDER BY a.erstellt_am DESC LIMIT %(n)s", {**p, **sp})
        aufgaben = cur.fetchall()
        cur.execute("""SELECT id, zeit, absender, betreff, kunden_id, lead_id FROM postfach_eingang
                       WHERE absender ILIKE %(m)s OR betreff ILIKE %(m)s OR vorschau ILIKE %(m)s ORDER BY zeit DESC LIMIT %(n)s""", p)
        mails = cur.fetchall()
        cur.execute("""SELECT x.id, x.lead_id, x.zeit, x.art, left(x.inhalt, 140) AS inhalt, l.firma FROM lead_aktivitaeten x JOIN leads l ON l.id=x.lead_id
                       WHERE x.inhalt ILIKE %(m)s ORDER BY x.zeit DESC LIMIT %(n)s""", p)
        notizen = cur.fetchall()
        cur.execute("""SELECT c.id, c.kunden_id, c.zeit, c.kanal, left(c.notiz, 140) AS notiz, k.firma FROM kunden_kontakte c JOIN kunden k ON k.id=c.kunden_id
                       WHERE c.notiz ILIKE %(m)s ORDER BY c.zeit DESC LIMIT %(n)s""", p)
        kontakte = cur.fetchall()
    # Nur Bereiche, die dieser Admin sehen darf (eingeschränkte Mitarbeiter bekommen keine fremden Fachdaten)
    ok = lambda b: darf_bereich(user, b)  # noqa: E731
    gruppen = {"kunden": kunden if ok("kunden") else [], "leads": leads if ok("leads") else [], "belege": belege if ok("finanzen") else [],
               "aufgaben": aufgaben, "mails": mails if ok("einstellungen") else [], "notizen": notizen if ok("leads") else [],
               "kontakte": kontakte if ok("kunden") else []}
    return {"q": q, "treffer": sum(len(v) for v in gruppen.values()), **gruppen}


@router.get("/postfach/uebersicht")
def eingang_uebersicht(user: dict = Depends(require_admin)):
    """Zahlen für die Startseite: neue Mails (3 Tage), ohne Zuordnung, Rückläufer (7 Tage)."""
    with tx("admin") as cur:
        cur.execute("""SELECT count(*) FILTER (WHERE art='eingang' AND zeit > now() - interval '3 days')::int AS neu,
                              count(*) FILTER (WHERE kunden_id IS NULL AND lead_id IS NULL)::int AS offen,
                              count(*) FILTER (WHERE art='rueckblaeufer' AND zeit > now() - interval '7 days')::int AS rueckblaeufer,
                              count(*)::int AS gesamt FROM postfach_eingang""")
        return cur.fetchone()
