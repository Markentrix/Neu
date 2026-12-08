"""Admin: Datenpannen-Register (erfassen, Frist überwachen, Entwürfe, abschließen). Einträge werden nie gelöscht."""
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from . import datenpanne, push, rechtstexte
from .db import tx
from .security import audit, require_admin

router = APIRouter(prefix="/api/admin/datenpannen")


class PanneIn(BaseModel):
    bezeichnung: str = Field(min_length=3, max_length=200)
    beschreibung: str = Field(default="", max_length=4000)
    bekannt_seit: datetime
    rolle: str = Field(default="auftragsverarbeiter", pattern="^(auftragsverarbeiter|verantwortlicher)$")
    daten_arten: str = Field(default="", max_length=500)
    kunden_ids: list[str] = Field(default_factory=list, max_length=200)
    personen_ca: int | None = Field(default=None, ge=0, le=100_000_000)
    risiko: str | None = Field(default=None, pattern="^(gering|mittel|hoch)$")
    massnahmen: str = Field(default="", max_length=4000)


def _ausgabe(p: dict) -> dict:
    s = datenpanne.stand(p)
    return {**{k: p[k] for k in ("id", "bezeichnung", "beschreibung", "bekannt_seit", "rolle", "daten_arten", "kunden", "personen_ca", "risiko", "massnahmen", "behoerde_gemeldet_am",
                                 "kunden_informiert_am", "keine_meldung_begruendung", "abgeschlossen_am", "erstellt_am")},
            **s, "abgeschlossen": bool(p["abgeschlossen_am"]), "fehlt": datenpanne.fehlend_zum_abschluss(p), "rolle_name": datenpanne.ROLLE_NAME[p["rolle"]]}


def _kunden(cur, ids: list[str]) -> list[dict]:
    if not ids:
        return []
    try:
        ids = [str(UUID(i)) for i in ids]
    except ValueError:
        raise HTTPException(400, "Ein gewählter Kunde existiert nicht.")
    cur.execute("SELECT id::text AS id, firma FROM kunden WHERE id = ANY(%s::uuid[]) ORDER BY firma", (ids,))
    z = cur.fetchall()
    if len(z) != len(set(ids)):
        raise HTTPException(400, "Ein gewählter Kunde existiert nicht.")
    return z


def _laden(cur, pid: str) -> dict:
    try:
        cur.execute("SELECT * FROM datenpannen WHERE id=%s", (pid,))
    except Exception:  # noqa: BLE001
        raise HTTPException(404, "Eintrag nicht gefunden.")
    p = cur.fetchone()
    if not p:
        raise HTTPException(404, "Eintrag nicht gefunden.")
    return p


def _offen_pruefen(p: dict):
    if p["abgeschlossen_am"]:
        raise HTTPException(400, "Abgeschlossene Einträge bleiben unverändert (Nachweis nach Art. 33 Abs. 5 DSGVO).")


