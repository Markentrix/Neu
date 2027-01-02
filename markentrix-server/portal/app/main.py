from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

import os

from . import berechtigungen, config, db, einarbeitung_auswertung, einarbeitung_stillstand, jobs, mailer, verzeichnis, wartung
from .routes_admin import router as admin_router
from .routes_auth import router as auth_router
from .routes_kunde import router as kunde_router
from .routes_kundenwerkzeuge import router as kundenwerkzeuge_router
from .routes_diagramme import router as diagramme_router
from .routes_websites import router as websites_router
from .routes_verwaltung import router as verwaltung_router
from .routes_einstellungen import router as einstellungen_router
from .routes_vertrieb import router as vertrieb_router
from .routes_2fa import router as zweifaktor_router
from .routes_public import router as public_router
from . import routes_ablaeufe, routes_kontakte, routes_mailfreigabe, routes_postfach, routes_suche, routes_ustva, routes_signatur, routes_zeit, routes_ausgaben, routes_kundengesundheit, routes_zeitleiste, routes_loginprotokoll, routes_mailverlauf, routes_kundenservice, routes_leadmerge, routes_kundenbild, routes_terminvorschlag, routes_agb, routes_paketverwaltung, routes_eigeneseite, routes_vertriebfluss, kalenderabo, routes_dsgvo, routes_funnel, tipps, visitenkarte
from .routes_onboarding import router as onboarding_router
from .routes_vertriebqualitaet import router as vqual_router
from .routes_pakete import router as pakete_router
from .routes_wert import router as wert_router
from .routes_hilfe import router as hilfe_router
from .routes_provision import router as provision_router, vertrieb_router as provision_vertrieb_router
from .routes_team import router as team_router, admin_router as team_admin_router
from .routes_avv import router as avv_router, kunde_router as avv_kunde_router
from .routes_uav import router as uav_router, kunde_router as uav_kunde_router
from .routes_domains import router as domains_router
from .routes_freigabelink import router as freigabelink_router
from .routes_offboarding import router as offboarding_router
from .routes_zusammenarbeit import router as zus_router, kunde_router as zus_kunde_router
from .routes_websitecheck import router as wcheck_router
from .routes_folgemails import router as folge_router
from .routes_buchung import herkunft_erlaubt, router as buchung_router
from .routes_kalender import router as kalender_router
from . import routes_kalender_plus
from .routes_sitedienste import admin as site_admin_router
from .routes_webupload import router as webupload_router
from .routes_sitedienste import kunde as site_kunde_router
from .routes_sitedienste import router as site_router
from .routes_siteapi import router as siteapi_router
from .routes_vertriebsplus import router as vertriebsplus_router
from .routes_vertriebwerkzeuge import router as vertriebwerkzeuge_router
from .routes_nutzung import router as nutzung_router
from .routes_leadangebot import router as leadangebot_router, oeffentlich as angebot_oeffentlich_router
from .routes_system import router as system_router
from .routes_loginlink import router as loginlink_router
from .routes_passkey import router as passkey_router
from .ersteswoche import router as ersteswoche_router
from .routes_zahlung import router as zahlung_router
from .routes_fruehwarnung import router as fruehwarnung_router
from . import abhaengigkeiten, auftragsumfang, umsetzung, qualitaet, zugaenge, geldarten, auftragsakte, routes_abnahme, routes_sla, routes_datenpanne, routes_gobd, routes_mailqualitaet, routes_kundenrechnung, routes_planvertrag, routes_teilrechnung
from . import bankverbindung, closerablauf, rollenfuehrung, partnersatz, routes_closerverteilung, kundenstimmen, verpflichtung, demo, ki_wissen, mailtest, spielregeln, tagesbericht, startcheck, textbausteine, vertriebsfeedback, wochenuebersicht, erinnerungsautomat, routes_vertriebsteam, routes_braucht_mich, routes_monatsabschluss, leadsbulk_plus, naechsterschritt, closeruebergabe, routes_shopquittung, routes_shoprechnung, routes_gutscheinmanuell, funneldoi, routes_betroffene, routes_partnerrechnung, vertretung, routes_bewerbung, routes_pruefung, routes_ansicht, routes_partnerloeschen, routes_eignung, videolink, preisaenderung, routes_aktuelles, routes_gespraechsbogen, routes_leitfaeden, routes_rollen, routes_zusammenfassung, routes_betriebplus, routes_abrechnungsklaerung, routes_angebotsuebernahme, routes_shop, routes_galerie, routes_plattformstatus, routes_status, routes_leadsteuerung, routes_leadtermin, routes_rangliste, routes_referenzseite, routes_umfrage, routes_vertragportal, routes_vertraege
from .routes_push import router as push_router
from .routes_dashboard import router as dashboard_router
from .routes_telefon import router as telefon_router
from .routes_leistungsfreigabe import router as leistungsfreigabe_router
from .routes_vorlagen import router as vorlagen_router
from .routes_buchungsvorlagen import router as buchungsvorlagen_router
from .routes_kundenampel import router as kundenampel_router
from .angebotserinnerung import router as angebotserinnerung_router
from .angebotsgrund import router as angebotsgrund_router
from .vertriebangebot import router as vertriebangebot_router
from .routes_wissen import kunde as wissen_kunde_router
from .routes_wissen import router as wissen_router
from .routes_werkzeuge import router as werkzeuge_router
from .routes_leadimport import router as leadimport_router
from .routes_mitarbeiter import router as mitarbeiter_router
from .routes_briefing import router as brief_router, kunde_router as brief_kunde_router
from .routes_angebotsinhalte import router as ang_router, kunde_router as ang_kunde_router
from .routes_aufgaben import router as aufgaben_router, kunde_router as aufgaben_kunde_router
from .routes_angebotsplus import router as angebotsplus_router
from .routes_belegexport import router as belegexport_router
from .routes_belege import router as belege_router, kunde_router as belege_kunde_router


