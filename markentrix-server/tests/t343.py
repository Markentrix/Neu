"""Q5/Q6 und Szenario A: Zusatzangebot eines Bestandskunden wird in die Umsetzung übernommen (alle Kanäle); Leistungen werden nie ersatzweise dem „neuesten“ Auftrag zugeordnet (echtes PostgreSQL)."""
import os, sys, time, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from datetime import date, timedelta
from fastapi import HTTPException
from app import db, umsetzung as um, angebotsuebernahme as au_, angebotsfluss, routes_belege as rb, auftragsakte, auftragsumfang as aufu
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:500])
db.open_pool()
sfx = str(int(time.time()) + 3800)
voll = {"email": "chef@test.de", "id": None, "rolle": "admin", "admin_rechte": None, "name": "Chef"}
def _q(q, par=()):
    with db.tx("system") as c:
        c.execute(q, par) if par else c.execute(q)
        try: return c.fetchall()
        except Exception: return []
pr = _q("SELECT code FROM produkte WHERE code IN (SELECT produkt_code FROM produkt_preise) ORDER BY code LIMIT 1")[0]["code"]
def kunde(n): return _q("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'aktiv') RETURNING id", (f"Q5 {n} {sfx}", f"q5{n}{sfx}@probe.de"))[0]["id"]
def angebot(kid, nr, brutto=119000):
    return _q("""INSERT INTO belege (art, kunden_id, nummer, status, betreff, positionen, netto_cent, ust_satz, ust_cent, brutto_cent, datum, faellig_am)
                 VALUES ('angebot',%s,%s,'gestellt','Zusatz',%s::jsonb,%s,19,%s,%s,current_date,current_date+30) RETURNING id""",
              (kid, nr, json.dumps([{"text": "Zusatzleistung X", "menge": 1, "einheit": "", "preis_cent": 100000}]), 100000, brutto - 100000, brutto))[0]["id"]
def buchung(kid, cent=5000, status="aktiv"):
    return _q("INSERT INTO buchungen (kunden_id, produkt_code, status, monatlich_cent, beginn) VALUES (%s,%s,%s,%s,current_date) RETURNING id", (kid, pr, status, cent))[0]["id"]
def auftrag(kid, titel=None, neu=False):
    with db.tx("admin") as cur: return um.anlegen(cur, kid, None, titel, neu=neu)
# ---------------- Q5: alle Kanäle
k = kunde(1); a1 = auftrag(k)
_q("UPDATE umsetzungsuebergaben SET verantwortlich_name='Vera Verantwortlich' WHERE id=%s", (a1["id"],))
ang_portal, ang_team, ang_link = angebot(k, f"AN-{sfx}-1"), angebot(k, f"AN-{sfx}-2"), angebot(k, f"AN-{sfx}-3")
n0 = _q("SELECT count(*) AS n FROM kunden WHERE email=%s", (f"q5{1}{sfx}@probe.de",))[0]["n"]
rb.kunde_annehmen(str(ang_portal), {"kunden_id": k, "email": f"q5{1}{sfx}@probe.de", "id": None, "rolle": "kunde", "inhaber": True})
with db.tx("admin") as cur:
    cur.execute("SELECT * FROM belege WHERE id=%s", (ang_link,)); b = cur.fetchone()
    angebotsfluss.angenommen(cur, {**b, "empfaenger": {}}, "Herr Kunde", "online", "Angebotsseite", "127.0.0.1")
rb.angebot_status(str(ang_team), rb.AngebotStatus(status="angenommen"), voll)
u = {x["kanal"]: x for x in _q("SELECT * FROM angebot_uebernahmen WHERE kunden_id=%s", (k,))}
chk("Q5: jeder Annahmekanal erzeugt genau einen Übernahmeschritt", set(u) == {"kundenportal", "team", "angebotslink"}, list(u))
x = u["kundenportal"]
chk("Q5: Zuständiger, Frist, Annahmezeitpunkt, Kanal und Angebotsstand sind festgehalten", x["zustaendig"] == "Vera Verantwortlich" and x["frist"] >= date.today() and x["angenommen_am"] and x["angebot_stand"] and x["status"] == "offen", x)
chk("Q5: Bestandskunde wurde nicht neu angelegt", _q("SELECT count(*) AS n FROM kunden WHERE email=%s", (f"q5{1}{sfx}@probe.de",))[0]["n"] == n0)
# wiederholte/parallele Annahme
with db.tx("admin") as cur:
    r1 = au_.anlegen(cur, ang_portal, "kundenportal", "x@y.de"); r2 = au_.anlegen(cur, ang_link, "angebotslink", None)
