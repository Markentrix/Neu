"""Online-Shop für Kunden-Websites.

 - öffentlich (über die Domain der Website, wie die übrige Website-API): Katalog lesen, Bilder, Gutschein-Einstellung, Bestellung annehmen
 - /api/kunde/shop: der Inhaber pflegt Artikel, Bilder, Farben, Kategorien, Einstellungen und bearbeitet Bestellungen
Das Portal rechnet jede Bestellung mit seinen eigenen Preisen nach. Preise der Website werden nur verglichen, nie übernommen."""
import hashlib
import json
import re
import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from . import fotos, push, shop
from . import sitedienste as sd
from .db import tx
from .routes_siteapi import TELEFON, _lade, _paypal_me
from .routes_sitedienste import CODE_RE, _empfaenger
from .security import EMAIL_RE, audit, client_ip, rate_limit, require_inhaber, require_modul

public = APIRouter(prefix="/siteapi/api", include_in_schema=False)
kunde = APIRouter(prefix="/api/kunde/shop")


def _uuid(v: str) -> str:
    try:
        return str(uuid.UUID(str(v)))
    except ValueError:
        raise HTTPException(404, "Nicht gefunden.")


# =============================================================== öffentlich: Katalog
def _nein() -> JSONResponse:
    return JSONResponse({"ok": False}, status_code=404, headers={"Cache-Control": "no-store"})


def _einstellungen(cur, kid) -> dict | None:
    """Einstellungen, aber nur wenn der Shop eingeschaltet und das Modul gebucht ist."""
    cur.execute("SELECT 1 FROM kunden_module WHERE kunden_id=%s AND modul_code='shop' AND aktiv", (kid,))
    if not cur.fetchone():
        return None
    cur.execute("SELECT * FROM shop_einstellungen WHERE kunden_id=%s AND aktiv", (kid,))
    return cur.fetchone()


def _zeit(t) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _mit_etag(request: Request, daten: dict) -> Response:
    body = json.dumps(daten, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    etag = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
    kopf = {"Cache-Control": "public, max-age=300", "ETag": etag}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=kopf)
    return Response(body, media_type="application/json", headers=kopf)


def _farben_liste(cur, kid) -> list:
    cur.execute("SELECT schluessel, name, hex FROM shop_farben WHERE kunden_id=%s ORDER BY sort, name", (kid,))
    return [{"key": r["schluessel"], "name": r["name"], "hex": r["hex"].lower()} for r in cur.fetchall()]


def _kategorien_liste(cur, kid) -> list:
    cur.execute("""SELECT k.schluessel, k.name, k.sort FROM shop_kategorien k
                   WHERE k.kunden_id=%s AND EXISTS (SELECT 1 FROM shop_produkte p WHERE p.kunden_id=k.kunden_id AND p.aktiv AND p.kategorie=k.schluessel)
                   ORDER BY k.sort, k.name""", (kid,))
    return [{"key": r["schluessel"], "name": r["name"], "sort": r["sort"]} for r in cur.fetchall()]


def _heute() -> date:
    return datetime.now(sd.TZ).date()


def _varianten_je_produkt(cur, kid, ids: list) -> dict:
    cur.execute("SELECT * FROM shop_varianten WHERE kunden_id=%s AND produkt_id = ANY(%s::uuid[]) ORDER BY sort, name", (kid, [str(i) for i in ids]))
    aus: dict = {}
    for v in cur.fetchall():
        aus.setdefault(str(v["produkt_id"]), []).append(v)
    return aus


def _produkt_json(r: dict, farben: set, bilder: list, mit_verwandt: bool = False, varianten: list | None = None) -> dict:
    heute = _heute()
    aktion = shop.aktion_aktiv(r, heute)
    varianten = varianten or []
    d = {"id": r["schluessel"], "name": r["name"], "kategorie": r["kategorie"], "preis": shop.euro(shop.artikelpreis(r, heute)),
         "streichpreis": shop.euro(r["aktion_vorher_cent"]) if aktion and r["aktion_vorher_cent"] is not None else None,
         "aktionBis": r["aktion_bis"].isoformat() if aktion and r["aktion_bis"] else None,
         "varianten": [{"id": str(v["id"]), "name": v["name"], "preis": shop.euro(shop.preis_cent(r, v, heute)), "bestand": v["bestand"],
                        "verfuegbar": v["bestand"] is None or v["bestand"] > 0} for v in varianten], "kurz": r["kurz"], "lang": r["lang"],
         "material": r["material"], "masse": r["masse"], "gewicht": r["gewicht"], "farben": [f for f in r["farben"] if f in farben], "tags": list(r["tags"]),
         "personalisierbar": r["personalisierbar"], "textlabel": (r["textlabel"] or "Wunschtext") if r["personalisierbar"] else None,
         "textmax": r["textmax"] if r["personalisierbar"] else 0,
         "bestand": None if varianten else r["bestand"],
         "verfuegbar": any(v["bestand"] is None or v["bestand"] > 0 for v in varianten) if varianten else (r["bestand"] is None or r["bestand"] > 0), "lieferzeit": r["lieferzeit"] or None,
         "bilder": [{"url": f"/api/medien/{b['id']}.webp", "w": b["w"], "h": b["h"], "alt": b["alt"]} for b in bilder],
         "sort": r["sort"], "aktiv": True, "geaendert": _zeit(r["geaendert_am"])}
    if mit_verwandt:
        d["verwandt"] = list(r["verwandt"])
    return d


def _bilder_je_produkt(cur, kid, ids: list) -> dict:
    cur.execute("SELECT id, produkt_id, w, h, alt FROM shop_bilder WHERE kunden_id=%s AND produkt_id = ANY(%s::uuid[]) ORDER BY sort, erstellt_am", (kid, [str(i) for i in ids]))
    aus: dict = {}
    for b in cur.fetchall():
        aus.setdefault(str(b["produkt_id"]), []).append(b)
    return aus


@public.get("/produkte")
def katalog(request: Request):
    rate_limit("api-shop:" + client_ip(request), 120, 60)
    z = _lade(request)
    with tx("system") as cur:
        e = _einstellungen(cur, z["kunden_id"])
        if not e:
            return _nein()
        cur.execute("SELECT * FROM shop_produkte WHERE kunden_id=%s AND aktiv ORDER BY sort, name", (z["kunden_id"],))
        zeilen = cur.fetchall()
        farben = _farben_liste(cur, z["kunden_id"])
        bilder = _bilder_je_produkt(cur, z["kunden_id"], [r["id"] for r in zeilen])
        varianten = _varianten_je_produkt(cur, z["kunden_id"], [r["id"] for r in zeilen])
        kategorien = _kategorien_liste(cur, z["kunden_id"])
    keys = {f["key"] for f in farben}
    stand = max([e["geaendert_am"]] + [r["geaendert_am"] for r in zeilen])
    return _mit_etag(request, {
        "stand": _zeit(stand),
        "versand": {"pauschale": shop.euro(e["versand_pauschale_cent"]), "versandfreiAb": shop.euro(e["versandfrei_ab_cent"]) if e["versandfrei_ab_cent"] is not None else None,
                    "abholung": e["abholung"], "produktionszeit": e["produktionszeit"], "lieferzeit": e["lieferzeit"]},
        "kategorien": kategorien, "farben": farben,
        "gueltigAm": _heute().isoformat(),
        "produkte": [_produkt_json(r, keys, bilder.get(str(r["id"]), []), True, varianten.get(str(r["id"]))) for r in zeilen]})


@public.get("/produkte/{pid}")
def produkt(pid: str, request: Request):
    rate_limit("api-shop:" + client_ip(request), 120, 60)
    z = _lade(request)
    with tx("system") as cur:
        if not _einstellungen(cur, z["kunden_id"]):
            return _nein()
        cur.execute("SELECT * FROM shop_produkte WHERE kunden_id=%s AND aktiv AND schluessel=%s", (z["kunden_id"], pid[:80]))
        r = cur.fetchone()
        if not r:
            return _nein()
        keys = {f["key"] for f in _farben_liste(cur, z["kunden_id"])}
        bilder = _bilder_je_produkt(cur, z["kunden_id"], [r["id"]])
        varianten = _varianten_je_produkt(cur, z["kunden_id"], [r["id"]])
        cur.execute("SELECT schluessel FROM shop_produkte WHERE kunden_id=%s AND aktiv AND schluessel = ANY(%s)", (z["kunden_id"], list(r["verwandt"])))
        aktiv = {x["schluessel"] for x in cur.fetchall()}
    d = _produkt_json(r, keys, bilder.get(str(r["id"]), []), False, varianten.get(str(r["id"])))
    d["gueltigAm"] = _heute().isoformat()
    d["verwandt"] = [v for v in r["verwandt"] if v in aktiv]
    return _mit_etag(request, d)


@public.get("/farben")
def farben(request: Request):
    rate_limit("api-shop:" + client_ip(request), 120, 60)
    z = _lade(request)
    with tx("system") as cur:
        if not _einstellungen(cur, z["kunden_id"]):
            return _nein()
        return _mit_etag(request, {"farben": _farben_liste(cur, z["kunden_id"])})


@public.get("/kategorien")
def kategorien(request: Request):
    rate_limit("api-shop:" + client_ip(request), 120, 60)
    z = _lade(request)
    with tx("system") as cur:
        if not _einstellungen(cur, z["kunden_id"]):
            return _nein()
        return _mit_etag(request, {"kategorien": _kategorien_liste(cur, z["kunden_id"])})