@router.get("")
def liste(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        cur.execute("SELECT * FROM datenpannen ORDER BY abgeschlossen_am IS NOT NULL, bekannt_seit DESC LIMIT 500")
        z = [_ausgabe(p) for p in cur.fetchall()]
        cur.execute("SELECT id::text AS id, firma FROM kunden WHERE status <> 'beendet' ORDER BY firma")
        kunden = cur.fetchall()
    return {"eintraege": z, "kunden": kunden, "fristen": datenpanne.FRIST_STUNDEN}


@router.post("")
def neu(d: PanneIn, user: dict = Depends(require_admin)):
    if d.bekannt_seit.astimezone(timezone.utc) > datetime.now(timezone.utc):
        raise HTTPException(400, "Der Zeitpunkt der Kenntnis liegt in der Zukunft.")
    with tx("admin") as cur:
        k = _kunden(cur, d.kunden_ids)
        import json
        cur.execute("""INSERT INTO datenpannen (bezeichnung, beschreibung, bekannt_seit, rolle, daten_arten, kunden, personen_ca, risiko, massnahmen, erstellt_von)
                       VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s) RETURNING id""",
                    (d.bezeichnung.strip(), d.beschreibung.strip(), d.bekannt_seit, d.rolle, d.daten_arten.strip(), json.dumps(k), d.personen_ca, d.risiko, d.massnahmen.strip(), user["id"]))
        pid = cur.fetchone()["id"]
        audit(cur, user, "datenpanne_erfasst", None, {"id": str(pid), "rolle": d.rolle})
        admins = push.admins(cur)
    push.senden(admins, "Datenpanne erfasst", d.bezeichnung.strip(), "/admin#datenpannen", tag="panne-neu-" + str(pid))
    return {"id": str(pid)}


@router.get("/{pid}")
def eins(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        p = _laden(cur, pid)
        f = rechtstexte.firma(cur)
    kunden = [{"id": k["id"], "firma": k["firma"], "text": datenpanne.entwurf_kunde(p, f, k)} for k in p["kunden"]]
    return {**_ausgabe(p), "entwurf_behoerde": datenpanne.entwurf_behoerde(p, f) if p["rolle"] == "verantwortlicher" else None,
            "entwuerfe_kunden": kunden or [{"id": None, "firma": "", "text": datenpanne.entwurf_kunde(p, f)}]}


@router.put("/{pid}")
def aendern(pid: str, d: PanneIn, user: dict = Depends(require_admin)):
    import json
    with tx("admin") as cur:
        p = _laden(cur, pid)
        _offen_pruefen(p)
        k = _kunden(cur, d.kunden_ids)
        cur.execute("""UPDATE datenpannen SET bezeichnung=%s, beschreibung=%s, bekannt_seit=%s, rolle=%s, daten_arten=%s, kunden=%s::jsonb, personen_ca=%s, risiko=%s, massnahmen=%s, geaendert_am=now()
                       WHERE id=%s""", (d.bezeichnung.strip(), d.beschreibung.strip(), d.bekannt_seit, d.rolle, d.daten_arten.strip(), json.dumps(k), d.personen_ca, d.risiko, d.massnahmen.strip(), pid))
        audit(cur, user, "datenpanne_geaendert", None, {"id": pid})
    return {"ok": True}


@router.post("/{pid}/behoerde-gemeldet")
def behoerde(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        p = _laden(cur, pid)
        _offen_pruefen(p)
        cur.execute("UPDATE datenpannen SET behoerde_gemeldet_am=coalesce(behoerde_gemeldet_am, now()), geaendert_am=now() WHERE id=%s", (pid,))
        audit(cur, user, "datenpanne_behoerde_gemeldet", None, {"id": pid})
    return {"ok": True}


@router.post("/{pid}/kunden-informiert")
def kunden_informiert(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        p = _laden(cur, pid)
        _offen_pruefen(p)
        cur.execute("UPDATE datenpannen SET kunden_informiert_am=coalesce(kunden_informiert_am, now()), geaendert_am=now() WHERE id=%s", (pid,))
        audit(cur, user, "datenpanne_kunden_informiert", None, {"id": pid})
    return {"ok": True}


class KeineMeldungIn(BaseModel):
    begruendung: str = Field(min_length=20, max_length=2000)


@router.post("/{pid}/keine-meldung")
def keine_meldung(pid: str, d: KeineMeldungIn, user: dict = Depends(require_admin)):
    """Begründete Entscheidung, nicht zu melden (z. B. voraussichtlich kein Risiko). Nur dokumentieren; die rechtliche Bewertung gehört zum Anwalt."""
    with tx("admin") as cur:
        p = _laden(cur, pid)
        _offen_pruefen(p)
        cur.execute("UPDATE datenpannen SET keine_meldung_begruendung=%s, geaendert_am=now() WHERE id=%s", (d.begruendung.strip(), pid))
        audit(cur, user, "datenpanne_keine_meldung", None, {"id": pid})
    return {"ok": True}


@router.post("/{pid}/abschliessen")
def abschliessen(pid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        p = _laden(cur, pid)
        _offen_pruefen(p)
        fehlt = datenpanne.fehlend_zum_abschluss(p)
        if fehlt:
            raise HTTPException(400, "Zum Abschließen fehlt noch: " + "; ".join(fehlt) + ".")
        cur.execute("UPDATE datenpannen SET abgeschlossen_am=now(), geaendert_am=now() WHERE id=%s", (pid,))
        audit(cur, user, "datenpanne_abgeschlossen", None, {"id": pid})
    return {"ok": True}
