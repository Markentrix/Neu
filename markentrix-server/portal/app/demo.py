"""Demo-Konten mit Beispieldaten: ein Demo-Kunde (alle Module an, Anfragen, Termine, Aufgaben) und ein Demo-Vertriebler mit Leads in allen Phasen.
Alles trägt „DEMO – “ im Namen, hat keine Anmeldedaten (nur über „Ansehen als“ erreichbar), wird nie abgerechnet und lässt sich mit einem Klick wieder entfernen."""
from fastapi import APIRouter, Depends, HTTPException

from . import onboarding
from .db import tx
from .security import audit, require_voll

router = APIRouter(prefix="/api/admin/demo")
PRAEFIX = "DEMO – "
KUNDE_MAIL = "demo-kunde@example.invalid"
VERTRIEB_MAIL = "demo-vertrieb@example.invalid"

ANFRAGEN = (("Max Mustermann", "website", "neu", "Bitte um Rückruf wegen Reifenwechsel."), ("Sabine Probe", "chat", "neu", "Wann habt ihr Samstag geöffnet?"),
            ("Jan Test", "website", "in_bearbeitung", "Angebot für Klimaservice gewünscht."), ("Lena Beispiel", "telefon", "beantwortet", "Termin für den TÜV nächste Woche?"),
            ("Tim Demo", "email", "erledigt", "Danke für die schnelle Hilfe, alles erledigt."), ("Werbe Mail", "email", "spam", "Günstige Backlinks für Ihre Website!"))
TERMINE = ((1, "Reifenwechsel Max Mustermann", "bestaetigt"), (2, "TÜV-Vorführung Lena Beispiel", "geplant"), (4, "Klimaservice Jan Test", "geplant"), (-3, "Ölwechsel Tim Demo", "erledigt"))
# (Firma, Branche, Ort, Status, Temperatur, Wiedervorlage in Tagen, Notiz, Aktivitäten (art, Text, ergebnis))
LEADS = (("Bäckerei Sonnenschein", "Bäckerei", "Celle", "neu", "warm", 1, "Neu aus der Liste, noch nicht angerufen.", ()),
         ("Elektro Muster GmbH", "Elektro", "Celle", "kontaktiert", "warm", 2, "Telefonisch nicht erreicht, später nochmal.", (("anruf", "Nicht erreicht, Mailbox.", "nicht_erreicht"),)),
         ("Friseursalon Haarscharf", "Friseur", "Hannover", "antwort", "heiss", 0, "Inhaberin hat zurückgeschrieben, möchte Infos.", (("antwort", "„Klingt interessant, rufen Sie mich morgen an.“", None),)),
         ("Kfz Werkstatt Demo", "Kfz", "Celle", "termin", "heiss", 3, "Erstgespräch vereinbart.", (("anruf", "Gespräch mit dem Inhaber, Interesse an Terminbuchung.", "interesse"), ("termin", "Erstgespräch per Video vereinbart.", None))),
         ("Fitness Test Studio", "Fitness", "Braunschweig", "angebot", "heiss", 5, "Angebot liegt vor, Rückmeldung offen.", (("termin", "Erstgespräch geführt.", None), ("notiz", "Angebot geschickt, Entscheidung in einer Woche.", None))),
         ("Malerbetrieb Pinsel", "Maler", "Celle", "kontaktiert", "kalt", None, "Kein Bedarf im Moment.", (("anruf", "Kein Interesse aktuell, in drei Monaten wieder melden.", "kein_interesse"),)),
         ("Tischlerei Holzwurm", "Tischler", "Gifhorn", "verloren", "kalt", None, "Hat schon einen Dienstleister.", (("anruf", "Hat bereits einen Anbieter.", "kein_interesse"), ("statuswechsel", "kontaktiert → verloren", None))),
         ("Autohaus Beispielstadt", "Kfz", "Wolfsburg", "neu", "warm", 4, "Empfehlung eines Kunden.", ()))


def _vorhanden(cur) -> dict:
    cur.execute("SELECT id FROM kunden WHERE firma LIKE %s ORDER BY erstellt_am LIMIT 1", (PRAEFIX + "%",))
    k = cur.fetchone()
    cur.execute("SELECT id FROM vertriebspartner WHERE name LIKE %s ORDER BY erstellt_am LIMIT 1", (PRAEFIX + "%",))
    p = cur.fetchone()
    return {"vorhanden": bool(k or p), "kunden_id": str(k["id"]) if k else None, "vertriebspartner_id": str(p["id"]) if p else None}