@public.get("/gutschein")
def gutschein(request: Request):
    rate_limit("api-shop:" + client_ip(request), 120, 60)
    z = _lade(request)
    with tx("system") as cur:
        e = _einstellungen(cur, z["kunden_id"])
    if not e:
        return _nein()
    if not e["gutschein_aktiv"]:
        return _mit_etag(request, {"aktiv": False})
    return _mit_etag(request, {"aktiv": True, "einloesen": True, "betraege": list(e["gutschein_betraege"]), "min": e["gutschein_min"], "max": e["gutschein_max"],
                               "gueltigkeitMonate": e["gutschein_monate"], "zustellung": list(e["gutschein_zustellung"])})


GUT_UNGUELTIG = "Dieser Gutschein-Code ist ungültig, abgelaufen oder schon aufgebraucht."


def _gutschein_lesen(cur, kid, code: str, sperren: bool = False):
    """Gültiger, bezahlter Gutschein mit Restguthaben oder None. Mit sperren=True wird die Zeile für die Einlösung gesperrt."""
    code = _t(code, 40)
    if len(code) < 3:
        return None
    cur.execute("""SELECT * FROM website_gutscheine WHERE kunden_id=%s AND status='gesendet' AND lower(code)=lower(%s) AND betrag IS NOT NULL
                   AND (gueltig_bis IS NULL OR gueltig_bis >= current_date) AND betrag > eingeloest""" + (" FOR UPDATE" if sperren else ""), (kid, code))
    return cur.fetchone()


def _rest_cent(g: dict) -> int:
    return max(0, round((g["betrag"] - g["eingeloest"]) * 100))


@public.post("/gutschein/pruefen")
async def gutschein_pruefen(request: Request):
    """Prüft einen Gutschein-Code für die Kasse: {code} → {ok:true, gueltig:bool, rest, ablauf}. Stark begrenzt, damit niemand Codes durchprobiert."""
    from .routes_siteapi import _json
    rate_limit("api-gutpruef:" + client_ip(request), 10, 600)
    try:
        d = json.loads((await request.body())[:2000] or b"{}")
    except ValueError:
        d = {}
    z = _lade(request)
    rate_limit("api-gutpruefsite:" + z["site_id"], 300, 86400)
    with tx("system") as cur:
        e = _einstellungen(cur, z["kunden_id"])
        if not e:
            return _nein()
        g = _gutschein_lesen(cur, z["kunden_id"], d.get("code") if isinstance(d, dict) else "") if e["gutschein_aktiv"] else None
    if not g:
        return _json({"ok": True, "gueltig": False, "message": GUT_UNGUELTIG})
    return _json({"ok": True, "gueltig": True, "rest": shop.euro(_rest_cent(g)), "ablauf": g["gueltig_bis"].isoformat() if g["gueltig_bis"] else None})


RAB_UNGUELTIG = "Dieser Rabattcode ist ungültig, abgelaufen oder nicht mehr verfügbar."


def _rabatt_lesen(cur, kid, code: str, sperren: bool = False):
    """Aktiver Rabattcode im Gültigkeitszeitraum mit freien Einlösungen oder None. Mit sperren=True wird die Zeile für die Einlösung gesperrt."""
    code = _t(code, 40)
    if len(code) < 3:
        return None
    cur.execute("""SELECT * FROM shop_rabattcodes WHERE kunden_id=%s AND aktiv AND lower(code)=lower(%s)
                   AND (gueltig_von IS NULL OR gueltig_von <= current_date) AND (gueltig_bis IS NULL OR gueltig_bis >= current_date)
                   AND (max_einloesungen IS NULL OR eingeloest < max_einloesungen)""" + (" FOR UPDATE" if sperren else ""), (kid, code))
    return cur.fetchone()


@public.post("/rabatt/pruefen")
async def rabatt_pruefen(request: Request):
    """Prüft einen Rabattcode für die Kasse: {code, zwischensumme?} → {ok, gueltig, art, wert, rabatt?}. Stark begrenzt, damit niemand Codes durchprobiert.
    Die endgültige Rechnung macht immer das Portal bei der Bestellung."""
    from .routes_siteapi import _json
    rate_limit("api-rabpruef:" + client_ip(request), 10, 600)
    try:
        d = json.loads((await request.body())[:2000] or b"{}")
    except ValueError:
        d = {}
    d = d if isinstance(d, dict) else {}
    z = _lade(request)
    rate_limit("api-rabpruefsite:" + z["site_id"], 300, 86400)
    with tx("system") as cur:
        e = _einstellungen(cur, z["kunden_id"])
        if not e:
            return _nein()
        r = _rabatt_lesen(cur, z["kunden_id"], d.get("code"))
    if not r:
        return _json({"ok": True, "gueltig": False, "message": RAB_UNGUELTIG})
    antwort = {"ok": True, "gueltig": True, "art": r["art"], "wert": r["wert"] if r["art"] == "prozent" else shop.euro(r["wert"]),
               "mindestbestellwert": shop.euro(r["mindest_cent"]), "ablauf": r["gueltig_bis"].isoformat() if r["gueltig_bis"] else None}
    zw = shop.cent(d.get("zwischensumme")) if d.get("zwischensumme") not in (None, "") else None
    if zw is not None:
        cent, text = shop.rabatt_berechnen(r, zw)
        if text:
            antwort.update(gueltig=False, message=text)
        else:
            antwort["rabatt"] = shop.euro(cent)
    return _json(antwort)


@public.get("/medien/{datei}")
def medium(datei: str, request: Request):
    rate_limit("api-medien:" + client_ip(request), 600, 60)
    m = re.match(r"^([0-9a-f-]{36})\.webp$", datei)
    if not m:
        raise HTTPException(404, "Nicht gefunden.")
    z = _lade(request)
    with tx("system") as cur:
        if not _einstellungen(cur, z["kunden_id"]):
            raise HTTPException(404, "Nicht gefunden.")
        cur.execute("""SELECT b.daten FROM shop_bilder b JOIN shop_produkte p ON p.id=b.produkt_id
                       WHERE b.id=%s AND b.kunden_id=%s AND p.aktiv""", (m.group(1), z["kunden_id"]))
        r = cur.fetchone()
    if not r:
        raise HTTPException(404, "Nicht gefunden.")
    return Response(bytes(r["daten"]), media_type="image/webp", headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"})


# =============================================================== öffentlich: Bestellung
def _t(v, n: int) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(v if v is not None else "")).strip()[:n]


def _ja(v) -> bool:
    return v in ("ja", "on", True, "true", "1", 1)