chk("Q5: wiederholte Annahme erzeugt keinen zweiten Schritt", r1 is None and r2 is None and _q("SELECT count(*) AS n FROM angebot_uebernahmen WHERE kunden_id=%s", (k,))[0]["n"] == 3)
with db.tx("admin") as cur: bl = [y for y in auftragsakte.blockaden_ermitteln(cur) if y["kunden_id"] == k and y["code"] == "angebot_uebernahme"]
chk("Q5: offene Übernahme ist als Blockade mit Zuständigem sichtbar", len(bl) == 3 and bl[0]["zustaendig"] == "Vera Verantwortlich", bl)
# Abschluss: Validierung und Überprüfbarkeit
def abschl(uid, e, **kw):
    with db.tx("admin") as cur:
        try: return au_.abschliessen(cur, voll, str(uid), e, kw.get("auftrag"), kw.get("buchungen", []), kw.get("grund", ""), kw.get("titel"))
        except HTTPException as ex: return ex.status_code
chk("Q5: ohne Leistung und ohne Begründung lässt sich nichts abschließen", abschl(x["id"], "bestehender_auftrag", auftrag=str(a1["id"])) == 400 and abschl(x["id"], "keine_umsetzung", grund="kurz") == 400)
bk_fremd = buchung(kunde(99))
chk("Q5: Leistung eines anderen Kunden wird abgewiesen", abschl(x["id"], "bestehender_auftrag", auftrag=str(a1["id"]), buchungen=[str(bk_fremd)]) == 400)
bk1 = buchung(k, 7000)
r = abschl(x["id"], "bestehender_auftrag", auftrag=str(a1["id"]), buchungen=[str(bk1)])
zu = _q("SELECT umsetzung_id FROM buchungen WHERE id=%s", (bk1,))[0]["umsetzung_id"]
chk("Q5/Szenario A: Leistung aus dem Angebot ist dem richtigen Auftrag zugeordnet (mit Verantwortlichem)", r.get("ok") and str(zu) == str(a1["id"]), (r, zu))
chk("Q5: wiederholter Abschluss ändert nichts", abschl(x["id"], "neuer_auftrag", buchungen=[str(bk1)]).get("schon_abgeschlossen") is True and str(_q("SELECT umsetzung_id FROM buchungen WHERE id=%s", (bk1,))[0]["umsetzung_id"]) == str(a1["id"]))
# neuer Auftrag bei parallelen Aufträgen
bk2 = buchung(k, 8000)
r = abschl(u["team"]["id"], "neuer_auftrag", buchungen=[str(bk2)], titel="Zusatz Team")
zu2 = _q("SELECT umsetzung_id FROM buchungen WHERE id=%s", (bk2,))[0]["umsetzung_id"]
chk("Q5: kontrollierter neuer Auftrag, Kunde hat nun zwei parallele Aufträge", r.get("ok") and str(zu2) != str(a1["id"]) and _q("SELECT count(*) AS n FROM umsetzungsuebergaben WHERE kunden_id=%s", (k,))[0]["n"] == 2, r)
r = abschl(u["angebotslink"]["id"], "keine_umsetzung", grund="Reine Lizenzverlängerung, keine Umsetzung nötig (Test)")
chk("Q5: „keine Umsetzung“ nur mit Begründung, dokumentiert", r.get("ok") and _q("SELECT begruendung, abgeschlossen_von FROM angebot_uebernahmen WHERE id=%s", (u["angebotslink"]["id"],))[0]["abgeschlossen_von"] == voll["email"])
with db.tx("admin") as cur: bl2 = [y for y in auftragsakte.blockaden_ermitteln(cur) if y["kunden_id"] == k and y["code"] == "angebot_uebernahme"]
chk("Q5: abgeschlossene Übernahmen erzeugen keine Blockade mehr", bl2 == [])
# ---------------- Q6
k2 = kunde(2); o1 = auftrag(k2); bk = buchung(k2)
with db.tx("admin") as cur: cur.execute("SELECT * FROM buchungen WHERE id=%s", (bk,)); b_ = cur.fetchone(); fb = um.fuer_buchung(cur, b_)
chk("Q6: eindeutiger Bestand (ein Auftrag): automatisch zugeordnet", fb and str(fb["id"]) == str(o1["id"]))
o2 = auftrag(k2, "Zweiter Auftrag", neu=True)
with db.tx("admin") as cur: cur.execute("SELECT * FROM buchungen WHERE id=%s", (bk,)); b_ = cur.fetchone(); fb = um.fuer_buchung(cur, b_)
chk("Q6: zwei Aufträge ohne Zuordnung: kein Ersatz durch „neuesten“ Auftrag", fb is None, fb)
with db.tx("admin") as cur: ua = [x for x in um.unzugeordnet(cur) if str(x["id"]) == str(bk)]; bl = [y for y in auftragsakte.blockaden_ermitteln(cur) if y["kunden_id"] == k2 and y["code"] == "leistung_ohne_auftrag"]
chk("Q6: offener Bestandsfall wird angezeigt", len(ua) == 1 and len(bl) == 1, (ua, bl))
_q("UPDATE umsetzungsuebergaben SET status='abgeschlossen' WHERE id=%s", (o1["id"],))
with db.tx("admin") as cur: cur.execute("SELECT * FROM buchungen WHERE id=%s", (bk,)); b_ = cur.fetchone(); fb = um.fuer_buchung(cur, b_)
chk("Q6: abgeschlossener Altauftrag + neuer Auftrag ohne Zuordnung: weiterhin keine automatische Wahl", fb is None)
with db.tx("admin") as cur:
    try: cur.execute("UPDATE buchungen SET umsetzung_id=%s WHERE id=%s", (a1["id"], bk)); falsch = False
    except Exception as e: falsch = "gehört nicht zu diesem Kunden" in str(e)
