"""Q2–Q4: Abrechnung beachtet Leistungsbeginn/-ende; Nachberechnung nur nach Klärung; Festpläne bei Leistungsende gesperrt bis zur überprüfbaren Entscheidung (echtes PostgreSQL)."""
import os, sys, time, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from datetime import date, timedelta
from fastapi import HTTPException
from app import db, abo, abrechnungsklaerung as ak, auftragsumfang as au, einstellungen
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:500])
db.open_pool()
sfx = str(int(time.time()) + 3600)
voll = {"email": "chef@test.de", "id": None, "rolle": "admin", "admin_rechte": None, "name": "Chef"}
heute = date.today(); m0 = heute.replace(day=1)
def mplus(d, n): return abo.monate_addieren(d, n)
def _q(sql_, par=()):
    with db.tx("system") as c:
        c.execute(sql_, par)
        try: return c.fetchall()
        except Exception: return []
with db.tx("system") as cur:
    einstellungen.schreiben(cur, "firma", {"name": "Markentrix", "inhaber": "Christian Wien", "strasse": "Teststr. 1", "plz": "29221", "ort": "Celle", "email": "info@markentrix.de", "kleinunternehmer": False, "mwst_satz": 19, "steuernummer": "12/345/67890"})
    cur.execute("SELECT code, name FROM produkte WHERE code IN (SELECT produkt_code FROM produkt_preise) ORDER BY code LIMIT 2"); pr = cur.fetchall()
def kunde(n):
    return _q("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'aktiv') RETURNING id", (f"Q2 {n} {sfx}", f"q2{n}{sfx}@probe.de"))[0]["id"]
def buchung(kid, code, cent, beginn, ende=None, geplant=None, status="aktiv"):
    return _q("""INSERT INTO buchungen (kunden_id, produkt_code, status, monatlich_cent, beginn, ende, ende_geplant, wirksam_am) VALUES (%s,%s,%s,%s,%s,%s,%s, CASE WHEN %s IN ('gekuendigt','beendet') THEN now() END) RETURNING id""",
              (kid, code, status, cent, beginn, ende, geplant, status))[0]["id"]
def plan(kid, start, n=1, aus=True, pos=None):
    return _q("INSERT INTO abrechnungsplaene (kunden_id, titel, intervall_monate, aus_buchungen, positionen, naechste_am) VALUES (%s,%s,%s,%s,%s::jsonb,%s) RETURNING *", (kid, "Plan", n, aus, json.dumps(pos or []), start))[0]
def pos_(p):
    with db.tx("admin") as c2: return abo._positionen(c2, p)
