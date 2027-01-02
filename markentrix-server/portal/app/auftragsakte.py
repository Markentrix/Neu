"""A01/A05/A10: Auftragsakte je Kunde (Sicht auf vorhandene Daten, keine zweite Akte), Blockadenliste und Vertragsende-Prüfung.
Es wird nichts kopiert oder neu gespeichert: jede Information kommt aus ihrer maßgeblichen Tabelle. Fehlende oder widersprüchliche Verknüpfungen werden als Hinweis ausgegeben.
Blockaden sind eine Live-Abfrage, keine Aufgaben: gelöste Ursachen verschwinden von selbst, es entstehen keine Dubletten."""
import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from .db import tx
from .security import darf_bereich, require_admin

router = APIRouter(prefix="/api/admin")

QUELLEN = {
    "Kunde und Stammdaten": "kunden", "Lead, Setter, Closer": "leads / kunden.closer_id / kunden.vertriebspartner_id", "Übergabe Vertrieb": "kunden_uebergabe (Bestand), umsetzungsuebergaben (Umsetzung)",
    "Angebot und Zusage": "belege (art=angebot)", "Leistungen und Laufzeit": "buchungen", "Verbindlicher Umfang": "buchung_umfang (+ buchung_umfang_staende)",
    "Änderungen": "buchung_aenderungen", "Aufgaben": "aufgaben", "Freigaben und Versionen": "kundenfreigaben", "Qualitätsprüfung": "qualitaetspruefungen",
    "Rechnungen und Zahlungen": "belege (art=rechnung), beleg_zahlungen", "Zugänge": "kunden_zugaenge (nur Metadaten)", "Beendigung": "buchungen.beendet_*, kunden.loeschauftrag",
}


def _id(x) -> str:
    try:
        return str(uuid.UUID(str(x)))
    except ValueError:
        raise HTTPException(404, "Nicht gefunden.")


