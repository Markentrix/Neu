"""Galerie für Kunden-Websites (Fotos und Videos).

 - öffentlich (über die Domain der Website): GET /api/galerie liefert die Liste, /api/galerie/medien/<id>.<webp|mp4|webm> und -vorschau.webp die Dateien
 - /api/kunde/galerie: der Inhaber lädt hoch, ordnet, beschriftet, schaltet ein oder aus und löscht
Der Browser bereitet vor: Fotos werden verkleinert und als WebP gespeichert (mit Miniatur), bei Videos entsteht das Standbild. Videos müssen MP4 oder WebM sein."""
import hashlib
import json
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from . import fotos, shop
from .db import tx
from .routes_siteapi import _lade
from .security import client_ip, rate_limit, require_inhaber, require_modul

public = APIRouter(prefix="/siteapi/api", include_in_schema=False)
kunde = APIRouter(prefix="/api/kunde/galerie")

FOTO_MAX = 800 * 1024
MINI_MAX = 150 * 1024
VIDEO_MAX = 50 * 1024 * 1024
SPEICHER_MAX = 1024 * 1024 * 1024
EINTRAEGE_MAX = 200
STUECK = 4 * 1024 * 1024           # größte Antwort auf eine Range-Anfrage


VORLAGEN = {
    "allgemein": ("Allgemein", ["Unsere Arbeit", "Team & Betrieb", "Veranstaltungen"]),
    "handwerk": ("Handwerk, Werkstatt, Aufbereitung", ["Vorher & Nachher", "Unsere Arbeiten", "Werkstatt & Team"]),
    "pferde": ("Pferde, Reiten, Stall", ["Pferde & Ponys", "Reitunterricht", "Turniere & Events", "Anlage & Stall", "Kundenfotos"]),
    "tiere": ("Tiere, Zucht", ["Aktuelle Würfe", "Unsere Tiere", "Rückblick"]),
    "beauty": ("Beauty, Friseur, Tattoo", ["Arbeiten", "Studio", "Team"]),
    "gastro": ("Gastronomie, Laden", ["Speisen & Getränke", "Räumlichkeiten", "Events"]),
}


def _album_sichern(cur, kid, name: str):
    """Legt das Album an, wenn es noch fehlt (ans Ende der Liste)."""
    if not name:
        return
    cur.execute("""INSERT INTO galerie_alben (kunden_id, name, sort)
                   SELECT %s, %s, coalesce(max(sort),0) + 10 FROM galerie_alben ON CONFLICT (kunden_id, name) DO NOTHING""", (kid, name))


def _uuid(v: str) -> str:
    try:
        return str(uuid.UUID(str(v)))
    except ValueError:
        raise HTTPException(404, "Nicht gefunden.")


def _t(v, n: int) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(v if v is not None else "")).strip()[:n]


def _gate(cur, user):
    require_modul(cur, user, "galerie")


def _aktiv(cur, kid) -> dict | None:
    cur.execute("SELECT 1 FROM kunden_module WHERE kunden_id=%s AND modul_code='galerie' AND aktiv", (kid,))
    if not cur.fetchone():
        return None
    cur.execute("SELECT * FROM galerie_einstellungen WHERE kunden_id=%s AND aktiv", (kid,))
    return cur.fetchone()


def _nein() -> JSONResponse:
    return JSONResponse({"ok": False}, status_code=404, headers={"Cache-Control": "no-store"})


def _endung(mime: str) -> str:
    return {"image/webp": "webp", "video/mp4": "mp4", "video/webm": "webm"}[mime]