if True:
    A, B = pr[0]["code"], pr[1]["code"]
    # --- Q2: Beginn/Ende
    k1 = kunde(1); start = mplus(m0, 1)
    buchung(k1, A, 10000, m0 - timedelta(days=90))                                 # läuft unverändert
    buchung(k1, B, 5000, mplus(m0, 5))                                              # beginnt erst in 5 Monaten
    p1 = plan(k1, start)
    ps = pos_(p1)
    chk("Q2: Leistung mit Beginn in der Zukunft wird nicht berechnet", len(ps) == 1 and ps[0]["preis_cent"] == 10000 and ps[0]["menge"] == 1, ps)
    chk("Q2: laufende Leistung unverändert (Text ohne Zusatz)", ps[0]["text"].endswith("– monatlich"), ps)
    k2 = kunde(2)
    buchung(k2, A, 10000, m0 - timedelta(days=90)); buchung(k2, B, 4000, mplus(m0, 1) + timedelta(days=10))
    p2 = plan(k2, mplus(m0, 1), 3)
    ps = pos_(p2)
    chk("Q2: Beginn innerhalb eines mehrmonatigen Zeitraums: nur Monate ab Beginn (voller Monatspreis je angefangenem Monat)", sorted((x["preis_cent"], x["menge"]) for x in ps) == [(4000, 3), (10000, 3)], ps)
    p2b = plan(k2, m0, 3)
    ps = pos_(p2b)
    chk("Q2: Beginn im zweiten Monat des Zeitraums: nur 2 von 3 Monaten", (4000, 2) in [(x["preis_cent"], x["menge"]) for x in ps], ps)
    chk("Q2: Laufzeit der Teilleistung steht in der Position", any("(" in x["text"] and x["preis_cent"] == 4000 for x in ps), ps)
    k3 = kunde(3)
    buchung(k3, A, 10000, m0 - timedelta(days=200), ende=mplus(m0, 1) + timedelta(days=5), status="beendet")          # Ende innerhalb des Zeitraums
    buchung(k3, B, 3000, m0 - timedelta(days=200), geplant=mplus(m0, 2) - timedelta(days=1))                                  # geplantes Ende
    p3 = plan(k3, mplus(m0, 1), 3)
    ps = {x["preis_cent"]: x["menge"] for x in pos_(p3)}
    chk("Q2: Ende innerhalb des Zeitraums: nur Monate bis zum Ende; geplantes Ende zählt ebenfalls", ps.get(10000) == 1 and ps.get(3000) == 1, ps)
    p3b = plan(k3, mplus(m0, 3), 1)
    chk("Q2: nach dem Ende keine Berechnung", pos_(p3b) == [], pos_(p3b))
    # Plan ohne Leistung im Zeitraum, Leistung kommt später: Zeitraum wird ohne Rechnung weitergeschoben
    k4 = kunde(4); buchung(k4, A, 7000, mplus(m0, 3)); p4 = plan(k4, mplus(m0, 1))
    with db.tx("admin") as cur: cur.execute("SELECT * FROM abrechnungsplaene WHERE id=%s", (p4["id"],)); r = abo.erzeugen(cur, cur.fetchone())
    with db.tx("admin") as cur: cur.execute("SELECT naechste_am FROM abrechnungsplaene WHERE id=%s", (p4["id"],)); na = cur.fetchone()["naechste_am"]
    chk("Q2: Leistung beginnt später: keine Rechnung, Plan rückt weiter", r is None and na == mplus(m0, 2), (r, na))
    # --- Q3: Nachberechnung
    k5 = kunde(5); buchung(k5, A, 10000, m0 - timedelta(days=400)); vergangen = mplus(m0, -3)
    p5 = plan(k5, vergangen)
    def versuch(pid):
        with db.tx("admin") as cur:
            cur.execute("SELECT * FROM abrechnungsplaene WHERE id=%s FOR UPDATE", (pid,)); return abo.erzeugen(cur, cur.fetchone())
    r = versuch(p5["id"])
    with db.tx("admin") as cur:
        cur.execute("SELECT count(*) AS n FROM belege WHERE plan_id=%s", (p5["id"],)); nb = cur.fetchone()["n"]
        cur.execute("SELECT id, status FROM abrechnung_klaerungen WHERE plan_id=%s AND art='nachberechnung'", (p5["id"],)); kl = cur.fetchall()
    chk("Q3: vergangener Zeitraum wird nicht automatisch abgerechnet, Klärung entsteht", r is None and nb == 0 and len(kl) == 1 and kl[0]["status"] == "offen", (r, nb, kl))
    versuch(p5["id"])
    with db.tx("admin") as cur: cur.execute("SELECT count(*) AS n FROM abrechnung_klaerungen WHERE plan_id=%s", (p5["id"],)); chk("Q3: Wiederholung legt keine zweite Klärung an", cur.fetchone()["n"] == 1)
    with db.tx("admin") as cur:
        cur.execute("SELECT * FROM abrechnungsplaene WHERE id=%s", (p5["id"],)); pl = cur.fetchone()
        try: abo.erzeugen(cur, pl, jetzt=True); mf = None
        except HTTPException as e: mf = e.status_code
    chk("Q3: manuelles „Jetzt“ ist ebenfalls gesperrt", mf == 409, mf)
    with db.tx("admin") as cur:
        try: ak.entscheiden(cur, voll, str(kl[0]["id"]), "nachberechnet", "kurz"); bk = None
        except HTTPException as e: bk = e.status_code
    chk("Q3: Entscheidung ohne Begründung wird abgewiesen", bk == 400, bk)
    with db.tx("admin") as cur: res = ak.entscheiden(cur, voll, str(kl[0]["id"]), "nachberechnet", "Vertrag unverändert seit Beginn, geprüft (Test)")
    chk("Q3: nach Klärung wird der Zeitraum nachberechnet (Rechnung mit richtigem Zeitraum)", res["rechnung"] and res["rechnung"]["zeitraum"].startswith(f"{vergangen:%d.%m.%Y}"), res)
    with db.tx("admin") as cur: res2 = ak.entscheiden(cur, voll, str(kl[0]["id"]), "nachberechnet", "Wiederholung der Entscheidung (Test)"); cur.execute("SELECT count(*) AS n FROM belege WHERE plan_id=%s", (p5["id"],)); n1 = cur.fetchone()["n"]
    chk("Q3: wiederholte Entscheidung erzeugt keine zweite Rechnung", res2.get("schon_geklaert") and n1 == 1, (res2, n1))
    # mehrere ausgefallene Perioden: jede einzeln klären; überspringen ohne Rechnung
    k6 = kunde(6); buchung(k6, A, 10000, m0 - timedelta(days=400)); p6 = plan(k6, mplus(m0, -3))
    for i in range(2):
        versuch(p6["id"])
        with db.tx("admin") as cur:
            cur.execute("SELECT id FROM abrechnung_klaerungen WHERE plan_id=%s AND status='offen'", (p6["id"],)); k = cur.fetchone()
            ak.entscheiden(cur, voll, str(k["id"]), "uebersprungen", "Zeitraum wurde anderweitig abgerechnet (Test)")
    with db.tx("admin") as cur: cur.execute("SELECT count(*) AS n FROM belege WHERE plan_id=%s", (p6["id"],)); nb6 = cur.fetchone()["n"]; cur.execute("SELECT naechste_am FROM abrechnungsplaene WHERE id=%s", (p6["id"],)); na6 = cur.fetchone()["naechste_am"]
    chk("Q3: übersprungene Zeiträume: keine Rechnung, Plan rückt je Zeitraum um einen Schritt weiter (kein Verlust, keine Doppelung)", nb6 == 0 and na6 == mplus(m0, -1), (nb6, na6))
    # --- Q4: Festplan bei Leistungsende
    k7 = kunde(7); bk7 = buchung(k7, A, 10000, m0 - timedelta(days=200))
    fest1 = plan(k7, mplus(m0, 1), 1, False, [{"text": "Hosting", "menge": 1, "einheit": "Monat", "preis_cent": 2000}])
    fest2 = plan(k7, mplus(m0, 1), 1, False, [{"text": "Wartung", "menge": 1, "einheit": "Monat", "preis_cent": 3000}])
    fest3 = plan(k7, mplus(m0, 1), 1, False, [{"text": "Domain", "menge": 1, "einheit": "Monat", "preis_cent": 100}])
    ende = mplus(m0, 1) - timedelta(days=1)
    with db.tx("admin") as cur:
        cur.execute("SELECT b.*, p.name AS produkt_name FROM buchungen b JOIN produkte p ON p.code=b.produkt_code WHERE b.id=%s", (bk7,)); b = cur.fetchone()
        r1 = au._abrechnung_folge(cur, b, ende, "Chef"); r1b = au._abrechnung_folge(cur, b, ende, "Chef")
        cur.execute("SELECT count(*) AS n FROM abrechnung_klaerungen WHERE buchung_id=%s AND art='planende'", (bk7,)); nk = cur.fetchone()["n"]
        cur.execute("SELECT zustaendig, frist FROM abrechnung_klaerungen WHERE buchung_id=%s AND art='planende' LIMIT 1", (bk7,)); kz = cur.fetchone()
        st = au.abrechnung_status(cur, bk7)
    chk("Q4: je Festplan genau eine Klärung (auch bei Wiederholung), mit Verantwortlichem und Frist", nk == 3 and kz["zustaendig"] and kz["frist"] == ende, (nk, kz))
    chk("Q4: Status offen", st["offen"] == 3 and not st["vollstaendig"], st)
    with db.tx("admin") as cur:
        cur.execute("UPDATE aufgaben SET status='erledigt' WHERE buchung_id=%s AND auto_schluessel LIKE 'planende:%%'", (bk7,)); st2 = au.abrechnung_status(cur, bk7)
    chk("Q4: Abhaken der allgemeinen Aufgabe gibt die Pläne nicht frei", st2["offen"] == 3 and not st2["vollstaendig"], st2)
    # Abrechnung nach Wirksamkeit: Zeitraum nach dem Ende → gesperrt; andere Pläne ohne offene Klärung unberührt
    with db.tx("admin") as cur:
        cur.execute("SELECT * FROM abrechnungsplaene WHERE id=%s", (fest1["id"],)); pl = cur.fetchone()
        cur.execute("UPDATE abrechnungsplaene SET naechste_am=%s WHERE id=%s", (mplus(m0, 1), fest1["id"]))
    before = date.today()
    # Zeitraum ab Ende+1 liegt in der Zukunft → Rechnung wäre normal fällig; simuliere Fälligkeit durch Zeitraum, der das Ende überschreitet
    def periode_block(pid, start):
        with db.tx("admin") as cur:
            cur.execute("SELECT * FROM abrechnungsplaene WHERE id=%s", (pid,)); pl = cur.fetchone()
            return ak.sperre_planende(cur, pl["id"], mplus(start, 1) - timedelta(days=1))
    chk("Q4: Zeitraum nach dem Leistungsende ist gesperrt", periode_block(fest1["id"], mplus(m0, 1)) is not None)
    chk("Q4: Zeitraum vor dem Leistungsende ist nicht betroffen", periode_block(fest1["id"], m0 - timedelta(days=40)) is None)
    with db.tx("admin") as cur:
        cur.execute("SELECT * FROM abrechnungsplaene WHERE id=%s", (fest1["id"],)); pl = cur.fetchone()
        try: abo.erzeugen(cur, {**pl, "naechste_am": mplus(m0, 1)}, jetzt=True); m_ = None
        except HTTPException as e: m_ = e.status_code
    chk("Q4: automatische/manuelle Ausstellung des betroffenen Plans ist gesperrt", m_ == 409, m_)
    with db.tx("admin") as cur:
        cur.execute("SELECT id, plan_id FROM abrechnung_klaerungen WHERE buchung_id=%s AND art='planende'", (bk7,)); kls = {str(x["plan_id"]): str(x["id"]) for x in cur.fetchall()}
    def entsch(pid, e, txt="Begründung für den Test ausreichend lang"):
        with db.tx("admin") as cur:
            try: return ak.entscheiden(cur, voll, kls[str(pid)], e, txt)
            except HTTPException as ex: return ex.status_code
    chk("Q4: „angepasst“ ohne Planänderung wird abgewiesen", entsch(fest1["id"], "angepasst") == 409)
    chk("Q4: „beendet“ bei laufendem Plan ohne Enddatum wird abgewiesen", entsch(fest1["id"], "beendet") == 409)
    with db.tx("admin") as cur: cur.execute("UPDATE abrechnungsplaene SET positionen=%s::jsonb WHERE id=%s", (json.dumps([{"text": "Hosting", "menge": 1, "einheit": "Monat", "preis_cent": 1000}]), fest1["id"]))
    chk("Q4: „angepasst“ nach tatsächlicher Planänderung wird angenommen", isinstance(entsch(fest1["id"], "angepasst"), dict))
    with db.tx("admin") as cur: cur.execute("UPDATE abrechnungsplaene SET aktiv=false, enddatum=%s WHERE id=%s", (ende, fest2["id"]))
    chk("Q4: „beendet“ nach Planende wird angenommen", isinstance(entsch(fest2["id"], "beendet"), dict))
    chk("Q4: „bewusst unverändert“ braucht Begründung", entsch(fest3["id"], "unveraendert", "zu kurz") == 400 and isinstance(entsch(fest3["id"], "unveraendert", "Domain läuft unabhängig von der Leistung weiter"), dict))
    with db.tx("admin") as cur:
        st3 = au.abrechnung_status(cur, bk7); cur.execute("SELECT count(*) AS n FROM audit_log WHERE aktion='abrechnung_klaerung' AND kunden_id=%s", (k7,)); na_ = cur.fetchone()["n"]
        cur.execute("SELECT * FROM abrechnungsplaene WHERE id=%s", (fest3["id"],)); pl3 = cur.fetchone()
        cur.execute("UPDATE kunden SET status='aktiv' WHERE id=%s", (k7,))
        sp = ak.sperre_planende(cur, pl3["id"], mplus(m0, 3))
    chk("Q4: nach Entscheidungen vollständig geklärt, im Audit festgehalten, Sperre aufgehoben", st3["vollstaendig"] and na_ == 3 and sp is None, (st3, na_, sp))
    with db.tx("admin") as cur:
        cur.execute("SELECT * FROM abrechnungsplaene WHERE id=%s", (fest3["id"],)); pl3 = cur.fetchone()
        r = abo.erzeugen(cur, {**pl3, "naechste_am": mplus(m0, 2)})
    chk("Q4: geklärter, unveränderter Plan läuft ohne Periodenverlust weiter (Rechnung für den nächsten Zeitraum)", r and r["zeitraum"].startswith(f"{mplus(m0, 2):%d.%m.%Y}"), r)