def anlegen(cur) -> dict:
    if _vorhanden(cur)["vorhanden"]:
        raise HTTPException(409, "Die Demo-Daten gibt es schon. Bitte zuerst entfernen, wenn sie neu angelegt werden sollen.")
    cur.execute("""INSERT INTO kunden (firma, ansprechpartner, email, telefon, branche, strasse, plz, ort, status, referenzkunde, paket_code)
                   VALUES (%s,'Erika Beispiel',%s,'0511 000000','Kfz-Werkstatt','Musterweg 1','29221','Celle','aktiv',true,'KI_ONE') RETURNING id""", (PRAEFIX + "Autohaus Beispiel GmbH", KUNDE_MAIL))
    kid = cur.fetchone()["id"]
    cur.execute("INSERT INTO kunden_module (kunden_id, modul_code, aktiv) SELECT %s, code, true FROM module ON CONFLICT (kunden_id, modul_code) DO UPDATE SET aktiv=true", (kid,))
    onboarding.anlegen(cur, kid)
    cur.execute("INSERT INTO benutzer (email, name, rolle, kunden_id, kunden_rolle, aktiv) VALUES (%s,'Erika Beispiel','kunde',%s,'inhaber',true)", (KUNDE_MAIL, kid))
    for name, quelle, status, text in ANFRAGEN:
        cur.execute("INSERT INTO anfragen (kunden_id, name, kontakt, nachricht, quelle, status) VALUES (%s,%s,'demo@example.invalid',%s,%s,%s)", (kid, name, text, quelle, status))
    for tage, titel, status in TERMINE:
        cur.execute("""INSERT INTO termine (kunden_id, titel, beginn, ende, kontakt_name, status)
                       VALUES (%s,%s,date_trunc('day', now()) + make_interval(days=>%s) + interval '10 hours', date_trunc('day', now()) + make_interval(days=>%s) + interval '11 hours','Demo Person',%s)""", (kid, titel, tage, tage, status))
    cur.execute("INSERT INTO aufgaben (kunden_id, titel, quelle, faellig_am) VALUES (%s,%s,'manuell', current_date), (%s,%s,'manuell', current_date + 2)",
                (kid, PRAEFIX + "Kunden zurückrufen", kid, PRAEFIX + "Angebot nachfassen"))
    cur.execute("INSERT INTO vertriebspartner (name, firma, email, telefon, status, notiz) VALUES (%s,'Demo Vertrieb',%s,'0511 111111','aktiv','Demo-Konto zum Ansehen und Üben') RETURNING id", (PRAEFIX + "Vera Vertrieb", VERTRIEB_MAIL))
    pid = cur.fetchone()["id"]
    cur.execute("INSERT INTO benutzer (email, name, rolle, vertriebspartner_id, aktiv) VALUES (%s,'Vera Vertrieb','vertrieb',%s,true)", (VERTRIEB_MAIL, pid))
    for i, (firma, branche, ort, status, temp, wv, notiz, akt) in enumerate(LEADS):
        cur.execute("""INSERT INTO leads (firma, ansprechpartner, email, telefon, branche, plz, ort, quelle, status, temperatur, wiedervorlage_am, vertriebspartner_id, loeschen_nach, notiz)
                       VALUES (%s,'Demo Person','demo@example.invalid',%s,%s,'29221',%s,'manuell',%s,%s, CASE WHEN %s::int IS NULL THEN NULL ELSE current_date + %s::int END,%s, current_date + 30, %s) RETURNING id""",
                    (PRAEFIX + firma, f"0511 5550{i:03d}", branche, ort, status, temp, wv, wv, pid, notiz))
        lid = cur.fetchone()["id"]
        for art, text, erg in akt:
            cur.execute("INSERT INTO lead_aktivitaeten (lead_id, art, inhalt, von, ergebnis) VALUES (%s,%s,%s,'Vera Vertrieb',%s)", (lid, art, text, erg))
    return {"kunden_id": str(kid), "vertriebspartner_id": str(pid), "leads": len(LEADS), "anfragen": len(ANFRAGEN)}


def entfernen(cur) -> dict:
    cur.execute("DELETE FROM leads WHERE firma LIKE %s", (PRAEFIX + "%",)); leads = cur.rowcount
    cur.execute("DELETE FROM vertriebspartner WHERE name LIKE %s", (PRAEFIX + "%",)); partner = cur.rowcount
    cur.execute("DELETE FROM kunden WHERE firma LIKE %s", (PRAEFIX + "%",)); kunden = cur.rowcount
    return {"leads": leads, "vertriebler": partner, "kunden": kunden}


@router.get("")
def stand(user: dict = Depends(require_voll)):
    with tx("admin") as cur:
        return _vorhanden(cur)


@router.post("")
def anlegen_route(user: dict = Depends(require_voll)):
    with tx("system") as cur:
        r = anlegen(cur)
        audit(cur, user, "demo_angelegt", None, r)
    return r


@router.delete("")
def entfernen_route(user: dict = Depends(require_voll)):
    with tx("system") as cur:
        r = entfernen(cur)
        audit(cur, user, "demo_entfernt", None, r)
    return r