chk("Q6: Auftrag eines anderen Kunden kann serverseitig nicht zugeordnet werden (Datenbank)", falsch)
with db.tx("admin") as cur:
    cur.execute("UPDATE buchungen SET umsetzung_id=%s WHERE id=%s", (o2["id"], bk)); cur.execute("SELECT * FROM buchungen WHERE id=%s", (bk,)); fb = um.fuer_buchung(cur, cur.fetchone())
chk("Q6: ausdrückliche Zuordnung gilt (auch bei mehreren Aufträgen)", fb and str(fb["id"]) == str(o2["id"]))
with db.tx("admin") as cur: ua = [x for x in um.unzugeordnet(cur) if str(x["id"]) == str(bk)]
chk("Q6: nach Zuordnung kein offener Bestandsfall", ua == [])
# Zuständigkeit aus verlässlicher Zuordnung
_q("UPDATE umsetzungsuebergaben SET verantwortlich_name='Zweite Person' WHERE id=%s", (o2["id"],))
with db.tx("admin") as cur:
    cur.execute("SELECT b.*, p.name AS produkt_name, p.kategorie FROM buchungen b JOIN produkte p ON p.code=b.produkt_code WHERE b.id=%s", (bk,)); b_ = cur.fetchone()
    aufu.aufgaben_erzeugen(cur, b_)
    cur.execute("SELECT DISTINCT zustaendig FROM aufgaben WHERE buchung_id=%s", (bk,)); zz = [r["zustaendig"] for r in cur.fetchall()]
chk("Q6: Aufgaben erhalten den Verantwortlichen des zugeordneten Auftrags", zz == ["Zweite Person"], zz)