# =============================================================== öffentlich
@public.get("/galerie")
def liste(request: Request):
    rate_limit("api-galerie:" + client_ip(request), 120, 60)
    z = _lade(request)
    with tx("system") as cur:
        e = _aktiv(cur, z["kunden_id"])
        if not e:
            return _nein()
        cur.execute("""SELECT id, art, mime, titel, beschreibung, album, w, h, dauer_s, (poster IS NOT NULL) AS hat_poster, geaendert_am
                       FROM galerie_eintraege WHERE kunden_id=%s AND aktiv ORDER BY sort, erstellt_am""", (z["kunden_id"],))
        zeilen = cur.fetchall()
    eintraege = []
    for r in zeilen:
        i = str(r["id"])
        d = {"id": i, "art": r["art"], "titel": r["titel"], "beschreibung": r["beschreibung"], "album": r["album"], "w": r["w"], "h": r["h"],
             "url": f"/api/galerie/medien/{i}.{_endung(r['mime'])}", "vorschau": f"/api/galerie/medien/{i}-vorschau.webp" if r["hat_poster"] else None}
        if r["art"] == "video":
            d["dauer"] = r["dauer_s"]
            d["typ"] = r["mime"]
        eintraege.append(d)
    belegt = {d["album"] for d in eintraege if d["album"]}
    with tx("system") as cur:
        cur.execute("SELECT name FROM galerie_alben WHERE kunden_id=%s ORDER BY sort, erstellt_am", (z["kunden_id"],))
        alben = [r["name"] for r in cur.fetchall() if r["name"] in belegt]
    alben += sorted(belegt - set(alben))
    stand = max([e["geaendert_am"]] + [r["geaendert_am"] for r in zeilen])
    body = json.dumps({"stand": stand.isoformat(), "titel": e["titel"], "intro": e["intro"], "alben": alben, "eintraege": eintraege},
                      ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    etag = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
    kopf = {"Cache-Control": "public, max-age=300", "ETag": etag}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=kopf)
    return Response(body, media_type="application/json", headers=kopf)


def _bereich(kopf: str | None, gesamt: int) -> tuple[int, int] | None:
    """Liest „bytes=a-b“. None bei fehlender oder unlesbarer Angabe, (-1, -1) bei unerfüllbarer."""
    if not kopf:
        return None
    m = re.match(r"^bytes=(\d*)-(\d*)$", kopf.strip())
    if not m or (m.group(1) == "" and m.group(2) == ""):
        return None
    if m.group(1) == "":
        n = int(m.group(2))
        if n == 0:
            return (-1, -1)
        a, b = max(gesamt - n, 0), gesamt - 1
    else:
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else gesamt - 1
    if a >= gesamt or b < a:
        return (-1, -1)
    return a, min(b, gesamt - 1, a + STUECK - 1)


@public.get("/galerie/medien/{datei}")
def medium(datei: str, request: Request):
    rate_limit("api-galerie-medien:" + client_ip(request), 900, 60)
    m = re.match(r"^([0-9a-f-]{36})(-vorschau)?\.(webp|mp4|webm)$", datei)
    if not m:
        raise HTTPException(404, "Nicht gefunden.")
    z = _lade(request)
    iid, vorschau, endung = m.group(1), bool(m.group(2)), m.group(3)
    with tx("system") as cur:
        if not _aktiv(cur, z["kunden_id"]):
            raise HTTPException(404, "Nicht gefunden.")
        cur.execute("SELECT mime, groesse, poster_groesse, (poster IS NOT NULL) AS hat FROM galerie_eintraege WHERE id=%s AND kunden_id=%s AND aktiv", (iid, z["kunden_id"]))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Nicht gefunden.")
        kopf = {"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff", "Accept-Ranges": "bytes"}
        if vorschau:
            if endung != "webp" or not r["hat"]:
                raise HTTPException(404, "Nicht gefunden.")
            cur.execute("SELECT poster FROM galerie_eintraege WHERE id=%s", (iid,))
            return Response(bytes(cur.fetchone()["poster"]), media_type="image/webp", headers=kopf)
        if _endung(r["mime"]) != endung:
            raise HTTPException(404, "Nicht gefunden.")
        gesamt = r["groesse"]
        if r["mime"] == "image/webp":
            cur.execute("SELECT daten FROM galerie_eintraege WHERE id=%s", (iid,))
            return Response(bytes(cur.fetchone()["daten"]), media_type=r["mime"], headers=kopf)
        b = _bereich(request.headers.get("range"), gesamt)
        if b == (-1, -1):
            return Response(status_code=416, headers={**kopf, "Content-Range": f"bytes */{gesamt}"})
        if b is None:
            a, e = 0, gesamt - 1
        else:
            a, e = b
        cur.execute("SELECT substring(daten from %s for %s) AS s FROM galerie_eintraege WHERE id=%s", (a + 1, e - a + 1, iid))
        teil = bytes(cur.fetchone()["s"])
    if b is None:
        return Response(teil, media_type=r["mime"], headers=kopf)
    return Response(teil, status_code=206, media_type=r["mime"], headers={**kopf, "Content-Range": f"bytes {a}-{e}/{gesamt}"})