@asynccontextmanager
async def lifespan(app):
    db.open_pool()
    if os.environ.get("PORTAL_JOBS", "1") != "0":
        jobs.starten()
    yield
    jobs.stoppen()
    db.close_pool()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


FORMULAR_PFADE = ("/api/public/buchung/absagen", "/api/public/buchung/verschieben", "/api/public/abmelden")


@app.middleware("http")
async def schutz(request: Request, call_next):
    mailer.ADMIN_AKTION.set(request.url.path.startswith("/api/admin/"))   # Mails aus Admin-Aktionen kommen von der persönlichen Adresse des Inhabers
    # Buchungs-Baustein auf der eigenen Website (markentrix.de): nur die Buchungs-Schnittstellen sind für freigegebene Seiten offen
    herkunft = request.headers.get("origin")
    baustein = bool(herkunft and request.url.path.startswith("/api/public/buchung") and not request.url.path.endswith(("/absagen", "/verschieben"))
                    and await run_in_threadpool(herkunft_erlaubt, herkunft))
    cors = {"Access-Control-Allow-Origin": herkunft, "Vary": "Origin", "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type, X-MK", "Access-Control-Max-Age": "600"} if baustein else {}
    if baustein and request.method == "OPTIONS":
        return Response(status_code=204, headers=cors)
    # Änderungen nur von der eigenen Seite aus (zusätzlich zu SameSite-Cookie)
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.url.path.startswith("/api/") and not request.url.path.startswith("/api/webhook/"):
        # /api/webhook/… wird von fremden Diensten (Stripe, Telefon-Assistent) aufgerufen und prüft Signatur bzw. Geheimnis selbst
        # Seiten mit normalem HTML-Formular (Absage-Link, Abmelden aus Mails) können die Kopfzeile nicht senden; sie sind durch ihren Token geschützt, die Herkunftsprüfung gilt weiter
        if request.headers.get("x-mk") != "1" and request.url.path not in FORMULAR_PFADE:
            return JSONResponse({"detail": "Ungültige Anfrage."}, status_code=403)
        origin = request.headers.get("origin")
        # Wegen „Referrer-Policy: no-referrer“ senden Browser bei HTML-Formularen als Herkunft „null“: für die Formularseiten zulassen, außer der Browser meldet fremde Herkunft
        if origin == "null" and request.url.path in FORMULAR_PFADE and request.headers.get("sec-fetch-site", "same-origin") in ("same-origin", "none"):
            origin = None
        if origin and not baustein and urlparse(origin).netloc != urlparse(config.BASE_URL).netloc and urlparse(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Ungültige Herkunft."}, status_code=403)
    pause = await run_in_threadpool(wartung.sperrt, request.url.path) if request.url.path.startswith("/api/") else None
    if pause:
        return JSONResponse({"detail": pause, "wartung": True}, status_code=503, headers={"Retry-After": "300"})
    r = await call_next(request)
    r.headers.update(cors)
    if "Content-Security-Policy" not in r.headers:   # einzelne Seiten (Funnel mit Messung) setzen eine eigene, erweiterte Richtlinie
        r.headers["Content-Security-Policy"] = CSP
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "no-referrer"
    if not (r.headers.get("Cache-Control", "").startswith("public,") and request.url.path.startswith("/siteapi/api/")):   # nur der öffentliche Shop-Katalog darf zwischengespeichert werden
        r.headers["Cache-Control"] = "no-store"
    r.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"   # Portal ist nicht öffentlich: nicht in Suchmaschinen aufnehmen
    if config.COOKIE_SECURE:
        r.headers["Strict-Transport-Security"] = "max-age=31536000"
    return r


@app.exception_handler(StarletteHTTPException)
async def http_fehler(request: Request, exc: StarletteHTTPException):
    """Wie üblich {"detail": …}. Für die Website-Dienste (/site/…) bekommen auch Fehler die Herkunfts-Kopfzeile, sonst kann das Skript der Website den Text nicht lesen."""
    kopf = dict(exc.headers or {})
    if request.url.path.startswith("/site/") and request.headers.get("origin"):
        kopf.update({"Access-Control-Allow-Origin": request.headers["origin"], "Vary": "Origin"})
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=kopf)


