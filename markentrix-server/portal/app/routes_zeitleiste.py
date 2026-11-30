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
UNION ALL SELECT w.erstellt_am, 'mail', CASE WHEN w.status='wartet' THEN 'Mail wartet auf deine Freigabe: ' ELSE 'Mail verworfen: ' END || w.betreff, 'an ' || w.an, 'automatisch' FROM mail_ausgang w WHERE w.status<>'gesendet' AND (w.kunden_id=%(id)s OR w.lead_id IN (SELECT id FROM leads WHERE kunden_id=%(id)s))
UNION ALL SELECT z.erstellt_am, 'zeit', z.minuten || ' Min. Arbeitszeit (' || z.art || ')', coalesce(z.taetigkeit,''), coalesce(z.von,'Team') FROM zeiteintraege z WHERE z.kunden_id=%(id)s"""


LEAD_SQL = """
SELECT m.zeit, 'mail' AS art, m.betreff AS titel, 'an ' || m.an || CASE WHEN m.uebersprungen THEN ' (zurückgehalten)' WHEN m.zurueck THEN ' (Rückläufer)' WHEN NOT m.ok THEN ' (fehlgeschlagen)' ELSE '' END AS detail, 'automatisch/Team' AS von
  FROM mail_verlauf m WHERE m.lead_id=%(id)s
UNION ALL SELECT p.zeit, 'mail', CASE WHEN p.art='rueckblaeufer' THEN 'Mail nicht zugestellt (Rückläufer)' ELSE 'Eingegangene Mail: ' || coalesce(p.betreff,'') END, left(coalesce(p.vorschau,''), 200), p.absender FROM postfach_eingang p WHERE p.lead_id=%(id)s
UNION ALL SELECT w.erstellt_am, 'mail', CASE WHEN w.status='wartet' THEN 'Mail wartet auf deine Freigabe: ' ELSE 'Mail verworfen: ' END || w.betreff, 'an ' || w.an, 'automatisch' FROM mail_ausgang w WHERE w.status<>'gesendet' AND w.lead_id=%(id)s
UNION ALL SELECT g.erstellt_am, 'termin', 'Beratungsgespräch gebucht für ' || to_char(g.start AT TIME ZONE 'Europe/Berlin', 'DD.MM.YYYY HH24:MI'), g.status, 'Lead' FROM gespraechstermine g WHERE g.lead_id=%(id)s
UNION ALL SELECT v.erstellt_am, 'termin', 'Terminvorschläge gesendet', v.status, coalesce(v.erstellt_von,'Team') FROM terminvorschlaege v WHERE v.lead_id=%(id)s
UNION ALL SELECT x.zeit, 'notiz', initcap(replace(x.art,'_',' ')), left(coalesce(x.inhalt,''), 200), coalesce(x.von,'') FROM lead_aktivitaeten x WHERE x.lead_id=%(id)s"""


def _lesen(cur, sql: str, oid: str, art: str | None, limit: int) -> list[dict]:
    cur.execute(f"SELECT * FROM ({sql}) z WHERE z.zeit IS NOT NULL AND (%(art)s::text IS NULL OR z.art = %(art)s) ORDER BY z.zeit DESC LIMIT %(n)s", {"id": oid, "art": art, "n": limit})
    out = []
    for r in cur.fetchall():
        if r["art"] == "aktion":
            r["titel"] = AUDIT_TEXT.get(r["titel"], r["titel"].replace("_", " ").capitalize())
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
