"""Doppelte Leads erkennen und zusammenführen: Verlauf, Angebote, Termine und Checks wandern zum Lead, den man behält; leere Felder werden ergänzt."""
import re

from fastapi import APIRouter, Depends, HTTPException
from psycopg import Rollback, errors, sql
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from . import leadschritt, sperre
from .db import tx
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin")

FELDER = ("ansprechpartner", "email", "telefon", "website", "branche", "plz", "ort", "gruppe", "notiz")


def _ziffern(t) -> str:
    return re.sub(r"\D", "", str(t or ""))


@router.get("/leads/{lid}/dubletten")
def dubletten(lid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        try:
            cur.execute("SELECT id, firma, email, telefon, plz, kunden_id FROM leads WHERE id=%s", (lid,))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Lead nicht gefunden.")
        l = cur.fetchone()
        if not l:
            raise HTTPException(404, "Lead nicht gefunden.")
        m, t, f = sperre.mail(l["email"]), sperre.telefon(l["telefon"]), (l["firma"] or "").strip().lower()
        cur.execute("""SELECT x.id, x.firma, x.ansprechpartner, x.email, x.telefon, x.ort, x.status, x.erstellt_am, x.kunden_id,
                              (SELECT count(*) FROM lead_aktivitaeten a WHERE a.lead_id = x.id) AS eintraege,
                              (%(m)s::text IS NOT NULL AND lower(x.email) = %(m)s) AS gleiche_mail,
                              (%(t)s::text IS NOT NULL AND regexp_replace(coalesce(x.telefon,''),'[^0-9]','','g') <> '' AND
                               CASE WHEN regexp_replace(x.telefon,'[^0-9]','','g') LIKE '00%%' THEN substr(regexp_replace(x.telefon,'[^0-9]','','g'),3)
                                    WHEN regexp_replace(x.telefon,'[^0-9]','','g') LIKE '0%%' THEN '49' || substr(regexp_replace(x.telefon,'[^0-9]','','g'),2)
                                    ELSE regexp_replace(x.telefon,'[^0-9]','','g') END = %(t)s) AS gleiche_nummer,
                              (%(f)s <> '' AND lower(x.firma) = %(f)s AND coalesce(x.plz,'') = coalesce(%(plz)s,'')) AS gleiche_firma
                       FROM leads x WHERE x.id <> %(id)s AND x.kunden_id IS NULL
                         AND ((%(m)s::text IS NOT NULL AND lower(x.email) = %(m)s)
                           OR (%(t)s::text IS NOT NULL AND regexp_replace(coalesce(x.telefon,''),'[^0-9]','','g') <> '' AND
                               CASE WHEN regexp_replace(x.telefon,'[^0-9]','','g') LIKE '00%%' THEN substr(regexp_replace(x.telefon,'[^0-9]','','g'),3)
                                    WHEN regexp_replace(x.telefon,'[^0-9]','','g') LIKE '0%%' THEN '49' || substr(regexp_replace(x.telefon,'[^0-9]','','g'),2)
                                    ELSE regexp_replace(x.telefon,'[^0-9]','','g') END = %(t)s)
                           OR (%(f)s <> '' AND lower(x.firma) = %(f)s AND coalesce(x.plz,'') = coalesce(%(plz)s,'')))
                       ORDER BY x.erstellt_am LIMIT 10""", {"m": m, "t": t, "f": f, "plz": l["plz"], "id": lid})
        return cur.fetchall()


class MergeIn(BaseModel):
    mit: str
    konflikte_bestaetigt: bool = False      # N10: nötig, wenn Daten des zweiten Leads nicht übernommen werden können (sie werden vollständig archiviert)


def _bogen_pruefen(cur, behalten: str, doppelt: str) -> dict:
    """Gesprächsbogen beider Leads vergleichen: (a) neue Antworten, (b) abweichende, die nicht übernommen werden. Schreibt noch nichts."""
    cur.execute("SELECT antworten FROM lead_gespraechsbogen WHERE lead_id=%s", (behalten,))
    a = (cur.fetchone() or {}).get("antworten") or {}
    cur.execute("SELECT antworten FROM lead_gespraechsbogen WHERE lead_id=%s", (doppelt,))
    b = (cur.fetchone() or {}).get("antworten") or {}
    leer = lambda v: v in (None, "", [], {})   # noqa: E731
    neu, abweichend = dict(a), {}
    for k, v in b.items():
        if leer(a.get(k)):
            if not leer(v):
                neu[k] = v
        elif not leer(v) and v != a.get(k):
            abweichend[k] = {"behalten": a.get(k), "doppelt": v}
    return {"behalten": a, "doppelt": b, "neu": neu, "abweichend": abweichend}


def _umhaengen(cur, lid: str, mit: str) -> tuple[dict, dict, dict | None]:
    """Hängt alle Verweise auf den doppelten Lead um. Rückgabe: (umgehaengt je Tabelle, konflikte je Tabelle = ALLE nicht übernommenen Zeilen vollständig, Bogenvergleich oder None)."""
    cur.execute("""SELECT c.conrelid::regclass::text AS tabelle, a.attname AS spalte FROM pg_constraint c
                   JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
                   WHERE c.contype = 'f' AND c.confrelid = 'leads'::regclass AND array_length(c.conkey, 1) = 1""")
    umgehaengt, konflikte, bogen = {}, {}, None
    for r in cur.fetchall():
        tabelle, spalte = r["tabelle"].split(".")[-1].strip('"'), r["spalte"]
        try:
            with cur.connection.transaction():
                cur.execute(sql.SQL("UPDATE {} SET {} = %s WHERE {} = %s").format(sql.Identifier(tabelle), sql.Identifier(spalte), sql.Identifier(spalte)), (lid, mit))
                umgehaengt[tabelle] = cur.rowcount
        except (errors.UniqueViolation, errors.NotNullViolation):
            umgehaengt[tabelle] = 0
            # F19/N10: Eins-zu-eins-Tabellen verschwinden sonst mit dem gelöschten Lead – Inhalt vollständig sichern statt still zu verlieren
            if tabelle == "lead_gespraechsbogen":
                bogen = _bogen_pruefen(cur, lid, mit)
            else:
                cur.execute(sql.SQL("SELECT coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) AS j FROM (SELECT * FROM {} WHERE {} = %s) t").format(sql.Identifier(tabelle), sql.Identifier(spalte)), (mit,))
                rest = cur.fetchone()["j"]
                if rest:
                    konflikte[tabelle] = rest
    return umgehaengt, konflikte, bogen


def _zusammenfuehren(cur, lid: str, mit: str, user: dict, bestaetigt: bool, nur_vorschau: bool) -> dict:
    cur.execute("SELECT * FROM leads WHERE id = ANY(%s::uuid[]) FOR UPDATE", ([lid, mit],))
    zeilen = {str(r["id"]): r for r in cur.fetchall()}
    if lid not in zeilen or mit not in zeilen:
        raise HTTPException(404, "Lead nicht gefunden.")
    a, b = zeilen[lid], zeilen[mit]
    if a["kunden_id"] or b["kunden_id"]:
        raise HTTPException(409, "Ein Lead, der schon Kunde ist, lässt sich nicht zusammenführen.")
    if b["status"] in ("gesperrt",) and a["status"] not in ("gesperrt",):
        raise HTTPException(409, "Der zweite Lead steht auf der Sperrliste. Bitte den gesperrten Lead behalten.")
    umgehaengt, konflikte, bogen = _umhaengen(cur, lid, mit)
    abweichend = (bogen or {}).get("abweichend") or {}
    neu = {k: b[k] for k in FELDER if not (a.get(k) or "").strip() and (b.get(k) or "").strip()}
    abw_felder = {k: {"behalten": a.get(k), "doppelt": b.get(k)} for k in FELDER if (a.get(k) or "").strip() and (b.get(k) or "").strip() and str(a.get(k)).strip() != str(b.get(k)).strip()}
    vorschau = {"umgehaengt": {k: v for k, v in umgehaengt.items() if v}, "ergaenzt": sorted(neu), "felder_abweichend": abw_felder,
                "konflikte": {t: len(z) for t, z in konflikte.items()}, "konflikte_zeilen": konflikte, "bogen_abweichend": abweichend,
                "braucht_bestaetigung": bool(konflikte or abweichend or abw_felder)}
    if nur_vorschau:
        return vorschau
    if vorschau["braucht_bestaetigung"] and not bestaetigt:
        raise HTTPException(409, {"fehler": "konflikte", "meldung": "Beim Zusammenführen bleiben Daten des zweiten Leads zurück (sie werden vollständig archiviert). Bitte zuerst die Vorschau prüfen und bestätigen.", "vorschau": vorschau})
    if bogen and bogen["neu"] != bogen["behalten"]:
        cur.execute("UPDATE lead_gespraechsbogen SET antworten=%s, geaendert_am=now(), geaendert_von=%s WHERE lead_id=%s", (Jsonb(bogen["neu"]), user["email"], lid))
    if neu:
        cur.execute(sql.SQL("UPDATE leads SET {} WHERE id = %s").format(sql.SQL(", ").join(sql.SQL("{} = %s").format(sql.Identifier(k)) for k in neu)), (*neu.values(), lid))
    if not a["vertriebspartner_id"] and b["vertriebspartner_id"]:
        cur.execute("UPDATE leads SET vertriebspartner_id=%s WHERE id=%s", (b["vertriebspartner_id"], lid))
    cur.execute("""UPDATE leads SET wiedervorlage_am = (SELECT min(w) FROM (VALUES (%s::date), (%s::date)) t(w) WHERE w IS NOT NULL),
                          letzter_kontakt_am = greatest(letzter_kontakt_am, %s) WHERE id = %s""", (a["wiedervorlage_am"], b["wiedervorlage_am"], b["letzter_kontakt_am"], lid))
    cur.execute("SELECT to_jsonb(l) AS j FROM leads l WHERE id=%s", (mit,))
    geloescht = cur.fetchone()["j"]
    cur.execute("""INSERT INTO lead_merge_archiv (behalten_id, geloescht_id, geloescht_lead, konflikte, bogen, umgehaengt, bestaetigt_konflikte, erstellt_von)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                (lid, mit, Jsonb(geloescht), Jsonb(konflikte), Jsonb(bogen) if bogen else None, Jsonb(vorschau["umgehaengt"]), bool(vorschau["braucht_bestaetigung"]), user["email"]))
    arch = cur.fetchone()["id"]
    hinweis = f"Zusammengeführt mit doppeltem Lead „{b['firma']}“ (Verlauf und Angebote übernommen)."
    if konflikte or abweichend or abw_felder:
        hinweis += " Nicht übernommen und vollständig archiviert (Archiv " + str(arch)[:8] + "): " + ", ".join(
            [f"{len(z)} Zeile(n) in {t}" for t, z in konflikte.items()] + ([f"{len(abweichend)} abweichende Gesprächsbogen-Antwort(en)"] if abweichend else []) + ([f"abweichende Felder: {', '.join(abw_felder)}"] if abw_felder else [])) + "."
    cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,%s)", (lid, hinweis, user["email"]))
    if abweichend:
        cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von) VALUES (%s,'notiz',%s,%s)",
                    (lid, "Gesprächsbogen des zusammengeführten Leads, abweichende Antworten (nicht übernommen, vollständig im Archiv): " + "; ".join(f"{k}: {v['doppelt']}" for k, v in abweichend.items()), user["email"]))
    cur.execute("DELETE FROM leads WHERE id = %s", (mit,))
    audit(cur, user, "lead_zusammengefuehrt", None, {"behalten": lid, "geloescht": mit, "firma": b["firma"], "umgehaengt": vorschau["umgehaengt"], "archiv": str(arch),
                                                    "konflikt_tabellen": {t: len(z) for t, z in konflikte.items()}})
    return {"ok": True, "ergaenzt": sorted(neu), "umgehaengt": vorschau["umgehaengt"], "archiv": str(arch), "nicht_uebernommen": vorschau["konflikte"], "bogen_abweichend": len(abweichend)}


@router.get("/leads/{lid}/zusammenfuehren-vorschau")
def zusammenfuehren_vorschau(lid: str, mit: str, user: dict = Depends(require_admin)):
    """Zeigt vor der Bestätigung, was übernommen wird und was zurückbleibt. Es wird nichts geändert (die Prüfung läuft in einer zurückgerollten Transaktion)."""
    if lid == mit:
        raise HTTPException(400, "Ein Lead lässt sich nicht mit sich selbst zusammenführen.")
    erg = {}
    with tx("admin") as cur:
        try:
            with cur.connection.transaction():
                erg = _zusammenfuehren(cur, lid, mit, user, True, True)
                raise Rollback()
        except Rollback:
            pass
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Lead nicht gefunden.")
    return erg


@router.get("/leads/{lid}/zusammenfuehrungen")
def zusammenfuehrungen(lid: str, user: dict = Depends(require_admin)):
    """Archiv früherer Zusammenführungen dieses Leads (vollständig, mit allen nicht übernommenen Daten)."""
    with tx("admin") as cur:
        try:
            cur.execute("SELECT id, geloescht_id, geloescht_lead, konflikte, bogen, umgehaengt, erstellt_von, erstellt_am FROM lead_merge_archiv WHERE behalten_id=%s ORDER BY erstellt_am DESC", (lid,))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Lead nicht gefunden.")
        return cur.fetchall()


@router.post("/leads/{lid}/zusammenfuehren")
def zusammenfuehren(lid: str, d: MergeIn, user: dict = Depends(require_admin)):
    """Der Lead in der Adresse bleibt, der Lead `mit` wird eingearbeitet und gelöscht. Was nicht übernommen werden kann, wird vollständig archiviert und vorher zur Bestätigung gezeigt."""
    if lid == d.mit:
        raise HTTPException(400, "Ein Lead lässt sich nicht mit sich selbst zusammenführen.")
    with tx("admin") as cur:
        try:
            return _zusammenfuehren(cur, lid, d.mit, user, d.konflikte_bestaetigt, False)
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Lead nicht gefunden.")


@router.get("/leads/{lid}/naechster-schritt")
def naechster_schritt(lid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        try:
            cur.execute("SELECT * FROM leads WHERE id=%s", (lid,))
        except errors.InvalidTextRepresentation:
            raise HTTPException(404, "Lead nicht gefunden.")
        l = cur.fetchone()
        if not l:
            raise HTTPException(404, "Lead nicht gefunden.")
        return {"schritt": leadschritt.berechnen(cur, l)}