@app.exception_handler(Exception)
async def unbehandelt(request: Request, exc: Exception):
    """Unerwartete Fehler: nicht nur 500 zeigen, sondern mit Erklärung und Lösungsvorschlag als Alarm ins Protokoll (Fehlerhilfe; je Pfad und Fehlerart höchstens alle 10 Minuten)."""
    import logging
    logging.getLogger("uvicorn.error").exception("Unbehandelter Fehler bei %s", request.url.path, exc_info=exc)
    from . import fehlerhilfe
    nr = fehlerhilfe.melden("portal", exc, sperre_von="portal:" + request.url.path[:60], titel="Fehler im Portal: " + request.method + " " + request.url.path[:120], sperre_sek=600)
    return JSONResponse({"detail": f"Interner Fehler. Der Fehler wurde protokolliert (Fehler-Nr. {nr})."}, status_code=500)


@app.get("/healthz")
def healthz():
    return PlainTextResponse("ok")


app.include_router(auth_router)
app.include_router(kunde_router)
app.include_router(kundenwerkzeuge_router)
app.include_router(diagramme_router)
app.include_router(routes_kundenbild.router)
app.include_router(routes_leadmerge.router)
app.include_router(routes_kundenservice.router)
app.include_router(routes_mailverlauf.router)
app.include_router(routes_loginprotokoll.router)
app.include_router(routes_kundengesundheit.router)
app.include_router(routes_zeitleiste.router)
app.include_router(routes_ausgaben.router)
app.include_router(routes_ablaeufe.router)
app.include_router(routes_zeit.router)
app.include_router(routes_kontakte.router)
app.include_router(routes_postfach.router)
app.include_router(routes_suche.router)
app.include_router(routes_mailfreigabe.router)
app.include_router(routes_ustva.router)
app.include_router(routes_signatur.router)
app.include_router(routes_signatur.oeffentlich)
app.include_router(admin_router)
app.include_router(websites_router)
app.include_router(verwaltung_router)
app.include_router(einstellungen_router)
app.include_router(vertrieb_router)
app.include_router(zweifaktor_router)
app.include_router(public_router)
app.include_router(onboarding_router)
app.include_router(belege_router)
app.include_router(angebotsplus_router)
app.include_router(belegexport_router)
app.include_router(belege_kunde_router)
app.include_router(offboarding_router)
app.include_router(zus_router)
app.include_router(zus_kunde_router)
app.include_router(aufgaben_router)
app.include_router(wcheck_router)
app.include_router(folge_router)
app.include_router(buchung_router)
app.include_router(kalender_router)
app.include_router(routes_kalender_plus.router)
app.include_router(routes_kalender_plus.oeffentlich)
app.include_router(site_router)
app.include_router(siteapi_router)
app.include_router(routes_shop.public)
app.include_router(routes_shop.kunde)
app.include_router(routes_galerie.public)
app.include_router(routes_galerie.kunde)
app.include_router(routes_aktuelles.public)
app.include_router(routes_aktuelles.kunde)
app.include_router(site_kunde_router)
app.include_router(site_admin_router)
app.include_router(webupload_router)
app.include_router(vertriebsplus_router)
app.include_router(vertriebwerkzeuge_router)
app.include_router(leadangebot_router)
app.include_router(nutzung_router)
app.include_router(angebot_oeffentlich_router)
app.include_router(system_router)
app.include_router(loginlink_router)
app.include_router(passkey_router)
app.include_router(ersteswoche_router)
app.include_router(zahlung_router)
app.include_router(fruehwarnung_router)
app.include_router(routes_betriebplus.admin)
app.include_router(routes_abrechnungsklaerung.router)
app.include_router(routes_angebotsuebernahme.router)
app.include_router(routes_betriebplus.kunde)
app.include_router(routes_status.kunde)
app.include_router(routes_status.public)
app.include_router(routes_plattformstatus.public)
app.include_router(routes_plattformstatus.admin)
app.include_router(routes_vertraege.router)
app.include_router(routes_vertraege.vertrieb)
app.include_router(routes_vertragportal.kunde)
app.include_router(routes_umfrage.kunde)
app.include_router(routes_referenzseite.public)
app.include_router(routes_rangliste.vertrieb)
app.include_router(routes_rangliste.admin)
app.include_router(routes_referenzseite.admin)
app.include_router(routes_eigeneseite.router)
app.include_router(routes_paketverwaltung.router)
app.include_router(routes_agb.router)
app.include_router(routes_terminvorschlag.router)
app.include_router(routes_umfrage.admin)
app.include_router(partnersatz.admin)
app.include_router(partnersatz.vertrieb)
app.include_router(bankverbindung.vertrieb)
app.include_router(bankverbindung.admin)
app.include_router(kundenstimmen.kunde)
app.include_router(kundenstimmen.admin)
app.include_router(kundenstimmen.public)
app.include_router(routes_leadsteuerung.router)
app.include_router(routes_leadtermin.router)
app.include_router(routes_gespraechsbogen.admin)
app.include_router(routes_gespraechsbogen.vertrieb)
app.include_router(routes_zusammenfassung.admin)
app.include_router(routes_zusammenfassung.vertrieb)
app.include_router(routes_leitfaeden.admin)
app.include_router(routes_leitfaeden.vertrieb)
app.include_router(routes_eignung.vertrieb)
app.include_router(routes_eignung.admin)
app.include_router(routes_partnerloeschen.router)
app.include_router(routes_ansicht.router)
app.include_router(ki_wissen.router)
app.include_router(demo.router)
app.include_router(mailtest.router)
app.include_router(spielregeln.admin)
app.include_router(spielregeln.vertrieb)
app.include_router(verpflichtung.vertrieb)
app.include_router(verpflichtung.admin)
app.include_router(tagesbericht.admin)
app.include_router(startcheck.router)
app.include_router(textbausteine.admin)
app.include_router(textbausteine.vertrieb)
app.include_router(vertriebsfeedback.admin)
app.include_router(vertriebsfeedback.vertrieb)
app.include_router(wochenuebersicht.admin)
app.include_router(erinnerungsautomat.admin)
app.include_router(routes_vertriebsteam.admin)
app.include_router(routes_braucht_mich.admin)
app.include_router(routes_monatsabschluss.admin)
app.include_router(leadsbulk_plus.admin)
app.include_router(naechsterschritt.router)
app.include_router(closeruebergabe.router)
app.include_router(closerablauf.router)
app.include_router(rollenfuehrung.router)
app.include_router(routes_closerverteilung.router)
app.include_router(routes_closerverteilung.admin)
app.include_router(routes_closerverteilung.auswertung_router)
app.include_router(closeruebergabe.admin)
app.include_router(routes_shopquittung.kunde)
app.include_router(routes_shoprechnung.kunde)
app.include_router(routes_gutscheinmanuell.kunde)
app.include_router(funneldoi.router)
app.include_router(routes_betroffene.kunde)
app.include_router(routes_partnerrechnung.vertrieb)
app.include_router(routes_partnerrechnung.admin)
app.include_router(vertretung.router)
app.include_router(routes_bewerbung.public)
app.include_router(routes_bewerbung.admin)
app.include_router(routes_pruefung.vertrieb)
app.include_router(routes_pruefung.admin)
app.include_router(routes_teilrechnung.router)
app.include_router(routes_kundenrechnung.router)
app.include_router(routes_mailqualitaet.router)
app.include_router(routes_sla.router)
app.include_router(routes_datenpanne.router)
app.include_router(wartung.public)
app.include_router(wartung.admin)
app.include_router(berechtigungen.router)
app.include_router(verzeichnis.router)
app.include_router(einarbeitung_auswertung.router)
app.include_router(einarbeitung_stillstand.router)
app.include_router(routes_gobd.router)
app.include_router(routes_abnahme.admin)
app.include_router(auftragsumfang.router)
app.include_router(abhaengigkeiten.router)
app.include_router(umsetzung.router)
app.include_router(umsetzung.vertrieb_router)
app.include_router(qualitaet.router)
app.include_router(zugaenge.router)
app.include_router(geldarten.router)
app.include_router(auftragsakte.router)
app.include_router(routes_abnahme.kunde)
app.include_router(routes_planvertrag.router)
app.include_router(videolink.admin)
app.include_router(videolink.vertrieb)
app.include_router(routes_rollen.admin)
app.include_router(routes_rollen.vertrieb)
app.include_router(routes_vertragportal.vertrieb)
app.include_router(preisaenderung.admin)
app.include_router(preisaenderung.public)
app.include_router(push_router)
app.include_router(dashboard_router)
app.include_router(telefon_router)
app.include_router(vorlagen_router)
app.include_router(buchungsvorlagen_router)
app.include_router(kundenampel_router)
app.include_router(angebotserinnerung_router)
app.include_router(angebotsgrund_router)
app.include_router(vertriebangebot_router)
app.include_router(wissen_router)
app.include_router(leistungsfreigabe_router)
app.include_router(wissen_kunde_router)
app.include_router(werkzeuge_router)
app.include_router(leadimport_router)
app.include_router(mitarbeiter_router)
app.include_router(brief_router)
app.include_router(brief_kunde_router)
app.include_router(ang_router)
app.include_router(ang_kunde_router)
app.include_router(aufgaben_kunde_router)
app.include_router(avv_router)
app.include_router(uav_router)
app.include_router(domains_router)
app.include_router(freigabelink_router)
app.include_router(avv_kunde_router)
app.include_router(uav_kunde_router)
app.include_router(team_router)
app.include_router(team_admin_router)
app.include_router(hilfe_router)
app.include_router(wert_router)
app.include_router(pakete_router)
app.include_router(vqual_router)
app.include_router(provision_router)
app.include_router(provision_vertrieb_router)
app.include_router(routes_funnel.public)
app.include_router(routes_funnel.admin)
app.include_router(routes_funnel.kunde)
app.include_router(routes_dsgvo.public)
app.include_router(routes_dsgvo.admin)
app.include_router(tipps.kunde)
app.include_router(tipps.admin)
app.include_router(kalenderabo.vertrieb)
app.include_router(kalenderabo.public)
app.include_router(visitenkarte.router)
app.include_router(routes_vertriebfluss.router)
app.include_router(routes_vertriebfluss.admin)