def akte(cur, kid: str, user: dict) -> dict:
    cur.execute("SELECT id, kundennummer, firma, status, closer_id, vertriebspartner_id, loeschung_rest, loeschauftrag IS NOT NULL AS hat_loeschauftrag FROM kunden WHERE id=%s", (kid,))
    k = cur.fetchone()
    if not k:
        raise HTTPException(404, "Kunde nicht gefunden.")
    hinweise: list[dict] = []

    def hinweis(code, text, stufe="hinweis"):
        hinweise.append({"code": code, "text": text, "stufe": stufe})

    cur.execute("SELECT id, status FROM leads WHERE kunden_id=%s", (kid,))
    leads = cur.fetchall()
    cur.execute("SELECT name FROM vertriebspartner WHERE id=%s", (k["vertriebspartner_id"],)) if k["vertriebspartner_id"] else None
    setter = cur.fetchone()["name"] if k["vertriebspartner_id"] else None
    closer = None
    if k["closer_id"]:
        cur.execute("SELECT name FROM vertriebspartner WHERE id=%s", (k["closer_id"],))
        r = cur.fetchone()
        closer = r["name"] if r else None
    if not leads:
        hinweis("kein_lead", "Zu diesem Kunden ist kein Lead verknüpft (Altbestand oder direkt angelegt).")
    if not k["vertriebspartner_id"] and not k["closer_id"]:
        hinweis("kein_vertrieb", "Weder Setter noch Closer zugeordnet.")

    from .umsetzung import aktueller, verwaist
    uebergabe = aktueller(cur, kid)
    for v in [x for x in verwaist(cur) if str(x["kunden_id"]) == str(kid)]:
        hinweis("verantwortlicher_verwaist", f"Verantwortlicher von Auftrag {v['auftrag_nr']} ({v['verantwortlich_name']}) ist nicht mehr aktiv oder nicht mehr voll berechtigt.", "blockiert")
    cur.execute("SELECT 1 FROM kunden_uebergabe WHERE kunden_id=%s", (kid,))
    alte_uebergabe = cur.fetchone() is not None
    if not uebergabe:
        hinweis("keine_umsetzungsuebergabe", "Keine Umsetzungsübergabe vorhanden" + (" (nur die Gesprächsübergabe aus dem Vertrieb)." if alte_uebergabe else "."))
    elif not uebergabe["verantwortlich_id"] and not uebergabe["verantwortlich_name"]:
        hinweis("kein_verantwortlicher", "Kein Projektverantwortlicher festgelegt.", "blockiert")
    cur.execute("SELECT * FROM umsetzung_rueckfragen WHERE kunden_id=%s ORDER BY gestellt_am", (kid,))
    rueckfragen = cur.fetchall()

    cur.execute("SELECT id, nummer, status, datum, netto_cent, angebot_inhalt FROM belege WHERE kunden_id=%s AND art='angebot' ORDER BY datum DESC", (kid,))
    angebote = cur.fetchall()
    cur.execute("""SELECT b.id, b.produkt_code, b.status, b.beginn, b.ende, b.ende_geplant, b.kuendigung_erklaert_am, b.wirksam_am, b.beendet_grund, b.beendet_am, u.version AS umfang_version, u.bestaetigt_am, u.pruefbeduerftig, u.pruefhinweis
                   FROM buchungen b LEFT JOIN buchung_umfang u ON u.buchung_id=b.id WHERE b.kunden_id=%s ORDER BY b.beginn NULLS LAST""", (kid,))
    buchungen = cur.fetchall()
    aktive = [b for b in buchungen if b["status"] in ("beauftragt", "in_einrichtung", "aktiv", "pausiert")]
    for b in aktive:
        if b["umfang_version"] is None:
            hinweis("umfang_fehlt", f"Für „{b['produkt_code']}“ ist kein Leistungsumfang erfasst (prüfbedürftig).")
        elif not b["bestaetigt_am"]:
            hinweis("umfang_unbestaetigt", f"Der Umfang für „{b['produkt_code']}“ ist noch nicht bestätigt.")
    if aktive and not any(a["status"] == "angenommen" for a in angebote):
        hinweis("kein_angenommenes_angebot", "Aktive Leistungen, aber kein angenommenes Angebot hinterlegt (Altbestand oder mündlich beauftragt?).")
    from .auftragsumfang import abrechnung_status
    for b in buchungen:
        if b["ende_geplant"] and not b["wirksam_am"] and b["status"] in ("beauftragt", "in_einrichtung", "aktiv", "pausiert"):
            ab = abrechnung_status(cur, b["id"])
            b["abrechnung_folge"] = ab
            hinweis("kuendigung_geplant", f"„{b['produkt_code']}“ ist zum {b['ende_geplant']:%d.%m.%Y} gekündigt und läuft bis dahin weiter." + (f" Abrechnung: {ab['offen']} Folgeschritt(e) noch offen." if ab["offen"] else ""), "hinweis")
    cur.execute("SELECT * FROM buchung_aenderungen WHERE kunden_id=%s ORDER BY erstellt_am DESC LIMIT 50", (kid,))
    aenderungen = cur.fetchall()
    cur.execute("SELECT id, titel, zustaendig, faellig_am, status, quelle, buchung_id, vorlage_status FROM aufgaben WHERE kunden_id=%s ORDER BY status, faellig_am NULLS LAST LIMIT 200", (kid,))
    aufgaben = cur.fetchall()
    cur.execute("SELECT id, titel, art, status, version, vorgaenger_id, angefragt_am, entschieden_am, entschieden_name FROM kundenfreigaben WHERE kunden_id=%s ORDER BY angefragt_am DESC LIMIT 50", (kid,))
    freigaben = cur.fetchall()
    cur.execute("SELECT id, art, titel, status, ausnahme_grund FROM qualitaetspruefungen WHERE kunden_id=%s ORDER BY erstellt_am DESC", (kid,))
    qualitaet = cur.fetchall()
    cur.execute("SELECT id, art, bezeichnung, eigentuemer, berechtigung, kostentraeger, bei_vertragsende, uebergabe_status, erneuerung_am FROM kunden_zugaenge WHERE kunden_id=%s", (kid,))
    zugaenge = cur.fetchall()
    widerspruch = [f for f in freigaben if f["status"] == "freigegeben" and any(g["vorgaenger_id"] == f["id"] for g in freigaben)]
    for f in widerspruch:
        hinweis("freigabe_ueberholt", f"Die Freigabe „{f['titel']}“ (Version {f['version']}) ist durch eine neuere Version überholt.")

    finanzen = None
    if darf_bereich(user, "finanzen"):
        cur.execute("""SELECT count(*) FILTER (WHERE status IN ('gestellt','versendet','bezahlt')) AS anzahl, coalesce(sum(netto_cent) FILTER (WHERE status IN ('gestellt','versendet','bezahlt')),0) AS netto,
                              coalesce(sum(brutto_cent - coalesce(bezahlt_cent,0)) FILTER (WHERE status IN ('gestellt','versendet')),0) AS offen
                       FROM belege WHERE kunden_id=%s AND art='rechnung' AND storno_von IS NULL""", (kid,))
        finanzen = cur.fetchone()
        if angebote and any(a["status"] == "angenommen" for a in angebote) and not finanzen["anzahl"]:
            hinweis("angebot_ohne_rechnung", "Angenommenes Angebot, aber noch keine Rechnung.")
    else:
        finanzen = {"verborgen": True, "hinweis": "Finanzdaten nur mit Berechtigung „Finanzen“."}
    return {"kunde": {"id": k["id"], "kundennummer": k["kundennummer"], "firma": k["firma"], "status": k["status"]},
            "vertrieb": {"setter": setter, "closer": closer, "leads": leads}, "umsetzungsuebergabe": uebergabe, "rueckfragen": rueckfragen, "angebote": angebote, "leistungen": buchungen,
            "aenderungen": aenderungen, "aufgaben": aufgaben, "freigaben": freigaben, "qualitaet": qualitaet, "zugaenge": zugaenge, "finanzen": finanzen,
            "hinweise": hinweise, "massgebliche_quellen": QUELLEN}


