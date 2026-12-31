"""N06/N07: Fest zugeordneter Closer wird konkret geprüft; gemeinsame Terminprüfung für Übergabe, Admin-Zuteilung, Sammelzuteilung, Neuverteilung, Terminvorschlag; Parallelität."""
import os, sys, time, threading, secrets
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from datetime import datetime, timedelta, timezone, date
from fastapi import HTTPException
from app import db, kapazitaet, terminpruefung, routes_rollen, leadsbulk_plus, routes_closerverteilung as rcv, routes_terminvorschlag as rtv
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:400])
db.open_pool()
sfx = str(int(time.time()))
user = {"email": "chef@test.de", "id": None}
def closer(n, **kw):
    with db.tx("system") as cur:
        cur.execute("INSERT INTO vertriebspartner (name, email, status, unterrolle) VALUES (%s,%s,'aktiv','closer') RETURNING id", (f"N6 {n} {sfx}", f"n6{n}{sfx}@v.de"))
        pid = str(cur.fetchone()["id"])
        cur.execute("INSERT INTO benutzer (email, name, rolle, vertriebspartner_id, aktiv, passwort_hash) VALUES (%s,%s,'vertrieb',%s,true,'x')", (f"n6{n}{sfx}@v.de", f"N6 {n}", pid))
        if kw.get("abwesend"):
            cur.execute("UPDATE vertriebspartner SET abwesend_von=%s, abwesend_bis=%s WHERE id=%s", (kw["abwesend"][0], kw["abwesend"][1], pid))
    return pid
def lead(n):
    with db.tx("system") as cur:
        cur.execute("INSERT INTO leads (firma, telefon, status) VALUES (%s,%s,'termin') RETURNING id", (f"N6 Lead {n} {sfx}", f"0516{n}{sfx}"))
        return str(cur.fetchone()["id"])
def termin(lid, start, minuten=30, closer_id=None, status="gebucht"):
    with db.tx("system") as cur:
        cur.execute("INSERT INTO gespraechstermine (start, ende, name, email, lead_id, closer_id, token, status) VALUES (%s,%s,'T','t@t.de',%s,%s,%s,%s) RETURNING id",
                    (start, start + timedelta(minutes=minuten), lid, closer_id, secrets.token_urlsafe(12), status))
        return str(cur.fetchone()["id"])
def frei(cid, start, minuten=30, ausser=None):
    with db.tx("system") as cur:
        return kapazitaet.frei_db(cur, start, start + timedelta(minutes=minuten), closer_id=cid, ausser_id=ausser)
T0 = (datetime.now(timezone.utc) + timedelta(days=20)).replace(hour=9, minute=0, second=0, microsecond=0)
A, B = closer("A"), closer("B")
# N06 ---------------------------------------------------------------
l1 = lead(1); termin(l1, T0, 30, A)
chk("N06: Closer A mit Gespräch ist zur selben Zeit nicht frei", not frei(A, T0))
chk("N06: B ist frei, obwohl A belegt (jeder Closer für sich)", frei(B, T0))
chk("N06: nacheinander liegende Termine zählen nicht als gleichzeitig (Ende = Start)", frei(A, T0 + timedelta(minutes=30)) and frei(A, T0 - timedelta(minutes=30)))
chk("N06: eine Minute Überschneidung blockiert", not frei(A, T0 + timedelta(minutes=29)) and not frei(A, T0 - timedelta(minutes=29)))
chk("N06: langer Altermin (3 Stunden) blockiert spätere Starts", (termin(lead(2), T0 + timedelta(days=1), 180, A) and not frei(A, T0 + timedelta(days=1, hours=2, minutes=30), 30)))
chk("N06: andere Dauer: 60-Minuten-Wunsch kollidiert mit folgendem Termin", not frei(A, T0 - timedelta(minutes=30), 60))
# Abwesenheit, Sperrzeit, inaktiv
tag = (T0 + timedelta(days=5)).astimezone(timezone.utc).date()
Cab = closer("Cab", abwesend=(tag, tag))
chk("N06: abwesender zugeordneter Closer ist nicht frei, obwohl B frei wäre", not frei(Cab, T0 + timedelta(days=5)))
chk("N06: nach der Abwesenheit wieder frei", frei(Cab, T0 + timedelta(days=6)))
Cin = closer("Cin")
with db.tx("system") as cur: cur.execute("UPDATE vertriebspartner SET status='pausiert' WHERE id=%s", (Cin,))
chk("N06: pausierter Closer ist nicht frei", not frei(Cin, T0 + timedelta(days=7)))
Cset = closer("Cset")
with db.tx("system") as cur: cur.execute("UPDATE vertriebspartner SET unterrolle='setter' WHERE id=%s", (Cset,))
chk("N06: Setter ist als Closer nicht frei", not frei(Cset, T0 + timedelta(days=7)))
chk("N06: ohne zugeordneten Closer gilt die Gesamtkapazität wie bisher", frei(None, T0 + timedelta(days=8)))
# N07 ---------------------------------------------------------------
# Lead mit Termin; Closer A belegt zur Zeit -> Zuteilung abgelehnt, B ok
l3 = lead(3); termin(l3, T0, 30)
with db.tx("admin") as cur:
    try: terminpruefung.pruefen(cur, l3, A); chk("N07: Übergabe an belegten Closer → 409", False)
    except HTTPException as e: chk("N07: Übergabe an belegten Closer → 409 mit Konfliktliste", e.status_code == 409 and e.detail["konflikte"][0]["grund"].startswith("hat zu dieser Zeit"), e.detail)