def seite(name):
    return lambda: FileResponse(config.STATIC_DIR / name, media_type="text/html")


app.get("/", include_in_schema=False)(seite("login.html"))
app.get("/app", include_in_schema=False)(seite("kunde.html"))
app.get("/teilen", include_in_schema=False)(seite("teilen.html"))
app.get("/admin", include_in_schema=False)(seite("admin.html"))
app.get("/vertrieb", include_in_schema=False)(seite("vertrieb.html"))
app.get("/einladung", include_in_schema=False)(seite("einladung.html"))
app.get("/buchen", include_in_schema=False)(seite("buchen.html"))
app.get("/angebot", include_in_schema=False)(seite("angebot.html"))
app.get("/signatur", include_in_schema=False)(seite("signatur.html"))
app.get("/termin", include_in_schema=False)(seite("termin.html"))
app.get("/freigabe", include_in_schema=False)(seite("freigabe.html"))
app.get("/anmelden", include_in_schema=False)(seite("anmelden.html"))
app.get("/bewerbung", include_in_schema=False)(seite("bewerbung.html"))
@app.get("/f/{slug}", include_in_schema=False)
def funnel_seite(slug: str):
    return routes_funnel.seite_antwort(slug)


app.get("/datenschutz-anfrage", include_in_schema=False)(seite("dsgvo.html"))
app.get("/impressum", include_in_schema=False)(seite("recht.html"))
app.get("/datenschutz", include_in_schema=False)(seite("recht.html"))
# Kurzbefehle beim langen Drücken auf das App-Symbol (Android). Je Rolle andere Ziele; die Seite wählt die passende Datei über ?r=
_KURZBEFEHLE = {
    "vertrieb": [("Heute", "Rückrufe und Termine", "/vertrieb#heute"), ("Anruf-Modus", "Nächster Lead", "/vertrieb#anrufen"), ("Leads", "Alle Leads", "/vertrieb#leads")],
    "kunde": [("Heute", "Was steht an", "/app#heute"), ("Anfragen", "Neue Anfragen", "/app#anfragen"), ("Freigaben", "Beiträge freigeben", "/app#freigaben"), ("Nachrichten", "Ans Team schreiben", "/app#nachrichten")],
    "admin": [("Mein Tag", "Was heute ansteht", "/admin#meintag"), ("Leads", "Alle Leads", "/admin#leads"), ("Nachrichten", "Postfach", "/admin#postfach"), ("Freigaben", "Wartende Freigaben", "/admin#freigaben")],
}


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest(r: str = ""):
    import json
    daten = json.loads((config.STATIC_DIR / "manifest.webmanifest").read_text("utf-8"))
    if r in _KURZBEFEHLE:
        daten["shortcuts"] = [{"name": n, "short_name": n, "description": d, "url": u, "icons": [{"src": "/static/icons/icon-192.png", "sizes": "192x192", "type": "image/png"}]} for n, d, u in _KURZBEFEHLE[r]]
    return Response(json.dumps(daten, ensure_ascii=False), media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    return FileResponse(config.STATIC_DIR / "sw.js", media_type="text/javascript", headers={"Service-Worker-Allowed": "/"})


app.mount("/static", StaticFiles(directory=config.STATIC_DIR), name="static")
