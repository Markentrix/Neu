"""N01: Aufgaben – eingeschränkte Admins sehen/ändern/löschen nur Aufgaben ihrer Fachbereiche oder eigene; gleiche Regel in Liste, Suche, Heute."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from fastapi import HTTPException
from app import db, routes_aufgaben as ra, routes_suche as rs
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:300])
db.open_pool(); sfx = str(int(time.time()))[-6:]
with db.tx("admin") as cur:
    cur.execute("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'aktiv') RETURNING id", (f"Geheim GmbH {sfx}", f"g{sfx}@k.de")); kid = cur.fetchone()["id"]
    def neu(titel, kunde=None, zu="chef@test.de"):
        cur.execute("INSERT INTO aufgaben (kunden_id, titel, zustaendig, quelle) VALUES (%s,%s,%s,'manuell') RETURNING id", (kunde, titel, zu)); return str(cur.fetchone()["id"])
    a_k = neu(f"Nzz Kundenaufgabe {sfx}", kid)
    a_frei = neu(f"Nzz Teamaufgabe fremd {sfx}", None, "chef@test.de")
    a_mein = neu(f"Nzz meine Aufgabe {sfx}", None, "ma@test.de")
ma = {"id": "x", "email": "ma@test.de", "rolle": "admin", "admin_rechte": ["leads"]}
voll = {"id": "y", "email": "chef@test.de", "rolle": "admin", "admin_rechte": None}
kn = {"id": "z", "email": "kn@test.de", "rolle": "admin", "admin_rechte": ["kunden"]}
ids = lambda u: {x["id"] if isinstance(x["id"], str) else str(x["id"]) for x in ra.aufgaben_liste(user=u)}
chk("Voller Admin sieht alle drei", {a_k, a_frei, a_mein} <= ids(voll))
chk("Admin ohne Kundenrecht: Kundenaufgabe und fremde Teamaufgabe unsichtbar", a_k not in ids(ma) and a_frei not in ids(ma), ids(ma))
chk("Eigene Aufgabe ohne Fachbereich sichtbar", a_mein in ids(ma))
chk("Admin mit Kundenrecht sieht Kundenaufgabe", a_k in ids(kn))
chk("Suche: Kundenaufgabe nicht gefunden ohne Kundenrecht", not [x for x in rs.suche(q=f"Nzz Kundenaufgabe {sfx}", user=ma)["aufgaben"]], "")
chk("Suche: Kundenaufgabe gefunden mit Kundenrecht", len(rs.suche(q=f"Nzz Kundenaufgabe {sfx}", user=kn)["aufgaben"]) == 1)
chk("Suche: fremde Teamaufgabe nicht gefunden", not rs.suche(q=f"Nzz Teamaufgabe fremd {sfx}", user=ma)["aufgaben"])
for n, f in (("ändern", lambda: ra.aufgabe_aendern(a_k, ra.AufgabeAendernIn(status="erledigt"), user=ma)),
             ("löschen", lambda: ra.aufgabe_loeschen(a_k, user=ma)),
             ("fremde Teamaufgabe erledigen", lambda: ra.aufgabe_aendern(a_frei, ra.AufgabeAendernIn(status="erledigt"), user=ma)),
             ("auf Kunde anlegen", lambda: ra.aufgabe_neu(ra.AufgabeIn(titel="x", kunden_id=str(kid)), user=ma))):
    try: f(); chk(f"Direktaufruf {n} abgewiesen", False)
    except HTTPException as e: chk(f"Direktaufruf {n} abgewiesen", e.status_code in (403, 404), e.status_code)
with db.tx("admin") as cur:
    cur.execute("SELECT status FROM aufgaben WHERE id=%s", (a_k,)); chk("Kundenaufgabe unverändert offen", cur.fetchone()["status"] == "offen")
chk("Eigene Aufgabe erledigen klappt", ra.aufgabe_aendern(a_mein, ra.AufgabeAendernIn(status="erledigt"), user=ma) == {"ok": True})
chk("Kundenaufgabe mit Recht erledigen klappt", ra.aufgabe_aendern(a_k, ra.AufgabeAendernIn(status="erledigt"), user=kn) == {"ok": True})