with db.tx("admin") as cur:
    chk("N07: freier Closer B ist in Ordnung", terminpruefung.pruefen(cur, l3, B) == [])
with db.tx("admin") as cur:
    try: terminpruefung.pruefen(cur, l3, Cab) ; ok = True
    except HTTPException: ok = False
    chk("N07: Abwesenheit liegt nicht auf dem Termin → in Ordnung", ok)
l4 = lead(4); termin(l4, T0 + timedelta(days=5), 30)
with db.tx("admin") as cur:
    try: terminpruefung.pruefen(cur, l4, Cab); chk("N07: abwesender Closer → 409", False)
    except HTTPException as e: chk("N07: abwesender Closer → 409", e.status_code == 409 and "abwesend" in e.detail["konflikte"][0]["grund"], e.detail)
# Admin-Zuteilung: ohne Übersteuern 409, mit Grund erlaubt und protokolliert
try: routes_rollen.closer_zuteilen(l4, routes_rollen.CloserIn(closer_id=Cab), user); chk("N07: Admin-Zuteilung ohne Übersteuern → 409", False)
except HTTPException as e: chk("N07: Admin-Zuteilung ohne Übersteuern → 409", e.status_code == 409, e.detail)
try: routes_rollen.closer_zuteilen(l4, routes_rollen.CloserIn(closer_id=Cab, uebersteuern=True), user); chk("N07: Übersteuern ohne Begründung abgelehnt", False)
except HTTPException as e: chk("N07: Übersteuern ohne Begründung → 400", e.status_code == 400, e.detail)
routes_rollen.closer_zuteilen(l4, routes_rollen.CloserIn(closer_id=Cab, uebersteuern=True, grund="Kunde besteht auf diesem Closer"), user)
with db.tx("admin") as cur:
    cur.execute("SELECT closer_id FROM leads WHERE id=%s", (l4,)); z = cur.fetchone()["closer_id"]
    cur.execute("SELECT count(*) AS n FROM lead_aktivitaeten WHERE lead_id=%s AND inhalt LIKE 'Admin hat die Terminprüfung übersteuert%%'", (l4,)); n1 = cur.fetchone()["n"]
    cur.execute("SELECT count(*) AS n FROM audit_log WHERE aktion='termin_pruefung_uebersteuert' AND details->>'lead'=%s", (l4,)); n2 = cur.fetchone()["n"]
    cur.execute("SELECT closer_id FROM gespraechstermine WHERE lead_id=%s", (l4,)); tc = cur.fetchone()["closer_id"]