# =============================================================== Kundenportal
class EinstIn(BaseModel):
    aktiv: bool = False
    titel: str = Field(default="Galerie", max_length=80)
    intro: str = Field(default="", max_length=500)


class EintragIn(BaseModel):
    titel: str = Field(default="", max_length=120)
    beschreibung: str = Field(default="", max_length=300)
    album: str = Field(default="", max_length=60)
    aktiv: bool = True


class ReihenfolgeIn(BaseModel):
    ids: list[str] = Field(max_length=500)


def _eintrag_json(r: dict) -> dict:
    return {"id": str(r["id"]), "art": r["art"], "titel": r["titel"], "beschreibung": r["beschreibung"], "album": r["album"], "aktiv": r["aktiv"], "sort": r["sort"],
            "w": r["w"], "h": r["h"], "groesse": r["groesse"], "dauer": r["dauer_s"], "vorschau": bool(r["hat_poster"]), "erstellt": r["erstellt_am"].isoformat()}


@kunde.get("")
def uebersicht(user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("SELECT * FROM galerie_einstellungen WHERE kunden_id=%s", (kid,))
        e = cur.fetchone() or {"aktiv": False, "titel": "Galerie", "intro": ""}
        cur.execute("""SELECT id, art, titel, beschreibung, album, aktiv, sort, w, h, groesse, dauer_s, (poster IS NOT NULL) AS hat_poster, erstellt_am
                       FROM galerie_eintraege ORDER BY sort, erstellt_am""")
        zeilen = cur.fetchall()
        cur.execute("SELECT domain FROM websites WHERE art='live' AND status IN ('live','pausiert') ORDER BY domain")
        domains = [r["domain"] for r in cur.fetchall()]
        cur.execute("SELECT id, name FROM galerie_alben ORDER BY sort, erstellt_am")
        alben = [{"id": str(r["id"]), "name": r["name"], "anzahl": sum(1 for z in zeilen if z["album"] == r["name"])} for r in cur.fetchall()]
    return {"einstellungen": {"aktiv": e["aktiv"], "titel": e["titel"], "intro": e["intro"]}, "eintraege": [_eintrag_json(r) for r in zeilen],
            "domains": domains, "alben": alben, "vorlagen": [{"schluessel": k, "name": v[0], "alben": v[1]} for k, v in VORLAGEN.items()], "speicher": {"belegt": sum(r["groesse"] for r in zeilen), "max": SPEICHER_MAX},
            "grenzen": {"foto": FOTO_MAX, "video": VIDEO_MAX, "eintraege": EINTRAEGE_MAX}}


@kunde.put("/einstellungen")
def einstellungen(data: EinstIn, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("""INSERT INTO galerie_einstellungen (kunden_id, aktiv, titel, intro) VALUES (%s,%s,%s,%s)
                       ON CONFLICT (kunden_id) DO UPDATE SET aktiv=EXCLUDED.aktiv, titel=EXCLUDED.titel, intro=EXCLUDED.intro, geaendert_am=now()""",
                    (kid, data.aktiv, _t(data.titel, 80) or "Galerie", _t(data.intro, 500)))
    return {"ok": True}


async def _roh(request: Request, grenze: int, was: str) -> bytes:
    try:
        if int(request.headers.get("content-length") or 0) > grenze + 1024:
            raise HTTPException(413, f"{was} ist zu groß.")
    except ValueError:
        raise HTTPException(400, "Ungültige Anfrage.")
    daten = await request.body()
    if len(daten) > grenze:
        raise HTTPException(413, f"{was} ist zu groß.")
    return daten


async def _body_foto(request: Request) -> bytes:
    return await _roh(request, FOTO_MAX + MINI_MAX + 1024, "Das Foto")


async def _body_video(request: Request) -> bytes:
    return await _roh(request, VIDEO_MAX, "Das Video")


async def _body_standbild(request: Request) -> bytes:
    return await _roh(request, MINI_MAX * 4, "Das Standbild")


def _platz(cur, neu: int):
    cur.execute("SELECT count(*) AS n, coalesce(sum(groesse + poster_groesse),0) AS s FROM galerie_eintraege")
    a = cur.fetchone()
    if a["n"] >= EINTRAEGE_MAX:
        raise HTTPException(409, f"Mehr als {EINTRAEGE_MAX} Einträge sind nicht möglich. Bitte nicht benötigte löschen.")
    if int(a["s"]) + neu > SPEICHER_MAX:
        raise HTTPException(413, "Der Galerie-Speicher ist voll. Bitte nicht benötigte Einträge löschen.")
    return a["n"]


def _webp(roh: bytes, grenze: int, was: str) -> tuple[bytes, tuple[int, int]]:
    if len(roh) > grenze:
        raise HTTPException(413, f"{was} ist zu groß.")
    try:
        typ, sauber = fotos.pruefen(roh)
    except fotos.FotoFehler as e:
        raise HTTPException(400, str(e))
    if typ != "image/webp":
        raise HTTPException(400, "Bitte ein WebP-Bild hochladen. Der Browser wandelt es normalerweise selbst um.")
    masse = shop.webp_masse(sauber)
    if not masse or not (50 <= masse[0] <= 4000 and 50 <= masse[1] <= 4000):
        raise HTTPException(400, "Die Bildgröße passt nicht.")
    return sauber, masse


@kunde.post("/foto")
def foto_hoch(request: Request, titel: str = "", album: str = "", ml: int = 0, roh: bytes = Depends(_body_foto), user: dict = Depends(require_inhaber)):
    """Body: das Foto als WebP, danach angehängt die Miniatur (WebP). ml = Länge der Miniatur in Bytes."""
    kid = user["kunden_id"]
    rate_limit("galerie-up:" + str(kid), 300, 3600)
    if not (0 < ml <= MINI_MAX) or ml >= len(roh):
        raise HTTPException(400, "Die Miniatur fehlt.")
    foto, (w, h) = _webp(roh[:len(roh) - ml], FOTO_MAX, "Das Foto")
    mini, _ = _webp(roh[len(roh) - ml:], MINI_MAX, "Die Miniatur")
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        n = _platz(cur, len(foto) + len(mini))
        _album_sichern(cur, kid, _t(album, 60))
        cur.execute("""INSERT INTO galerie_eintraege (kunden_id, art, mime, titel, album, daten, groesse, poster, poster_groesse, w, h, sort)
                       VALUES (%s,'foto','image/webp',%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                    (kid, _t(titel, 120), _t(album, 60), foto, len(foto), mini, len(mini), w, h, n * 10 + 10))
        iid = str(cur.fetchone()["id"])
    return {"ok": True, "id": iid}


def _video_typ(b: bytes) -> str | None:
    if len(b) > 12 and b[4:8] == b"ftyp" and b[8:12] != b"qt  ":
        return "video/mp4"
    if b[:4] == b"\x1a\x45\xdf\xa3":
        return "video/webm"
    return None


@kunde.post("/video")
def video_hoch(titel: str = "", album: str = "", w: int = 0, h: int = 0, dauer: int = 0, roh: bytes = Depends(_body_video), user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    rate_limit("galerie-up:" + str(kid), 300, 3600)
    mime = _video_typ(roh)
    if not mime:
        raise HTTPException(400, "Bitte ein Video als MP4 (H.264) oder WebM hochladen. iPhone-Videos zuerst als „Kompatibel“ bzw. MP4 exportieren.")
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        n = _platz(cur, len(roh))
        _album_sichern(cur, kid, _t(album, 60))
        cur.execute("""INSERT INTO galerie_eintraege (kunden_id, art, mime, titel, album, daten, groesse, w, h, dauer_s, sort)
                       VALUES (%s,'video',%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                    (kid, mime, _t(titel, 120), _t(album, 60), roh, len(roh), max(0, min(w, 8000)), max(0, min(h, 8000)),
                     max(0, min(dauer, 36000)) if dauer else None, n * 10 + 10))
        iid = str(cur.fetchone()["id"])
    return {"ok": True, "id": iid}


@kunde.post("/eintraege/{iid}/vorschau")
def vorschau_hoch(iid: str, roh: bytes = Depends(_body_standbild), user: dict = Depends(require_inhaber)):
    """Standbild eines Videos (WebP). Ohne Standbild zeigt die Website das erste Bild des Videos."""
    bild, _ = _webp(roh, MINI_MAX * 4, "Das Standbild")
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("UPDATE galerie_eintraege SET poster=%s, poster_groesse=%s WHERE id=%s AND art='video' RETURNING id", (bild, len(bild), _uuid(iid)))
        if not cur.fetchone():
            raise HTTPException(404, "Diesen Eintrag gibt es nicht.")
    return {"ok": True}


@kunde.get("/eintraege/{iid}/vorschau")
def vorschau_ansehen(iid: str, user: dict = Depends(require_inhaber)):
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("SELECT poster, daten, art FROM galerie_eintraege WHERE id=%s", (_uuid(iid),))
        r = cur.fetchone()
    if not r or (r["art"] == "video" and not r["poster"]):
        raise HTTPException(404, "Nicht gefunden.")
    return Response(bytes(r["poster"] or r["daten"]), media_type="image/webp", headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"})


@kunde.get("/eintraege/{iid}/datei")
def datei_ansehen(iid: str, request: Request, user: dict = Depends(require_inhaber)):
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("SELECT mime, groesse FROM galerie_eintraege WHERE id=%s", (_uuid(iid),))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Nicht gefunden.")
        kopf = {"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff", "Accept-Ranges": "bytes"}
        b = _bereich(request.headers.get("range"), r["groesse"]) if r["mime"] != "image/webp" else None
        if b == (-1, -1):
            return Response(status_code=416, headers={**kopf, "Content-Range": f"bytes */{r['groesse']}"})
        a, e = b if b else (0, r["groesse"] - 1)
        cur.execute("SELECT substring(daten from %s for %s) AS s FROM galerie_eintraege WHERE id=%s", (a + 1, e - a + 1, _uuid(iid)))
        teil = bytes(cur.fetchone()["s"])
    if b is None:
        return Response(teil, media_type=r["mime"], headers=kopf)
    return Response(teil, status_code=206, media_type=r["mime"], headers={**kopf, "Content-Range": f"bytes {a}-{e}/{r['groesse']}"})


@kunde.put("/eintraege/{iid}")
def eintrag_aendern(iid: str, data: EintragIn, user: dict = Depends(require_inhaber)):
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        _album_sichern(cur, user["kunden_id"], _t(data.album, 60))
        cur.execute("UPDATE galerie_eintraege SET titel=%s, beschreibung=%s, album=%s, aktiv=%s WHERE id=%s RETURNING id",
                    (_t(data.titel, 120), _t(data.beschreibung, 300), _t(data.album, 60), data.aktiv, _uuid(iid)))
        if not cur.fetchone():
            raise HTTPException(404, "Diesen Eintrag gibt es nicht.")
    return {"ok": True}


@kunde.post("/reihenfolge")
def reihenfolge(data: ReihenfolgeIn, user: dict = Depends(require_inhaber)):
    ids = [_uuid(i) for i in data.ids]
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        for n, i in enumerate(ids):
            cur.execute("UPDATE galerie_eintraege SET sort=%s WHERE id=%s", ((n + 1) * 10, i))
    return {"ok": True}


@kunde.delete("/eintraege/{iid}")
def eintrag_weg(iid: str, user: dict = Depends(require_inhaber)):
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("DELETE FROM galerie_eintraege WHERE id=%s RETURNING id", (_uuid(iid),))
        if not cur.fetchone():
            raise HTTPException(404, "Diesen Eintrag gibt es nicht.")
    return {"ok": True}


# =============================================================== Alben verwalten
class AlbumIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class VorlageIn(BaseModel):
    schluessel: str = Field(max_length=20)


@kunde.post("/alben")
def album_neu(data: AlbumIn, user: dict = Depends(require_inhaber)):
    name = _t(data.name, 60)
    if not name:
        raise HTTPException(422, "Bitte einen Namen eingeben.")
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("SELECT count(*) AS n FROM galerie_alben")
        if cur.fetchone()["n"] >= 30:
            raise HTTPException(409, "Mehr als 30 Alben sind nicht möglich.")
        cur.execute("SELECT 1 FROM galerie_alben WHERE lower(name)=lower(%s)", (name,))
        if cur.fetchone():
            raise HTTPException(409, "Dieses Album gibt es schon.")
        _album_sichern(cur, user["kunden_id"], name)
    return {"ok": True}


@kunde.put("/alben/{aid}")
def album_umbenennen(aid: str, data: AlbumIn, user: dict = Depends(require_inhaber)):
    name = _t(data.name, 60)
    if not name:
        raise HTTPException(422, "Bitte einen Namen eingeben.")
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("SELECT name FROM galerie_alben WHERE id=%s", (_uuid(aid),))
        alt = cur.fetchone()
        if not alt:
            raise HTTPException(404, "Dieses Album gibt es nicht.")
        cur.execute("SELECT 1 FROM galerie_alben WHERE lower(name)=lower(%s) AND id<>%s", (name, _uuid(aid)))
        if cur.fetchone():
            raise HTTPException(409, "Dieses Album gibt es schon.")
        cur.execute("UPDATE galerie_alben SET name=%s WHERE id=%s", (name, _uuid(aid)))
        cur.execute("UPDATE galerie_eintraege SET album=%s WHERE album=%s", (name, alt["name"]))
    return {"ok": True}


@kunde.delete("/alben/{aid}")
def album_weg(aid: str, user: dict = Depends(require_inhaber)):
    """Löscht nur das Album. Die Fotos und Videos bleiben erhalten und stehen danach ohne Album da."""
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("DELETE FROM galerie_alben WHERE id=%s RETURNING name", (_uuid(aid),))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Dieses Album gibt es nicht.")
        cur.execute("UPDATE galerie_eintraege SET album='' WHERE album=%s", (r["name"],))
    return {"ok": True}


@kunde.post("/alben-reihenfolge")
def alben_reihenfolge(data: ReihenfolgeIn, user: dict = Depends(require_inhaber)):
    ids = [_uuid(i) for i in data.ids]
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        for n, i in enumerate(ids):
            cur.execute("UPDATE galerie_alben SET sort=%s WHERE id=%s", ((n + 1) * 10, i))
    return {"ok": True}


@kunde.post("/alben-vorlage")
def alben_vorlage(data: VorlageIn, user: dict = Depends(require_inhaber)):
    """Legt die Alben einer Branchenvorlage an (vorhandene bleiben unverändert)."""
    v = VORLAGEN.get(data.schluessel)
    if not v:
        raise HTTPException(404, "Diese Vorlage gibt es nicht.")
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("SELECT count(*) AS n FROM galerie_alben")
        if cur.fetchone()["n"] + len(v[1]) > 30:
            raise HTTPException(409, "Mehr als 30 Alben sind nicht möglich.")
        for n in v[1]:
            _album_sichern(cur, user["kunden_id"], n)
    return {"ok": True}