@router.get("/kunden/{kid}/auftragsakte")
def auftragsakte(kid: str, user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        return akte(cur, _id(kid), user)


def blockaden_ermitteln(cur) -> list[dict]:
    heute = date.today()
    out: list[dict] = []

    def add(kid, firma, code, text, zustaendig, aktion, dringlich):
        out.append({"kunden_id": kid, "firma": firma, "code": code, "text": text, "zustaendig": zustaendig or "nicht festgelegt", "naechste_aktion": aktion, "dringlichkeit": dringlich})

    cur.execute("""SELECT k.id, k.firma FROM kunden k WHERE k.status IN ('onboarding','aktiv','pausiert')
                   AND EXISTS (SELECT 1 FROM buchungen b WHERE b.kunden_id=k.id AND b.status IN ('beauftragt','in_einrichtung','aktiv'))
                   AND (NOT EXISTS (SELECT 1 FROM umsetzungsuebergaben u WHERE u.kunden_id=k.id)
                        OR EXISTS (SELECT 1 FROM umsetzungsuebergaben u WHERE u.kunden_id=k.id AND u.status<>'abgeschlossen' AND u.verantwortlich_id IS NULL AND coalesce(u.verantwortlich_name,'')=''))""")
    for r in cur.fetchall():
        add(r["id"], r["firma"], "kein_verantwortlicher", "Aktive Leistung ohne Projektverantwortlichen.", None, "Projektverantwortlichen festlegen (Umsetzung → übernehmen oder zuweisen).", "hoch")
    from .abhaengigkeiten import entfallen
    for e in entfallen(cur):
        add(e["kunden_id"], e["firma"], "voraussetzung_entfallen", f"Aufgabe „{e['titel']}“ ist erledigt, aber: " + " ".join(f["text"] for f in e["fehlt"]), None, "Voraussetzung wiederherstellen oder Aufgabe wieder öffnen.", "hoch")
    from . import freigabestand
    for f in freigabestand.klaerfaelle(cur):
        cur.execute("SELECT k.firma FROM kunden k WHERE k.id=%s AND k.status IN ('onboarding','aktiv','pausiert')", (f["kunden_id"],))
        k = cur.fetchone()
        if k:
            grund = "ohne Zuordnung zu einem Auftrag" if not f["buchung_id"] else "ohne festgehaltenen Versionsstand"
            add(f["kunden_id"], k["firma"], "freigabe_klaerung", f"Bestandsfreigabe „{f['titel']}“ {grund}: sie schaltet keine Leistung frei. Erneute Freigabe einholen.", None, "Freigabe dem Auftrag zuordnen bzw. neu anfragen.", "mittel")
    from .umsetzung import unzugeordnet, verwaist
    for v in verwaist(cur):
        add(v["kunden_id"], v["firma"], "verantwortlicher_verwaist", f"Verantwortlicher ({v['verantwortlich_name']}) von Auftrag {v['auftrag_nr']} ist nicht mehr aktiv oder nicht mehr voll berechtigt.", None, "Neuen Projektverantwortlichen festlegen (Umsetzung → zuweisen, nur Volladmins).", "hoch")
    cur.execute("""SELECT l.kunden_id, k.firma, l.zustaendig, l.periode, l.naechster_schritt, count(*) OVER (PARTITION BY l.kunden_id) AS n FROM leistung_luecken l JOIN kunden k ON k.id=l.kunden_id
                   WHERE l.status='offen' AND k.status IN ('onboarding','aktiv','pausiert') ORDER BY l.periode""")
    gesehen = set()
    for r in cur.fetchall():
        if r["kunden_id"] in gesehen:
            continue
        gesehen.add(r["kunden_id"])
        add(r["kunden_id"], r["firma"], "leistungsluecke", f"{r['n']} Leistungsperiode(n) ohne Aufgabe (älteste: {r['periode']}).", r["zustaendig"], r["naechster_schritt"] + " (Admin → Leistungslücken).", "mittel")
    for x in unzugeordnet(cur):
        add(x["kunden_id"], x["firma"], "leistung_ohne_auftrag", f"Leistung „{x['produkt']}“ ist keinem Auftrag zugeordnet, der Kunde hat mehrere Aufträge.", None, "Leistung einem Auftrag zuordnen (Umsetzung → Leistung zuordnen).", "hoch")
    cur.execute("""SELECT u.kunden_id, k.firma, u.angebot_nummer, u.zustaendig, u.frist FROM angebot_uebernahmen u JOIN kunden k ON k.id=u.kunden_id WHERE u.status='offen'""")
    for r in cur.fetchall():
        add(r["kunden_id"], r["firma"], "angebot_uebernahme", f"Angenommenes Angebot {r['angebot_nummer']} ist noch nicht in die Umsetzung übernommen (Frist {r['frist']:%d.%m.%Y}).", r["zustaendig"], "Angebot einem Auftrag und Leistungen zuordnen (Admin → Angebotsübernahmen).", "hoch" if r["frist"] < heute else "mittel")
    cur.execute("""SELECT q.kunden_id, k.firma, q.an_name, q.an_typ, q.gestellt_am FROM umsetzung_rueckfragen q JOIN kunden k ON k.id=q.kunden_id WHERE q.status='offen'""")
    for r in cur.fetchall():
        alter = (heute - r["gestellt_am"].date()).days
        add(r["kunden_id"], r["firma"], "rueckfrage_offen", f"Rückfrage an {r['an_typ']} seit {alter} Tag(en) offen.", r["an_name"] or r["an_typ"], "Rückfrage beantworten.", "hoch" if alter >= 3 else "mittel")
    cur.execute("""SELECT f.kunden_id, k.firma, f.titel, f.angefragt_am FROM kundenfreigaben f JOIN kunden k ON k.id=f.kunden_id WHERE f.status='wartet'""")
    for r in cur.fetchall():
        alter = (heute - r["angefragt_am"].date()).days
        if alter >= 3:
            add(r["kunden_id"], r["firma"], "freigabe_wartet", f"Kundenfreigabe „{r['titel']}“ wartet seit {alter} Tagen.", "Kunde", "Beim Kunden nachfassen.", "hoch" if alter >= 7 else "mittel")
    cur.execute("""SELECT a.kunden_id, k.firma, count(*) AS n, min(a.faellig_am) AS aelteste, max(a.zustaendig) AS z FROM aufgaben a JOIN kunden k ON k.id=a.kunden_id
                   WHERE a.status='offen' AND a.faellig_am < current_date GROUP BY a.kunden_id, k.firma""")
    for r in cur.fetchall():
        add(r["kunden_id"], r["firma"], "aufgaben_ueberfaellig", f"{r['n']} überfällige Aufgabe(n), älteste seit {r['aelteste']}.", r["z"], "Überfällige Aufgaben abarbeiten oder neu terminieren.", "mittel")
    cur.execute("""SELECT b.kunden_id, k.firma, b.produkt_code FROM buchungen b JOIN kunden k ON k.id=b.kunden_id
                   WHERE b.status IN ('beauftragt','in_einrichtung','aktiv') AND NOT EXISTS (SELECT 1 FROM buchung_umfang u WHERE u.buchung_id=b.id AND u.bestaetigt_am IS NOT NULL)""")
    for r in cur.fetchall():
        add(r["kunden_id"], r["firma"], "umfang_unbestaetigt", f"Leistung „{r['produkt_code']}“ ohne bestätigten Umfang.", None, "Umfang prüfen und bestätigen.", "niedrig")
    cur.execute("""SELECT q.kunden_id, k.firma, q.titel FROM qualitaetspruefungen q JOIN kunden k ON k.id=q.kunden_id WHERE q.status='offen' AND q.erstellt_am < now() - interval '3 days'""")
    for r in cur.fetchall():
        add(r["kunden_id"], r["firma"], "qualitaet_offen", f"Qualitätsprüfung „{r['titel']}“ ist seit Tagen offen.", None, "Prüfung abschließen.", "mittel")
    cur.execute("""SELECT id, firma FROM kunden WHERE loeschung_rest IS NOT NULL AND loeschung_rest <> '{}'::jsonb AND loeschung_rest <> '[]'::jsonb AND loeschung_rest <> 'null'::jsonb""")
    for r in cur.fetchall():
        add(r["id"], r["firma"], "loeschung_rest", "Löschung nicht vollständig abgeschlossen.", None, "Löschprüfung öffnen (/api/admin/loeschpruefung).", "hoch")
    rang = {"hoch": 0, "mittel": 1, "niedrig": 2}
    return sorted(out, key=lambda x: (rang[x["dringlichkeit"]], x["firma"]))


@router.get("/blockaden")
def blockaden(user: dict = Depends(require_admin)):
    with tx("admin") as cur:
        liste = blockaden_ermitteln(cur)
    eigene = (user.get("name") or user.get("email") or "").lower()
    return {"anzahl": len(liste), "hoch": sum(1 for b in liste if b["dringlichkeit"] == "hoch"), "liste": liste[:200],
            "meine": [b for b in liste if eigene and eigene in (b["zustaendig"] or "").lower()][:50],
            "hinweis": "Live-Abfrage: erledigte Ursachen verschwinden automatisch. Abwesenheit von Admins wird nicht erfasst; Vertretung über Umsetzung → zuweisen."}


@router.get("/kunden/{kid}/vertragsende-pruefung")
def vertragsende(kid: str, user: dict = Depends(require_admin)):
    """Checkliste vor Beendigung: was ist offen, was bleibt erhalten, welche Zugänge brauchen eine Übergabe. Ändert nichts."""
    kid = _id(kid)
    with tx("admin") as cur:
        cur.execute("SELECT firma FROM kunden WHERE id=%s", (kid,))
        if not cur.fetchone():
            raise HTTPException(404, "Kunde nicht gefunden.")
        cur.execute("SELECT id, produkt_code, status, ende, ende_geplant FROM buchungen WHERE kunden_id=%s AND status NOT IN ('gekuendigt','beendet')", (kid,))
        laufend = cur.fetchall()
        from .auftragsumfang import abrechnung_status
        for b in laufend:
            b["abrechnung_folge"] = abrechnung_status(cur, b["id"]) if b["ende_geplant"] else None
        cur.execute("SELECT count(*) AS n FROM aufgaben WHERE kunden_id=%s AND status='offen'", (kid,))
        aufg = cur.fetchone()["n"]
        cur.execute("SELECT count(*) AS n FROM kundenfreigaben WHERE kunden_id=%s AND status='wartet'", (kid,))
        frei = cur.fetchone()["n"]
        cur.execute("""SELECT coalesce(sum(brutto_cent - coalesce(bezahlt_cent,0)),0) AS c FROM belege WHERE kunden_id=%s AND art='rechnung' AND storno_von IS NULL AND status IN ('gestellt','versendet')""", (kid,))
        offen_cent = int(cur.fetchone()["c"]) if darf_bereich(user, "finanzen") else None
        cur.execute("SELECT id, art, bezeichnung, bei_vertragsende, uebergabe_status FROM kunden_zugaenge WHERE kunden_id=%s", (kid,))
        zug = cur.fetchall()
        cur.execute("SELECT count(*) AS n FROM provisionen WHERE kunden_id=%s AND status IN ('berechnet','freigegeben')", (kid,))
        prov = cur.fetchone()["n"]
    offen_z = [z for z in zug if z["uebergabe_status"] == "offen" and z["bei_vertragsende"] in ("uebergeben", "entziehen")]
    unklar = [z for z in zug if z["bei_vertragsende"] == "unklar"]
    schritte = []
    if laufend:
        schritte.append(f"{len(laufend)} laufende Leistung(en): je Leistung beenden (nur die betroffene wird gestoppt).")
    offene_abr = sum(b["abrechnung_folge"]["offen"] for b in laufend if b["abrechnung_folge"])
    if offene_abr:
        schritte.append(f"{offene_abr} Abrechnungsschritt(e) sind noch offen: Rechnungspläne mit festen Positionen passen sich nicht automatisch an.")
    if aufg:
        schritte.append(f"{aufg} offene Aufgabe(n) der beendeten Leistung werden mit Vermerk geschlossen, die anderen bleiben.")
    if frei:
        schritte.append(f"{frei} Kundenfreigabe(n) warten noch: klären oder zurückziehen.")
    if offen_z or unklar:
        schritte.append(f"Zugänge: {len(offen_z)} Übergabe/Entzug offen, {len(unklar)} ohne festgelegtes Vorgehen.")
    if offen_cent:
        schritte.append("Offene Forderungen bleiben bestehen und werden nicht gelöscht.")
    return {"laufende_leistungen": laufend, "offene_aufgaben": aufg, "wartende_freigaben": frei, "offene_forderung_cent": offen_cent, "offene_provisionen": prov,
            "zugaenge_offen": offen_z, "zugaenge_unklar": unklar, "schritte": schritte,
            "bleibt_erhalten": "Rechnungen, Zahlungen, Provisionen, Freigabenachweise, Umfangsstände, Änderungen und Prüfungen bleiben als Nachweis erhalten; Löschung läuft nur über die eigene, bestätigte Löschfunktion.",
            "hinweis": "Reine Prüfung, es wird nichts geändert."}