chk("N07: Übersteuerung zugeteilt, im Lead und im Protokoll nachvollziehbar, Termin gehört dem Closer", str(z) == Cab and n1 == 1 and n2 == 1 and str(tc) == Cab, (z, n1, n2, tc))
# Sammelzuteilung
l5 = lead(5); termin(l5, T0, 30)
try: leadsbulk_plus.bulk_plus(leadsbulk_plus.PlusIn(aktion="closer", wert=A, ids=[l5]), user); chk("N07: Sammelzuteilung an belegten Closer → 409", False)
except HTTPException as e: chk("N07: Sammelzuteilung an belegten Closer → 409", e.status_code == 409, e.detail)
r = leadsbulk_plus.bulk_plus(leadsbulk_plus.PlusIn(aktion="closer", wert=B, ids=[l5]), user)
with db.tx("admin") as cur:
    cur.execute("SELECT closer_id FROM gespraechstermine WHERE lead_id=%s", (l5,)); tc5 = cur.fetchone()["closer_id"]
chk("N07: Sammelzuteilung an freien Closer ordnet auch den Termin zu", r["geaendert"] == 1 and str(tc5) == B, (r, tc5))
# Terminvorschlag: Closer des Leads belegt -> Vorschlag nicht frei; Wahl setzt closer_id
l6 = lead(6)
with db.tx("system") as cur: cur.execute("UPDATE leads SET closer_id=%s WHERE id=%s", (A, l6))
with db.tx("system") as cur:
    chk("N07: Terminvorschlag: Closer des Leads belegt → nicht frei", terminpruefung.lead_closer_frei(cur, l6, T0, T0 + timedelta(minutes=30)) is False)
    chk("N07: Terminvorschlag: andere Zeit frei", terminpruefung.lead_closer_frei(cur, l6, T0 + timedelta(hours=3), T0 + timedelta(hours=3, minutes=30)) is True)
# Parallelität: zwei Zuteilungen verschiedener Leads mit Termin zur selben Zeit an denselben Closer – höchstens eine gelingt
D = closer("D")
la, lb = lead(7), lead(8)
tz = T0 + timedelta(days=9)
termin(la, tz, 30); termin(lb, tz, 30)
ergebnis = []
def zuteilen(lid):
    try:
        routes_rollen.closer_zuteilen(lid, routes_rollen.CloserIn(closer_id=D), user); ergebnis.append("ok")
    except HTTPException as e: ergebnis.append(e.status_code)
ts = [threading.Thread(target=zuteilen, args=(x,)) for x in (la, lb)]
[t.start() for t in ts]; [t.join() for t in ts]
chk("N07: Parallelität: genau eine Zuteilung gelingt, die andere 409", sorted(map(str, ergebnis)) == ["409", "ok"], ergebnis)
with db.tx("admin") as cur:
    cur.execute("SELECT count(*) AS n FROM gespraechstermine WHERE closer_id=%s AND status='gebucht'", (D,)); chk("N07: Closer D führt nur ein Gespräch zur Zeit", cur.fetchone()["n"] == 1)
# Neuverteilung: Kandidat mit Konflikt wird übersprungen
l9 = lead(9); termin(l9, T0 + timedelta(days=10), 30)
E1, E2 = closer("E1"), closer("E2")
lx = lead(10); termin(lx, T0 + timedelta(days=10), 30, E1)
with db.tx("system") as cur:
    cur.execute("UPDATE leads SET closer_id=%s WHERE id=%s", (A, l9))
    cur.execute("SELECT * FROM leads WHERE id=%s", (l9,)); L = cur.fetchone()
    cur.execute("UPDATE vertriebspartner SET status='pausiert' WHERE id IN (%s,%s,%s,%s,%s,%s)", (B, Cab, Cin, Cset, D, A))
    kand = rcv.kandidaten(cur, l9, [A], {"start": T0 + timedelta(days=10), "ende": T0 + timedelta(days=10, minutes=30)})
    chk("N07: Neuverteilung: Kandidat E1 mit Gespräch zur selben Zeit fehlt, E2 ist da", {str(k["id"]) for k in kand if str(k["id"]) in (E1, E2)} == {E2}, [k["name"] for k in kand])
    res = rcv.weitergeben(cur, L, "abgelehnt", None, user)
    chk("N07: weitergeben wählt E2 (nicht E1)", res["neu"] and str(res["neu"]["id"]) == E2, res["neu"])