def bestellung_annehmen(request: Request, bg: BackgroundTasks, d: dict, z: dict):
    """Wird von /api/anfrage mit typ=bestellung aufgerufen. Gibt die fertige Antwort zurück."""
    from .routes_siteapi import _json   # spät importiert (Kreisbezug)

    def fehler(errors: dict, status: int = 422):
        return _json({"ok": False, "message": "Bitte die markierten Angaben prüfen.", "errors": errors}, status)

    kid, firma = z["kunden_id"], z["_firma"]
    err: dict = {}
    vorgang = _t(d.get("vorgang"), 64)         # E10: feste Kennung je Bestellversuch (von der Website); dieselbe Kennung ergibt dieselbe Bestellung
    if vorgang and not re.match(r"^[A-Za-z0-9_-]{8,64}$", vorgang):
        err["vorgang"] = "Ungültige Vorgangskennung."
    name, mail, tel = _t(d.get("name"), 120), _t(d.get("email"), 200).lower(), _t(d.get("telefon"), 40)
    if not 2 <= len(name) <= 120:
        err["name"] = "Bitte den Namen angeben."
    if not EMAIL_RE.match(mail):
        err["email"] = "Bitte eine gültige E-Mail-Adresse angeben."
    if tel and not TELEFON.match(tel):
        err["telefon"] = "Bitte eine gültige Telefonnummer angeben."
    if not _ja(d.get("einwilligung")):
        err["einwilligung"] = "Bitte die Datenschutzhinweise bestätigen."
    if not _ja(d.get("agb")):
        err["agb"] = "Bitte die AGB bestätigen."
    lieferart, zahlungsart = _t(d.get("lieferart"), 20), _t(d.get("zahlungsart"), 20)
    if lieferart not in ("versand", "abholung"):
        err["lieferart"] = "Bitte Versand oder Abholung wählen."
    if zahlungsart not in ("paypal", "abholung"):
        err["zahlungsart"] = "Bitte eine Zahlungsart wählen."
    if lieferart == "versand" and zahlungsart == "abholung":
        err["zahlungsart"] = "Zahlung bei Abholung gibt es nur bei Abholung."
    adresse = None
    if lieferart == "versand":
        a = d.get("adresse") if isinstance(d.get("adresse"), dict) else {}
        adresse = {"strasse": _t(a.get("strasse"), 120), "plz": _t(a.get("plz"), 10), "ort": _t(a.get("ort"), 80), "land": (_t(a.get("land"), 2) or "DE").upper()}
        if len(adresse["strasse"]) < 3:
            err["strasse"] = "Bitte Straße und Hausnummer angeben."
        if not shop.PLZ.match(adresse["plz"]):
            err["plz"] = "Bitte die Postleitzahl angeben."
        if len(adresse["ort"]) < 2:
            err["ort"] = "Bitte den Ort angeben."
        if not re.match(r"^[A-Z]{2}$", adresse["land"]):
            err["land"] = "Bitte das Land angeben."
    roh = d.get("positionen")
    if not isinstance(roh, list) or not 1 <= len(roh) <= 30:
        err["positionen"] = "Der Warenkorb ist leer oder zu groß."
    if err:
        return fehler(err)
    abweichung = False
    # Fingerabdruck des Bestellinhalts (ohne Preise: die rechnet das Portal): gleiche Kennung + anderer Inhalt = Konflikt
    fp = hashlib.sha256(json.dumps({
        "m": mail, "n": name, "t": tel, "l": lieferart, "a": adresse, "z": zahlungsart, "an": _t(d.get("anmerkung"), 1000),
        "g": _t(d.get("gutscheincode"), 40).upper(), "r": _t(d.get("rabattcode"), 40).upper(),
        "p": sorted([[_t(p.get("id"), 80), _t(p.get("variante"), 60), _t(p.get("farbe"), 60), _t(p.get("text"), 300), str(p.get("menge"))] for p in roh if isinstance(p, dict)]),
    }, sort_keys=True, ensure_ascii=False).encode()).hexdigest() if vorgang else None
    with tx("system") as cur:
        e = _einstellungen(cur, kid)
        if not e:
            return _nein()
        if vorgang:
            cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("shopvorgang:" + str(kid) + vorgang,))
            cur.execute("SELECT ref, email, zahlungsart, summe_cent, gutschein_cent, status, vorgang_fp FROM shop_bestellungen WHERE kunden_id=%s AND vorgang=%s", (kid, vorgang))
            alt = cur.fetchone()
            if alt:
                if alt["email"] != mail or (alt["vorgang_fp"] and alt["vorgang_fp"] != fp):
                    return fehler({"vorgang": "Diese Vorgangskennung gehört zu einer anderen Bestellung. Bitte für eine neue Bestellung eine neue Kennung verwenden."}, 409)
                zz = alt["summe_cent"] - alt["gutschein_cent"]
                me = _paypal_me(z)
                url = f"{me}/{zz / 100:.2f}{z.get('pp_waehrung') or 'EUR'}" if alt["zahlungsart"] == "paypal" and me and zz > 0 and alt["status"] != "bezahlt" else ""
                return _json({"ok": True, "ref": alt["ref"], "status": "neu", "wiederholt": True, **({"paypalUrl": url} if url else {})})
        if lieferart == "abholung" and not e["abholung"]:
            return fehler({"lieferart": "Abholung ist nicht möglich."})
        farbname = {f["key"]: f["name"] for f in _farben_liste(cur, kid)}
        pos, zwischen = [], 0
        for i, p in enumerate(roh):
            if not isinstance(p, dict):
                return fehler({"positionen": "Ungültige Position."})
            cur.execute("SELECT * FROM shop_produkte WHERE kunden_id=%s AND aktiv AND schluessel=%s FOR UPDATE", (kid, _t(p.get("id"), 80)))
            r = cur.fetchone()
            if not r:
                return fehler({"positionen": f"Der Artikel „{_t(p.get('name'), 60) or _t(p.get('id'), 40)}“ ist nicht mehr verfügbar."})
            try:
                menge = int(p.get("menge"))
            except (TypeError, ValueError):
                menge = 0
            if not 1 <= menge <= 99:
                return fehler({"positionen": "Bitte eine Menge zwischen 1 und 99 wählen."})
            cur.execute("SELECT * FROM shop_varianten WHERE produkt_id=%s ORDER BY sort, name FOR UPDATE", (r["id"],))
            vliste = cur.fetchall()
            v = None
            if vliste:
                vid = _t(p.get("variante"), 60)
                v = next((x for x in vliste if str(x["id"]) == vid), None)
                if not v:
                    return fehler({"positionen": f"Bitte für „{r['name']}“ eine Variante wählen."})
            einzel = shop.preis_cent(r, v, _heute())
            lager = v if v else r
            if lager["bestand"] is not None:
                gesamt = sum(x["menge"] for x in pos if x["produkt_schluessel"] == r["schluessel"] and x.get("variante_id") == (str(v["id"]) if v else None)) + menge
                label = r["name"] + (f" ({v['name']})" if v else "")
                if lager["bestand"] <= 0:
                    return fehler({"positionen": f"„{label}“ ist leider ausverkauft."})
                if gesamt > lager["bestand"]:
                    return fehler({"positionen": f"Von „{label}“ sind nur noch {lager['bestand']} verfügbar."})
            farbe = _t(p.get("farbe"), 60)
            moegliche = [f for f in r["farben"] if f in farbname]
            if moegliche and farbe not in moegliche:
                return fehler({"positionen": f"Bitte für „{r['name']}“ eine verfügbare Farbe wählen."})
            if not moegliche:
                farbe = ""
            text = _t(p.get("text"), 300)
            if r["personalisierbar"]:
                if not text:
                    return fehler({"positionen": f"Bitte den {r['textlabel'] or 'Wunschtext'} für „{r['name']}“ angeben."})
                if len(text) > r["textmax"]:
                    return fehler({"positionen": f"Der {r['textlabel'] or 'Wunschtext'} für „{r['name']}“ darf höchstens {r['textmax']} Zeichen lang sein."})
            else:
                text = ""
            if p.get("einzelpreis") not in (None, "") and shop.cent(p.get("einzelpreis")) != einzel:
                abweichung = True
            pos.append({"produkt_schluessel": r["schluessel"], "name": r["name"], "farbe": farbe or None, "farbe_name": farbname.get(farbe), "wunschtext": text or None,
                        "menge": menge, "einzelpreis_cent": einzel, "variante_id": str(v["id"]) if v else None, "variante_name": v["name"] if v else None})
            zwischen += einzel * menge
        rcode = _t(d.get("rabattcode"), 40)
        rab, rabatt = None, 0
        if rcode:
            rab = _rabatt_lesen(cur, kid, rcode, True)
            if not rab:
                return fehler({"rabattcode": RAB_UNGUELTIG})
            rabatt, rtext = shop.rabatt_berechnen(rab, zwischen)
            if rtext:
                return fehler({"rabattcode": rtext})
        versand = shop.versandkosten(e, zwischen - rabatt, lieferart)
        summe = zwischen - rabatt + versand
        gcode = _t(d.get("gutscheincode"), 40)
        gut, abzug = None, 0
        if gcode:
            gut = _gutschein_lesen(cur, kid, gcode, True) if e["gutschein_aktiv"] else None
            if not gut:
                return fehler({"gutscheincode": GUT_UNGUELTIG})
            abzug = min(_rest_cent(gut), summe)
        for feld, wert in (("zwischensumme", zwischen), ("versand", versand), ("summe", summe), ("rabatt", rabatt)):
            if feld == "rabatt" and not rab and d.get("rabatt") in (None, "", 0, "0"):
                continue
            if d.get(feld) not in (None, "") and shop.cent(d.get(feld)) != wert:
                abweichung = True
        if abweichung:
            return fehler({"summe": "Die Preise haben sich geändert. Bitte laden Sie die Seite neu und prüfen Sie den Warenkorb."})
        jahr = datetime.now(sd.TZ).year
        cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("shop:" + str(kid),))
        cur.execute("SELECT coalesce(max(nr),0)+1 AS n FROM shop_bestellungen WHERE kunden_id=%s AND ref LIKE %s", (kid, f"{e['ref_praefix']}-{jahr}-%"))
        nr = cur.fetchone()["n"]
        ref = f"{e['ref_praefix']}-{jahr}-{nr:04d}"
        zuzahlen = summe - abzug
        cur.execute("""INSERT INTO shop_bestellungen (kunden_id, ref, nr, name, email, telefon, lieferart, adresse, zahlungsart, zwischensumme_cent, versand_cent, summe_cent, anmerkung,
                                                      gutschein_id, gutschein_code, gutschein_cent, rabatt_id, rabatt_code, rabatt_cent, status, bezahlt_am, vorgang, vorgang_fp)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, CASE WHEN %s THEN 'bezahlt' ELSE 'eingegangen' END, CASE WHEN %s THEN now() END, %s, %s) RETURNING *""",
                    (kid, ref, nr, name, mail, tel or None, lieferart, json.dumps(adresse) if adresse else None, zahlungsart, zwischen, versand, summe, _t(d.get("anmerkung"), 1000) or None,
                     gut["id"] if gut else None, gut["code"] if gut else None, abzug, rab["id"] if rab else None, rab["code"] if rab else None, rabatt,
                     bool(gut) and zuzahlen == 0, bool(gut) and zuzahlen == 0, vorgang or None, fp))
        b = cur.fetchone()
        if rab:
            cur.execute("UPDATE shop_rabattcodes SET eingeloest = eingeloest + 1 WHERE id=%s", (rab["id"],))
        if gut:
            cur.execute("UPDATE website_gutscheine SET eingeloest = eingeloest + %s WHERE id=%s", (abzug / 100, gut["id"]))
        for p in pos:
            cur.execute("""INSERT INTO shop_positionen (kunden_id, bestellung_id, produkt_schluessel, name, farbe, farbe_name, wunschtext, menge, einzelpreis_cent, variante_id, variante_name)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (kid, b["id"], p["produkt_schluessel"], p["name"], p["farbe"], p["farbe_name"], p["wunschtext"], p["menge"], p["einzelpreis_cent"],
                                                                         p["variante_id"], p["variante_name"]))
        warnungen = [w for w in (_abbuchen(cur, kid, e, p) for p in pos) if w]
        ids = push.kunde(cur, kid)
    me = _paypal_me(z)
    paypal_url = f"{me}/{zuzahlen / 100:.2f}{z.get('pp_waehrung') or 'EUR'}" if zahlungsart == "paypal" and me and zuzahlen > 0 else ""
    push.senden(ids, "Neue Bestellung über die Website", f"{name}: {shop.eur(zuzahlen)}", "/app#shop", "bestellung")
    for label, rest, key in warnungen:
        push.senden(ids, "Bestand wird knapp", f"{label}: nur noch {rest} Stück.", "/app#shop", "bestellung")
    bg.add_task(_bestell_mails, kid, z, firma, dict(b), pos, paypal_url)
    antwort = {"ok": True, "ref": ref, "status": "neu"}
    if gut:
        antwort["gutschein"] = {"abgezogen": shop.euro(abzug), "rest": shop.euro(_rest_cent(gut) - abzug), "zuZahlen": shop.euro(zuzahlen)}
    if rab:
        antwort["rabatt"] = {"code": rab["code"], "abgezogen": shop.euro(rabatt)}
    if paypal_url:
        antwort["paypalUrl"] = paypal_url
    return _json(antwort)


def _abbuchen(cur, kid, e: dict, p: dict):
    """Zieht eine Position vom Bestand ab (Artikel oder Variante, nur wenn ein Bestand geführt wird). Gibt (Name, Rest, Schlüssel) zurück, wenn die Warngrenze gerade unterschritten wurde."""
    if p.get("variante_id"):
        cur.execute("UPDATE shop_varianten SET bestand = greatest(0, bestand - %s) WHERE id=%s AND kunden_id=%s AND bestand IS NOT NULL RETURNING bestand", (p["menge"], p["variante_id"], kid))
        zeile = cur.fetchone()
        if zeile:
            cur.execute("UPDATE shop_produkte SET geaendert_am = now() WHERE kunden_id=%s AND schluessel=%s", (kid, p["produkt_schluessel"]))      # damit die Website den neuen Bestand sieht
    else:
        cur.execute("UPDATE shop_produkte SET bestand = greatest(0, bestand - %s) WHERE kunden_id=%s AND schluessel=%s AND bestand IS NOT NULL RETURNING bestand", (p["menge"], kid, p["produkt_schluessel"]))
        zeile = cur.fetchone()
    grenze = e.get("bestand_warnung")
    if zeile and grenze is not None and zeile["bestand"] <= grenze < zeile["bestand"] + p["menge"]:
        return p["name"] + (f" ({p['variante_name']})" if p.get("variante_name") else ""), zeile["bestand"], p["produkt_schluessel"] + (p.get("variante_id") or "")[:8]
    return None


def _bestell_mails(kid, z: dict, firma: str, b: dict, pos: list, paypal_url: str):
    uebersicht = shop.bestell_uebersicht(b, pos)
    an = [a for a in _empfaenger(z["mail_empfaenger"]) if EMAIL_RE.match(a)][:5]
    for a in an:
        sd.kundenmail(kid, a, f"Neue Bestellung {b['ref']}: {b['name']}", f"Neue Bestellung über die Website ({b['ref']}).\nKontakt: {b['name']}, {b['email']}"
                      + (f", {b['telefon']}" if b.get("telefon") else "") + f"\nZahlungsart: {'PayPal' if b['zahlungsart'] == 'paypal' else 'bei Abholung'}\n\n{uebersicht}\n\n"
                      "Im Kundenportal unter „Shop“ können Sie die Bestellung bearbeiten.\n\n—\nSie können direkt auf diese E-Mail antworten.", reply_to=b["email"], art="bestellung")
    sd.kundenmail(kid, b["email"], f"Ihre Bestellung {b['ref']}",
                  f"Guten Tag {b['name']},\n\nvielen Dank für Ihre Bestellung. Ihre Bestellnummer: {b['ref']}.\n\n{uebersicht}\n\n{shop.zahlhinweis(b, paypal_url)}\n\n"
                  f"Wir melden uns, sobald es bei Ihrer Bestellung weitergeht.\n\nMit freundlichen Grüßen\n{firma}", art="bestellung")


# =============================================================== Kundenportal
class EinstellungIn(BaseModel):
    aktiv: bool = False
    ref_praefix: str = Field(default="B", pattern=r"^[A-Z0-9]{1,6}$")
    versand_pauschale: float = Field(default=4.9, ge=0, le=1000)
    versandfrei_ab: float | None = Field(default=None, ge=0, le=100000)
    abholung: bool = True
    produktionszeit: str = Field(default="", max_length=200)
    lieferzeit: str = Field(default="", max_length=200)
    gutschein_aktiv: bool = False
    gutschein_betraege: list[int] = Field(default_factory=lambda: [10, 20, 30, 50], max_length=12)
    gutschein_min: int = Field(default=10, ge=1, le=10000)
    gutschein_max: int = Field(default=500, ge=1, le=10000)
    gutschein_monate: int = Field(default=36, ge=1, le=120)
    gutschein_zustellung: list[str] = Field(default_factory=lambda: ["E-Mail (PDF)", "Post (Karte)"], max_length=6)
    autostorno_tage: int | None = Field(default=None, ge=1, le=60)      # leer = aus: unbezahlte PayPal-Bestellungen werden nicht automatisch storniert
    bestand_warnung: int | None = Field(default=None, ge=0, le=1000)    # leer = aus: Meldung, wenn der Bestand diese Zahl erreicht oder unterschreitet


class NameIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    schluessel: str = Field(default="", max_length=60)
    hex: str = Field(default="#888888", max_length=7)
    sort: int = Field(default=100, ge=0, le=100000)


class VarianteIn(BaseModel):
    id: str = ""
    name: str = Field(min_length=1, max_length=60)
    preis: float | None = Field(default=None, ge=0, le=100000)      # leer = Preis des Artikels
    bestand: int | None = Field(default=None, ge=0, le=1000000)     # leer = unbegrenzt


class ProduktIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    schluessel: str = Field(default="", max_length=60)
    kategorie: str | None = Field(default=None, max_length=60)
    preis: float = Field(ge=0, le=100000)
    kurz: str = Field(default="", max_length=400)
    lang: str = Field(default="", max_length=4000)
    material: str = Field(default="", max_length=120)
    masse: str = Field(default="", max_length=120)
    gewicht: str = Field(default="", max_length=60)
    farben: list[str] = Field(default_factory=list, max_length=40)
    tags: list[str] = Field(default_factory=list, max_length=12)
    verwandt: list[str] = Field(default_factory=list, max_length=12)
    personalisierbar: bool = False
    textlabel: str = Field(default="", max_length=80)
    textmax: int = Field(default=0, ge=0, le=200)
    sort: int = Field(default=100, ge=0, le=100000)
    aktiv: bool = False
    bestand: int | None = Field(default=None, ge=0, le=1000000)     # leer = unbegrenzt, 0 = ausverkauft
    lieferzeit: str = Field(default="", max_length=120)             # leer = die Lieferzeit aus den Shop-Einstellungen
    varianten: list[VarianteIn] = Field(default_factory=list, max_length=30)
    aktion_preis: float | None = Field(default=None, ge=0, le=100000)
    aktion_vorher: float | None = Field(default=None, ge=0, le=100000)   # niedrigster Preis der letzten 30 Tage, für die Streichpreis-Anzeige
    aktion_bis: date | None = None


class BestellungIn(BaseModel):
    status: str
    sendungsnummer: str = Field(default="", max_length=80)
    abholtermin: str = Field(default="", max_length=120)
    notiz: str = Field(default="", max_length=1000)
    mail: bool = False


class BildIn(BaseModel):
    alt: str = Field(default="", max_length=200)
    sort: int = Field(default=100, ge=0, le=1000)


def _gate(cur, user):
    require_modul(cur, user, "shop")


def _einst_json(e: dict | None) -> dict:
    if not e:
        return {"aktiv": False, "ref_praefix": "B", "versand_pauschale": 4.9, "versandfrei_ab": None, "abholung": True, "produktionszeit": "", "lieferzeit": "",
                "gutschein_aktiv": False, "gutschein_betraege": [10, 20, 30, 50], "gutschein_min": 10, "gutschein_max": 500, "gutschein_monate": 36,
                "gutschein_zustellung": ["E-Mail (PDF)", "Post (Karte)"], "autostorno_tage": None, "bestand_warnung": None}
    return {"aktiv": e["aktiv"], "ref_praefix": e["ref_praefix"], "versand_pauschale": shop.euro(e["versand_pauschale_cent"]),
            "versandfrei_ab": shop.euro(e["versandfrei_ab_cent"]) if e["versandfrei_ab_cent"] is not None else None, "abholung": e["abholung"],
            "produktionszeit": e["produktionszeit"], "lieferzeit": e["lieferzeit"], "gutschein_aktiv": e["gutschein_aktiv"], "gutschein_betraege": list(e["gutschein_betraege"]),
            "gutschein_min": e["gutschein_min"], "gutschein_max": e["gutschein_max"], "gutschein_monate": e["gutschein_monate"], "gutschein_zustellung": list(e["gutschein_zustellung"]),
            "autostorno_tage": e["autostorno_tage"], "bestand_warnung": e["bestand_warnung"]}


@kunde.get("")
def uebersicht(user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("SELECT * FROM shop_einstellungen WHERE kunden_id=%s", (kid,))
        e = cur.fetchone()
        cur.execute("SELECT * FROM shop_kategorien ORDER BY sort, name")
        kats = [{"id": str(r["id"]), "schluessel": r["schluessel"], "name": r["name"], "sort": r["sort"]} for r in cur.fetchall()]
        cur.execute("SELECT * FROM shop_farben ORDER BY sort, name")
        fs = [{"id": str(r["id"]), "schluessel": r["schluessel"], "name": r["name"], "hex": r["hex"], "sort": r["sort"]} for r in cur.fetchall()]
        cur.execute("SELECT * FROM shop_produkte ORDER BY sort, name")
        prod = cur.fetchall()
        bilder = _bilder_je_produkt(cur, kid, [p["id"] for p in prod])
        varianten = _varianten_je_produkt(cur, kid, [p["id"] for p in prod])
        cur.execute("SELECT * FROM shop_bestellungen ORDER BY erstellt_am DESC LIMIT 100")
        best = cur.fetchall()
        cur.execute("SELECT * FROM shop_positionen WHERE bestellung_id = ANY(%s::uuid[]) ORDER BY name", ([str(b["id"]) for b in best],))
        pos: dict = {}
        for p in cur.fetchall():
            pos.setdefault(str(p["bestellung_id"]), []).append({"name": p["name"], "farbe": p["farbe_name"], "text": p["wunschtext"], "menge": p["menge"], "einzelpreis": shop.euro(p["einzelpreis_cent"]), "variante": p["variante_name"] or ""})
        cur.execute("SELECT * FROM shop_rabattcodes ORDER BY aktiv DESC, erstellt_am DESC")
        rabattcodes = [_rabatt_json(r) for r in cur.fetchall()]
        cur.execute("SELECT coalesce(sum(groesse),0) AS s FROM shop_bilder")
        speicher = int(cur.fetchone()["s"])
    with tx("system") as cur:                       # Dienste-Einstellungen sind nur intern lesbar
        cur.execute("SELECT pp_aktiv, pp_me_link FROM website_dienste WHERE kunden_id=%s", (kid,))
        w = cur.fetchone() or {}
        cur.execute("SELECT domain FROM websites WHERE kunden_id=%s AND art='live' AND status IN ('live','pausiert') ORDER BY domain", (kid,))
        domains = [r["domain"] for r in cur.fetchall()]
    return {"einstellungen": _einst_json(e), "rechnung": {f: (e or {}).get(f, d) for f, d in (("re_aktiv", False), ("re_praefix", "RE"), ("re_steuernr", ""), ("re_ustid", ""), ("re_kleinunternehmer", True), ("re_mwst", 19), ("re_zahlungsziel_tage", 14), ("re_bank", ""), ("re_fusszeile", ""))}, "rabattcodes": rabattcodes, "kategorien": kats, "farben": fs, "domains": domains,
            "paypal_bereit": bool(w.get("pp_aktiv") and str(w.get("pp_me_link") or "").startswith("https://")), "speicher": speicher, "speicher_max": shop.BILD_SPEICHER_JE_KUNDE,
            "produkte": [{"id": str(p["id"]), "schluessel": p["schluessel"], "name": p["name"], "kategorie": p["kategorie"], "preis": shop.euro(p["preis_cent"]), "kurz": p["kurz"],
                          "lang": p["lang"], "material": p["material"], "masse": p["masse"], "gewicht": p["gewicht"], "farben": list(p["farben"]), "tags": list(p["tags"]),
                          "verwandt": list(p["verwandt"]), "personalisierbar": p["personalisierbar"], "textlabel": p["textlabel"] or "", "textmax": p["textmax"], "sort": p["sort"], "bestand": p["bestand"], "lieferzeit": p["lieferzeit"] or "",
                          "varianten": [{"id": str(v["id"]), "name": v["name"], "preis": shop.euro(v["preis_cent"]) if v["preis_cent"] is not None else None, "bestand": v["bestand"]} for v in varianten.get(str(p["id"]), [])],
                          "aktion_preis": shop.euro(p["aktion_preis_cent"]) if p["aktion_preis_cent"] is not None else None, "aktion_vorher": shop.euro(p["aktion_vorher_cent"]) if p["aktion_vorher_cent"] is not None else None,
                          "aktion_bis": p["aktion_bis"].isoformat() if p["aktion_bis"] else None, "aktion_laeuft": shop.aktion_aktiv(p, _heute()),
                          "aktiv": p["aktiv"], "bilder": [{"id": str(b["id"]), "w": b["w"], "h": b["h"], "alt": b["alt"]} for b in bilder.get(str(p["id"]), [])]} for p in prod],
            "bestellungen": [{"id": str(b["id"]), "ref": b["ref"], "status": b["status"], "name": b["name"], "email": b["email"], "telefon": b["telefon"], "lieferart": b["lieferart"],
                              "adresse": b["adresse"], "zahlungsart": b["zahlungsart"], "zwischensumme": shop.euro(b["zwischensumme_cent"]), "versand": shop.euro(b["versand_cent"]),
                              "summe": shop.euro(b["summe_cent"]), "rabatt_code": b["rabatt_code"] or "", "rabatt": shop.euro(b["rabatt_cent"]), "gutschein_code": b["gutschein_code"] or "", "gutschein": shop.euro(b["gutschein_cent"]), "zu_zahlen": shop.euro(b["summe_cent"] - b["gutschein_cent"]), "anmerkung": b["anmerkung"], "sendungsnummer": b["sendungsnummer"] or "", "abholtermin": b["abholtermin"] or "",
                              "notiz": b["notiz"] or "", "erstellt_am": b["erstellt_am"], "bezahlt_am": b["bezahlt_am"], "rechnung_nummer": b["rechnung_nummer"] or "", "rechnung_altbestand": bool(b["rechnung_nummer"]) and not ((b.get("rechnung_stand") or {}).get("version") == 2), "storno_nummer": b["storno_nummer"] or "", "positionen": pos.get(str(b["id"]), [])} for b in best]}


@kunde.put("/einstellungen")
def einstellungen_speichern(data: EinstellungIn, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    if data.gutschein_min > data.gutschein_max:
        raise HTTPException(422, "Der kleinste Gutscheinbetrag darf nicht über dem größten liegen.")
    betraege = sorted({b for b in data.gutschein_betraege if 1 <= b <= 10000})
    zust = [_t(x, 60) for x in data.gutschein_zustellung if _t(x, 60)][:6]
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("""INSERT INTO shop_einstellungen (kunden_id, aktiv, ref_praefix, versand_pauschale_cent, versandfrei_ab_cent, abholung, produktionszeit, lieferzeit, gutschein_aktiv,
                                                       gutschein_betraege, gutschein_min, gutschein_max, gutschein_monate, gutschein_zustellung, autostorno_tage, bestand_warnung, geaendert_am)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, now())
                       ON CONFLICT (kunden_id) DO UPDATE SET aktiv=EXCLUDED.aktiv, ref_praefix=EXCLUDED.ref_praefix, versand_pauschale_cent=EXCLUDED.versand_pauschale_cent,
                         versandfrei_ab_cent=EXCLUDED.versandfrei_ab_cent, abholung=EXCLUDED.abholung, produktionszeit=EXCLUDED.produktionszeit, lieferzeit=EXCLUDED.lieferzeit,
                         gutschein_aktiv=EXCLUDED.gutschein_aktiv, gutschein_betraege=EXCLUDED.gutschein_betraege, gutschein_min=EXCLUDED.gutschein_min,
                         gutschein_max=EXCLUDED.gutschein_max, gutschein_monate=EXCLUDED.gutschein_monate, gutschein_zustellung=EXCLUDED.gutschein_zustellung, autostorno_tage=EXCLUDED.autostorno_tage,
                         bestand_warnung=EXCLUDED.bestand_warnung, geaendert_am=now()""",
                    (kid, data.aktiv, data.ref_praefix, shop.cent(data.versand_pauschale), shop.cent(data.versandfrei_ab) if data.versandfrei_ab is not None else None, data.abholung,
                     data.produktionszeit.strip(), data.lieferzeit.strip(), data.gutschein_aktiv, betraege, data.gutschein_min, data.gutschein_max, data.gutschein_monate, zust, data.autostorno_tage, data.bestand_warnung))
        audit(cur, user, "shop_einstellungen", kid, {"aktiv": data.aktiv})
    return {"ok": True}


def _rabatt_json(r: dict) -> dict:
    return {"id": str(r["id"]), "code": r["code"], "art": r["art"], "wert": r["wert"] if r["art"] == "prozent" else shop.euro(r["wert"]),
            "gueltig_von": r["gueltig_von"].isoformat() if r["gueltig_von"] else "", "gueltig_bis": r["gueltig_bis"].isoformat() if r["gueltig_bis"] else "",
            "mindest": shop.euro(r["mindest_cent"]), "max_einloesungen": r["max_einloesungen"], "eingeloest": r["eingeloest"], "aktiv": r["aktiv"], "notiz": r["notiz"]}


class RabattIn(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    art: str = Field(pattern=r"^(prozent|betrag)$")
    wert: float = Field(gt=0, le=10000)
    gueltig_von: str = Field(default="", max_length=10)
    gueltig_bis: str = Field(default="", max_length=10)
    mindest: float = Field(default=0, ge=0, le=100000)
    max_einloesungen: int | None = Field(default=None, ge=1, le=1000000)
    aktiv: bool = True
    notiz: str = Field(default="", max_length=200)


def _rabatt_werte(data: RabattIn) -> tuple:
    code = data.code.strip()
    if not CODE_RE.match(code):
        raise HTTPException(422, "Bitte einen Code mit 3 bis 40 Zeichen eintragen (Buchstaben, Zahlen, Bindestrich), z. B. SOMMER10.")
    if data.art == "prozent":
        if data.wert != int(data.wert) or not 1 <= data.wert <= 100:
            raise HTTPException(422, "Prozent bitte als ganze Zahl zwischen 1 und 100 eintragen.")
        wert = int(data.wert)
    else:
        wert = shop.cent(data.wert)
        if not wert:
            raise HTTPException(422, "Bitte einen Rabattbetrag in Euro eintragen.")
    von, bis = (_datum(data.gueltig_von), _datum(data.gueltig_bis))
    if von and bis and von > bis:
        raise HTTPException(422, "„Gültig ab“ darf nicht nach „Gültig bis“ liegen.")
    return code, wert, von, bis, shop.cent(data.mindest) or 0


def _datum(t: str):
    t = (t or "").strip()
    if not t:
        return None
    try:
        return datetime.strptime(t, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(422, "Bitte das Datum als TT.MM.JJJJ wählen.")


@kunde.post("/rabattcodes")
def rabatt_neu(data: RabattIn, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    code, wert, von, bis, mind = _rabatt_werte(data)
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("SELECT count(*) AS n FROM shop_rabattcodes")
        if cur.fetchone()["n"] >= 200:
            raise HTTPException(409, "Es gibt schon 200 Rabattcodes. Bitte alte löschen.")
        cur.execute("SELECT 1 FROM shop_rabattcodes WHERE lower(code)=lower(%s)", (code,))
        if cur.fetchone():
            raise HTTPException(409, "Diesen Code gibt es schon.")
        cur.execute("""INSERT INTO shop_rabattcodes (kunden_id, code, art, wert, gueltig_von, gueltig_bis, mindest_cent, max_einloesungen, aktiv, notiz)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (kid, code, data.art, wert, von, bis, mind, data.max_einloesungen, data.aktiv, data.notiz.strip()))
        audit(cur, user, "shop_rabattcode_neu", kid, {"code": code, "art": data.art, "wert": wert})
    return {"ok": True}


@kunde.put("/rabattcodes/{rid}")
def rabatt_aendern(rid: str, data: RabattIn, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    code, wert, von, bis, mind = _rabatt_werte(data)
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("SELECT 1 FROM shop_rabattcodes WHERE lower(code)=lower(%s) AND id<>%s", (code, _uuid(rid)))
        if cur.fetchone():
            raise HTTPException(409, "Diesen Code gibt es schon.")
        cur.execute("""UPDATE shop_rabattcodes SET code=%s, art=%s, wert=%s, gueltig_von=%s, gueltig_bis=%s, mindest_cent=%s, max_einloesungen=%s, aktiv=%s, notiz=%s
                       WHERE id=%s RETURNING id""", (code, data.art, wert, von, bis, mind, data.max_einloesungen, data.aktiv, data.notiz.strip(), _uuid(rid)))
        if not cur.fetchone():
            raise HTTPException(404, "Rabattcode nicht gefunden.")
        audit(cur, user, "shop_rabattcode_aendern", kid, {"code": code, "art": data.art, "wert": wert, "aktiv": data.aktiv})
    return {"ok": True}


@kunde.delete("/rabattcodes/{rid}")
def rabatt_weg(rid: str, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("DELETE FROM shop_rabattcodes WHERE id=%s RETURNING code", (_uuid(rid),))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Rabattcode nicht gefunden.")
        audit(cur, user, "shop_rabattcode_weg", kid, {"code": r["code"]})
    return {"ok": True}


def _liste_aendern(tabelle: str, farbe: bool):
    def neu(data: NameIn, user: dict = Depends(require_inhaber)):
        kid = user["kunden_id"]
        key = data.schluessel.strip() or shop.schluessel(data.name)
        if not re.match(r"^[a-z0-9][a-z0-9-]{0,48}$", key):
            raise HTTPException(422, "Der Kurzname darf nur Kleinbuchstaben, Ziffern und Bindestriche enthalten.")
        if farbe and not shop.HEX.match(data.hex):
            raise HTTPException(422, "Bitte eine Farbe im Format #aabbcc angeben.")
        with tx("kunde", kid) as cur:
            _gate(cur, user)
            cur.execute(f"SELECT 1 FROM {tabelle} WHERE schluessel=%s", (key,))
            if cur.fetchone():
                raise HTTPException(409, "Diesen Kurznamen gibt es schon.")
            if farbe:
                cur.execute("INSERT INTO shop_farben (kunden_id, schluessel, name, hex, sort) VALUES (%s,%s,%s,%s,%s) RETURNING id", (kid, key, data.name.strip(), data.hex, data.sort))
            else:
                cur.execute("INSERT INTO shop_kategorien (kunden_id, schluessel, name, sort) VALUES (%s,%s,%s,%s) RETURNING id", (kid, key, data.name.strip(), data.sort))
            return {"ok": True, "id": str(cur.fetchone()["id"])}

    def aendern(lid: str, data: NameIn, user: dict = Depends(require_inhaber)):
        kid = user["kunden_id"]
        if farbe and not shop.HEX.match(data.hex):
            raise HTTPException(422, "Bitte eine Farbe im Format #aabbcc angeben.")
        with tx("kunde", kid) as cur:
            _gate(cur, user)
            if farbe:
                cur.execute("UPDATE shop_farben SET name=%s, hex=%s, sort=%s WHERE id=%s RETURNING id", (data.name.strip(), data.hex, data.sort, _uuid(lid)))
            else:
                cur.execute("UPDATE shop_kategorien SET name=%s, sort=%s WHERE id=%s RETURNING id", (data.name.strip(), data.sort, _uuid(lid)))
            if not cur.fetchone():
                raise HTTPException(404, "Nicht gefunden.")
        return {"ok": True}

    def weg(lid: str, user: dict = Depends(require_inhaber)):
        kid = user["kunden_id"]
        with tx("kunde", kid) as cur:
            _gate(cur, user)
            cur.execute(f"DELETE FROM {tabelle} WHERE id=%s RETURNING schluessel", (_uuid(lid),))
            r = cur.fetchone()
            if not r:
                raise HTTPException(404, "Nicht gefunden.")
            if farbe:
                cur.execute("UPDATE shop_produkte SET farben = array_remove(farben, %s) WHERE kunden_id=%s", (r["schluessel"], kid))
            else:
                cur.execute("UPDATE shop_produkte SET kategorie = NULL WHERE kunden_id=%s AND kategorie=%s", (kid, r["schluessel"]))
        return {"ok": True}
    return neu, aendern, weg


for _tab, _farbe, _pfad in (("shop_kategorien", False, "kategorien"), ("shop_farben", True, "farben")):
    _n, _a, _w = _liste_aendern(_tab, _farbe)
    kunde.post(f"/{_pfad}", name=f"shop_{_pfad}_neu")(_n)
    kunde.put(f"/{_pfad}/{{lid}}", name=f"shop_{_pfad}_aendern")(_a)
    kunde.delete(f"/{_pfad}/{{lid}}", name=f"shop_{_pfad}_weg")(_w)


def _produkt_pruefen(cur, data: ProduktIn) -> dict:
    cur.execute("SELECT schluessel FROM shop_farben")
    farben = {r["schluessel"] for r in cur.fetchall()}
    cur.execute("SELECT schluessel FROM shop_kategorien")
    kats = {r["schluessel"] for r in cur.fetchall()}
    if data.kategorie and data.kategorie not in kats:
        raise HTTPException(422, "Diese Kategorie gibt es nicht.")
    if any(f not in farben for f in data.farben):
        raise HTTPException(422, "Eine gewählte Farbe gibt es nicht mehr. Bitte die Seite neu laden.")
    if data.personalisierbar and not 1 <= data.textmax <= 200:
        raise HTTPException(422, "Bei Artikeln mit Wunschtext bitte die höchste Zeichenzahl angeben (1 bis 200).")
    namen = [v.name.strip().lower() for v in data.varianten]
    if len(set(namen)) != len(namen):
        raise HTTPException(422, "Zwei Varianten heißen gleich. Bitte eindeutige Namen vergeben.")
    if data.aktion_preis is None and (data.aktion_vorher is not None or data.aktion_bis is not None):
        raise HTTPException(422, "Für den Aktionszeitraum bitte auch den Aktionspreis angeben.")
    if data.aktion_preis is not None and data.aktion_preis >= data.preis:
        raise HTTPException(422, "Der Aktionspreis muss niedriger sein als der normale Preis.")
    if data.aktion_vorher is not None and data.aktion_vorher < (data.aktion_preis or 0):
        raise HTTPException(422, "Der frühere Preis darf nicht unter dem Aktionspreis liegen.")
    tags = [re.sub(r"[^a-z0-9äöüß-]", "", t.lower())[:30] for t in data.tags]
    tags = [t for t in dict.fromkeys(tags) if t]
    if data.personalisierbar and "personalisiert" not in tags:
        tags.append("personalisiert")
    verwandt = [v for v in dict.fromkeys(data.verwandt) if shop.SCHLUESSEL.match(v)]
    return {"tags": tags, "verwandt": verwandt, "farben": list(dict.fromkeys(data.farben))}


def _varianten_speichern(cur, kid, pid, liste: list[VarianteIn]):
    cur.execute("SELECT id FROM shop_varianten WHERE produkt_id=%s", (pid,))
    alt = {str(x["id"]) for x in cur.fetchall()}
    behalten = set()
    for i, v in enumerate(liste):
        werte = (v.name.strip(), shop.cent(v.preis) if v.preis is not None else None, v.bestand, (i + 1) * 10)
        if v.id and v.id in alt:
            cur.execute("UPDATE shop_varianten SET name=%s, preis_cent=%s, bestand=%s, sort=%s WHERE id=%s", werte + (v.id,))
            behalten.add(v.id)
        else:
            cur.execute("INSERT INTO shop_varianten (kunden_id, produkt_id, name, preis_cent, bestand, sort) VALUES (%s,%s,%s,%s,%s,%s)", (kid, pid) + werte)
    for x in alt - behalten:
        cur.execute("DELETE FROM shop_varianten WHERE id=%s", (x,))


def _aktion_werte(data: ProduktIn):
    return (shop.cent(data.aktion_preis) if data.aktion_preis is not None else None, shop.cent(data.aktion_vorher) if data.aktion_vorher is not None else None, data.aktion_bis)


@kunde.post("/produkte")
def produkt_neu(data: ProduktIn, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    key = data.schluessel.strip() or shop.schluessel(data.name)
    if not shop.SCHLUESSEL.match(key):
        raise HTTPException(422, "Der Kurzname darf nur Kleinbuchstaben, Ziffern und Bindestriche enthalten.")
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        extra = _produkt_pruefen(cur, data)
        cur.execute("SELECT 1 FROM shop_produkte WHERE schluessel=%s", (key,))
        if cur.fetchone():
            raise HTTPException(409, "Diesen Kurznamen gibt es schon bei einem anderen Artikel.")
        cur.execute("""INSERT INTO shop_produkte (kunden_id, schluessel, name, kategorie, preis_cent, kurz, lang, material, masse, gewicht, farben, tags, verwandt, personalisierbar, textlabel, textmax, sort, aktiv, bestand, lieferzeit, aktion_preis_cent, aktion_vorher_cent, aktion_bis)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                    (kid, key, data.name.strip(), data.kategorie or None, shop.cent(data.preis), data.kurz.strip(), data.lang.strip(), data.material.strip(), data.masse.strip(),
                     data.gewicht.strip(), extra["farben"], extra["tags"], extra["verwandt"], data.personalisierbar, data.textlabel.strip() or None,
                     data.textmax if data.personalisierbar else 0, data.sort, data.aktiv, data.bestand, data.lieferzeit.strip()) + _aktion_werte(data))
        neu_id = cur.fetchone()["id"]
        _varianten_speichern(cur, kid, neu_id, data.varianten)
        return {"ok": True, "id": str(neu_id), "schluessel": key}


@kunde.put("/produkte/{pid}")
def produkt_aendern(pid: str, data: ProduktIn, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        extra = _produkt_pruefen(cur, data)
        cur.execute("""UPDATE shop_produkte SET name=%s, kategorie=%s, preis_cent=%s, kurz=%s, lang=%s, material=%s, masse=%s, gewicht=%s, farben=%s, tags=%s, verwandt=%s,
                              personalisierbar=%s, textlabel=%s, textmax=%s, sort=%s, aktiv=%s, bestand=%s, lieferzeit=%s,
                              aktion_preis_cent=%s, aktion_vorher_cent=%s, aktion_bis=%s WHERE id=%s RETURNING id""",
                    (data.name.strip(), data.kategorie or None, shop.cent(data.preis), data.kurz.strip(), data.lang.strip(), data.material.strip(), data.masse.strip(), data.gewicht.strip(),
                     extra["farben"], extra["tags"], extra["verwandt"], data.personalisierbar, data.textlabel.strip() or None, data.textmax if data.personalisierbar else 0, data.sort,
                     data.aktiv, data.bestand, data.lieferzeit.strip()) + _aktion_werte(data) + (_uuid(pid),))
        if not cur.fetchone():
            raise HTTPException(404, "Diesen Artikel gibt es nicht.")
        _varianten_speichern(cur, kid, _uuid(pid), data.varianten)
    return {"ok": True}


@kunde.post("/produkte/{pid}/kopie")
def produkt_kopieren(pid: str, user: dict = Depends(require_inhaber)):
    """Legt eine Kopie als Entwurf an (ohne Bilder, ohne Aktionspreis). Varianten und Texte werden übernommen."""
    kid = user["kunden_id"]
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("SELECT * FROM shop_produkte WHERE id=%s", (_uuid(pid),))
        q = cur.fetchone()
        if not q:
            raise HTTPException(404, "Diesen Artikel gibt es nicht.")
        basis, n = q["schluessel"][:50] + "-kopie", 1
        key = basis
        while True:
            cur.execute("SELECT 1 FROM shop_produkte WHERE schluessel=%s", (key,))
            if not cur.fetchone():
                break
            n += 1
            key = f"{basis}-{n}"
        cur.execute("""INSERT INTO shop_produkte (kunden_id, schluessel, name, kategorie, preis_cent, kurz, lang, material, masse, gewicht, farben, tags, verwandt, personalisierbar, textlabel, textmax, sort, aktiv, bestand, lieferzeit)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,false,%s,%s) RETURNING id""",
                    (kid, key, (q["name"] + " (Kopie)")[:120], q["kategorie"], q["preis_cent"], q["kurz"], q["lang"], q["material"], q["masse"], q["gewicht"], q["farben"], q["tags"], q["verwandt"],
                     q["personalisierbar"], q["textlabel"], q["textmax"], q["sort"], q["bestand"], q["lieferzeit"]))
        neu_id = cur.fetchone()["id"]
        cur.execute("SELECT name, preis_cent, bestand, sort FROM shop_varianten WHERE produkt_id=%s", (q["id"],))
        for v in cur.fetchall():
            cur.execute("INSERT INTO shop_varianten (kunden_id, produkt_id, name, preis_cent, bestand, sort) VALUES (%s,%s,%s,%s,%s,%s)", (kid, neu_id, v["name"], v["preis_cent"], v["bestand"], v["sort"]))
        return {"ok": True, "id": str(neu_id), "schluessel": key}


class ImportIn(BaseModel):
    text: str = Field(max_length=200000)


def _import_zeilen(text: str, kats: set) -> tuple[list[dict], list[str]]:
    """Liest eingefügte Zeilen: Name;Preis;Kategorie;Kurztext;Bestand;Lieferzeit (Trennzeichen Semikolon oder Tab, erste Zeile darf eine Kopfzeile sein)."""
    gut, fehler = [], []
    for nr, zeile in enumerate([z for z in text.replace("\r", "").split("\n")], 1):
        if not zeile.strip():
            continue
        teile = [t.strip() for t in (zeile.split("\t") if "\t" in zeile else zeile.split(";"))] + [""] * 6
        name, preis, kat, kurz, bestand, lieferzeit = teile[:6]
        if nr == 1 and name.lower() in ("name", "artikel", "bezeichnung") and not re.match(r"^\d", preis):
            continue
        try:
            wert = float(preis.replace("€", "").replace(" ", "").replace(".", "").replace(",", ".")) if re.search(r",\d{1,2}$", preis.replace("€", "").strip()) else float(preis.replace("€", "").replace(",", ".").strip())
        except ValueError:
            fehler.append(f"Zeile {nr}: Preis „{preis}“ nicht lesbar.")
            continue
        if not name or len(name) > 120 or not 0 <= wert <= 100000:
            fehler.append(f"Zeile {nr}: Name fehlt oder zu lang, oder Preis außerhalb von 0 bis 100.000 €.")
            continue
        key = shop.schluessel(kat) if kat else ""
        if kat and key not in kats:
            fehler.append(f"Zeile {nr}: Kategorie „{kat}“ gibt es nicht (bitte erst unter Kategorien anlegen oder das Feld leer lassen).")
            continue
        if bestand and not bestand.isdigit():
            fehler.append(f"Zeile {nr}: Bestand „{bestand}“ ist keine ganze Zahl (leer = unbegrenzt).")
            continue
        gut.append({"name": name, "preis_cent": shop.cent(wert), "kategorie": key or None, "kurz": kurz[:400], "bestand": int(bestand) if bestand else None, "lieferzeit": lieferzeit[:120]})
    return gut, fehler


@kunde.post("/produkte-import")
def produkte_import(data: ImportIn, pruefen: bool = False, user: dict = Depends(require_inhaber)):
    """Artikel aus einer eingefügten Liste anlegen (immer als Entwurf, ohne Bilder). Mit ?pruefen=true wird nur geprüft."""
    kid = user["kunden_id"]
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("SELECT schluessel FROM shop_kategorien")
        kats = {x["schluessel"] for x in cur.fetchall()}
        zeilen, fehler = _import_zeilen(data.text, kats)
        if len(zeilen) > 200:
            raise HTTPException(422, "Bitte höchstens 200 Artikel auf einmal importieren.")
        if fehler or pruefen:
            return {"ok": not fehler, "gelesen": len(zeilen), "fehler": fehler, "angelegt": 0}
        cur.execute("SELECT schluessel FROM shop_produkte")
        belegt = {x["schluessel"] for x in cur.fetchall()}
        for z in zeilen:
            basis = shop.schluessel(z["name"])[:55] or "artikel"
            key, n = basis, 1
            while key in belegt:
                n += 1
                key = f"{basis}-{n}"
            belegt.add(key)
            cur.execute("""INSERT INTO shop_produkte (kunden_id, schluessel, name, kategorie, preis_cent, kurz, bestand, lieferzeit, aktiv)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,false)""", (kid, key, z["name"], z["kategorie"], z["preis_cent"], z["kurz"], z["bestand"], z["lieferzeit"]))
        audit(cur, user, "shop_import", kid, {"anzahl": len(zeilen)})
    return {"ok": True, "gelesen": len(zeilen), "fehler": [], "angelegt": len(zeilen)}


def autostorno_lauf() -> int:
    """Storniert unbezahlte PayPal-Bestellungen, die älter sind als die eingestellte Frist (nur bei Betrieben, die das eingeschaltet haben). Bucht Bestand, Gutschein und Rabattcode zurück und schreibt der Kundschaft."""
    with tx("system") as cur:
        cur.execute("""SELECT b.*, k.firma FROM shop_bestellungen b JOIN shop_einstellungen e ON e.kunden_id=b.kunden_id AND e.aktiv AND e.autostorno_tage IS NOT NULL
                       JOIN kunden k ON k.id=b.kunden_id
                       WHERE b.status IN ('eingegangen','bestaetigt') AND b.zahlungsart='paypal' AND b.bezahlt_am IS NULL AND b.summe_cent - b.gutschein_cent > 0
                         AND b.erstellt_am < now() - make_interval(days => e.autostorno_tage) LIMIT 200""")
        faellig = cur.fetchall()
    for b in faellig:
        with tx("system") as cur:
            cur.execute("""UPDATE shop_bestellungen SET status='storniert', notiz = trim(both E'\n' from coalesce(notiz,'') || E'\nAutomatisch storniert: keine Zahlung innerhalb der Frist.') WHERE id=%s AND status IN ('eingegangen','bestaetigt') RETURNING *""", (b["id"],))
            neu = cur.fetchone()
            if not neu:
                continue
            _storno_zurueck(b["kunden_id"], b, cur)      # E09: Rückbuchung in derselben Transaktion wie der Statuswechsel
            ids = push.kunde(cur, b["kunden_id"])
        push.senden(ids, "Bestellung automatisch storniert", f"{b['ref']} ({b['name']}): keine Zahlung eingegangen.", "/app#shop", "bestellung")
        m = shop.status_mail("storniert", dict(neu), b["firma"])
        if m and EMAIL_RE.match(b["email"] or ""):
            sd.kundenmail(b["kunden_id"], b["email"], m[0], m[1] + "\n\nHinweis: Wir konnten bis zum Ablauf der Frist keinen Zahlungseingang feststellen. Falls Sie bereits gezahlt haben, melden Sie sich bitte kurz bei uns.", art="bestellung")
    return len(faellig)


@kunde.delete("/produkte/{pid}")
def produkt_weg(pid: str, user: dict = Depends(require_inhaber)):
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("DELETE FROM shop_produkte WHERE id=%s RETURNING id", (_uuid(pid),))
        if not cur.fetchone():
            raise HTTPException(404, "Diesen Artikel gibt es nicht.")
    return {"ok": True}


async def _roh_bild(request: Request) -> bytes:
    try:
        if int(request.headers.get("content-length") or 0) > shop.BILD_MAX_BYTES + 1024:
            raise HTTPException(413, "Das Bild ist zu groß (höchstens 600 KB). Bitte verkleinern.")
    except ValueError:
        raise HTTPException(400, "Ungültige Anfrage.")
    return (await request.body())[:shop.BILD_MAX_BYTES + 1]


@kunde.post("/produkte/{pid}/bilder")
def bild_hoch(pid: str, alt: str = "", roh: bytes = Depends(_roh_bild), user: dict = Depends(require_inhaber)):
    """Ein Bild als WebP im Body (der Browser schneidet es vorher auf 4:3 zu und wandelt es um)."""
    kid = user["kunden_id"]
    rate_limit("shop-bild:" + str(kid), 120, 3600)
    if len(roh) > shop.BILD_MAX_BYTES:
        raise HTTPException(413, "Das Bild ist zu groß (höchstens 600 KB). Bitte verkleinern.")
    try:
        typ, sauber = fotos.pruefen(roh)
    except fotos.FotoFehler as e:
        raise HTTPException(400, str(e))
    if typ != "image/webp":
        raise HTTPException(400, "Bitte ein WebP-Bild hochladen. Der Browser wandelt es normalerweise selbst um.")
    masse = shop.webp_masse(sauber)
    if not masse or not (200 <= masse[0] <= 3000 and 150 <= masse[1] <= 3000):
        raise HTTPException(400, "Das Bild muss zwischen 200 und 3000 Pixel breit sein.")
    with tx("kunde", kid) as cur:
        _gate(cur, user)
        cur.execute("SELECT 1 FROM shop_produkte WHERE id=%s", (_uuid(pid),))
        if not cur.fetchone():
            raise HTTPException(404, "Diesen Artikel gibt es nicht.")
        cur.execute("SELECT count(*) AS n, coalesce(sum(groesse),0) AS s FROM shop_bilder WHERE produkt_id=%s", (pid,))
        a = cur.fetchone()
        if a["n"] >= shop.BILD_MAX_JE_ARTIKEL:
            raise HTTPException(409, f"Mehr als {shop.BILD_MAX_JE_ARTIKEL} Bilder je Artikel sind nicht möglich.")
        cur.execute("SELECT coalesce(sum(groesse),0) AS s FROM shop_bilder")
        if int(cur.fetchone()["s"]) + len(sauber) > shop.BILD_SPEICHER_JE_KUNDE:
            raise HTTPException(413, "Der Bilder-Speicher ist voll. Bitte nicht benötigte Bilder löschen.")
        cur.execute("INSERT INTO shop_bilder (kunden_id, produkt_id, daten, groesse, w, h, alt, sort) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                    (kid, pid, sauber, len(sauber), masse[0], masse[1], alt.strip()[:200], a["n"] * 10 + 10))
        bid = str(cur.fetchone()["id"])
        cur.execute("UPDATE shop_produkte SET geaendert_am=now() WHERE id=%s", (pid,))
    return {"ok": True, "id": bid}


@kunde.get("/bilder/{bid}")
def bild_ansehen(bid: str, user: dict = Depends(require_inhaber)):
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("SELECT daten FROM shop_bilder WHERE id=%s", (_uuid(bid),))
        r = cur.fetchone()
    if not r:
        raise HTTPException(404, "Nicht gefunden.")
    return Response(bytes(r["daten"]), media_type="image/webp", headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"})


@kunde.put("/bilder/{bid}")
def bild_aendern(bid: str, data: BildIn, user: dict = Depends(require_inhaber)):
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("UPDATE shop_bilder SET alt=%s, sort=%s WHERE id=%s RETURNING produkt_id", (data.alt.strip(), data.sort, _uuid(bid)))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Nicht gefunden.")
        cur.execute("UPDATE shop_produkte SET geaendert_am=now() WHERE id=%s", (r["produkt_id"],))
    return {"ok": True}


@kunde.delete("/bilder/{bid}")
def bild_weg(bid: str, user: dict = Depends(require_inhaber)):
    with tx("kunde", user["kunden_id"]) as cur:
        _gate(cur, user)
        cur.execute("DELETE FROM shop_bilder WHERE id=%s RETURNING produkt_id", (_uuid(bid),))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "Nicht gefunden.")
        cur.execute("UPDATE shop_produkte SET geaendert_am=now() WHERE id=%s", (r["produkt_id"],))
    return {"ok": True}


def _storno_zurueck(kid, alt: dict, cur=None):
    """Gibt bei einer Stornierung zurück: Gutschein-Guthaben, Bestand (Artikel und Varianten) und die Einlösung des Rabattcodes.
    Mit `cur` läuft die Rückbuchung in derselben Transaktion wie der Statuswechsel (E09): entweder beides oder nichts."""
    if cur is None:
        with tx("system") as c2:
            return _storno_zurueck(kid, alt, c2)
    if alt["gutschein_id"] and alt["gutschein_cent"]:
        cur.execute("UPDATE website_gutscheine SET eingeloest = greatest(0, eingeloest - %s) WHERE id=%s AND kunden_id=%s", (alt["gutschein_cent"] / 100, alt["gutschein_id"], kid))
    cur.execute("""UPDATE shop_produkte p SET bestand = p.bestand + x.n FROM (SELECT produkt_schluessel, sum(menge) AS n FROM shop_positionen WHERE bestellung_id=%s AND variante_id IS NULL GROUP BY produkt_schluessel) x
                   WHERE p.kunden_id=%s AND p.schluessel=x.produkt_schluessel AND p.bestand IS NOT NULL""", (alt["id"], kid))
    cur.execute("""UPDATE shop_varianten v SET bestand = v.bestand + x.n FROM (SELECT variante_id, sum(menge) AS n FROM shop_positionen WHERE bestellung_id=%s AND variante_id IS NOT NULL GROUP BY variante_id) x
                   WHERE v.kunden_id=%s AND v.id=x.variante_id AND v.bestand IS NOT NULL""", (alt["id"], kid))
    if alt["rabatt_id"]:
        cur.execute("UPDATE shop_rabattcodes SET eingeloest = greatest(0, eingeloest - 1) WHERE id=%s AND kunden_id=%s", (alt["rabatt_id"], kid))


@kunde.put("/bestellungen/{bid}")
def bestellung_aendern(bid: str, data: BestellungIn, bg: BackgroundTasks, user: dict = Depends(require_inhaber)):
    kid = user["kunden_id"]
    if data.status not in shop.STATI:
        raise HTTPException(422, "Unbekannter Status.")
    with tx("system") as cur:      # eine Transaktion für Statuswechsel und Rückbuchung (E09); Mandant über kunden_id erzwungen
        _gate(cur, user)
        cur.execute("SELECT * FROM shop_bestellungen WHERE id=%s AND kunden_id=%s FOR UPDATE", (_uuid(bid), kid))
        alt = cur.fetchone()
        if not alt:
            raise HTTPException(404, "Diese Bestellung gibt es nicht.")
        if alt["status"] == "storniert" and data.status != "storniert":
            raise HTTPException(409, "Eine stornierte Bestellung lässt sich nicht wieder öffnen. Bitte eine neue Bestellung anlegen lassen.")
        if data.status == "abholbereit" and alt["lieferart"] != "abholung":
            raise HTTPException(409, "„Abholbereit“ gibt es nur bei Abholung.")
        if data.status == "versendet" and alt["lieferart"] != "versand":
            raise HTTPException(409, "„Versendet“ gibt es nur bei Versand.")
        cur.execute("""UPDATE shop_bestellungen SET status=%s, sendungsnummer=%s, abholtermin=%s, notiz=%s,
                              bezahlt_am = CASE WHEN %s = 'bezahlt' AND bezahlt_am IS NULL THEN now() ELSE bezahlt_am END WHERE id=%s RETURNING *""",
                    (data.status, data.sendungsnummer.strip() or None, data.abholtermin.strip() or None, data.notiz.strip() or None, data.status, alt["id"]))
        neu = cur.fetchone()
        cur.execute("SELECT firma FROM kunden WHERE id=%s", (kid,))
        firma = cur.fetchone()["firma"]
        audit(cur, user, "shop_bestellung", kid, {"ref": alt["ref"], "status": data.status})
        if data.status == "storniert" and alt["status"] != "storniert":
            _storno_zurueck(kid, alt, cur)
    gesendet = False
    if data.mail and data.status != alt["status"]:
        m = shop.status_mail(data.status, dict(neu), firma)
        if m:
            ok, _via = sd.kundenmail(kid, neu["email"], m[0], m[1], art="bestellung")
            gesendet = ok
            if not ok:
                raise HTTPException(502, "Der Status ist gespeichert, aber die Mail an die Kundin oder den Kunden ging nicht raus. Bitte per Hand melden.")
    return {"ok": True, "mail": gesendet}
