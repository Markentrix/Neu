"""N13: Provisionsfreigaben ohne festgehaltenen Stand werden gekennzeichnet, nicht rekonstruiert; Neufreigabe schafft festen Stand."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from fastapi import HTTPException
from app import db, routes_provision as rp
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:400])
db.open_pool()
sfx = str(int(time.time())); admin = {"email": "chef@test.de", "id": None}
with db.tx("system") as cur:
    cur.execute("INSERT INTO vertriebspartner (name, email, status) VALUES (%s,%s,'aktiv') RETURNING id", (f"N13 {sfx}", f"n13{sfx}@v.de")); pid = str(cur.fetchone()["id"])
    cur.execute("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'aktiv') RETURNING id", (f"N13 K {sfx}", f"n13k{sfx}@probe.de")); kid = str(cur.fetchone()["id"])
    cur.execute("INSERT INTO provisionen (vertriebspartner_id, kunden_id, monat, vertragsmonat, basis_cent, prozent, betrag_cent, art, status) VALUES (%s,%s,'2026-09-01',1,10000,10,1000,'laufend','berechnet')", (pid, kid))
    # alte Freigabe ohne Stand (wie vor Migration 227)
    cur.execute("INSERT INTO abrechnung_freigaben (vertriebspartner_id, monat, summe_cent, freigegeben_von) VALUES (%s,'2026-09-01',1000,'alt@test.de')", (pid,))
vuser = {"vertriebspartner_id": pid}
try: rp.abrechnung_vertrieb("2026-09", vuser); chk("N13: alte Freigabe ohne Stand: keine rekonstruierte PDF", False)
except HTTPException as e: chk("N13: alte Freigabe ohne Stand → 409 mit Erklärung, keine rekonstruierte PDF", e.status_code == 409 and "nicht festgehalten" in e.detail, e.detail)
lst = rp.abrechnungen_vertrieb(vuser)
chk("N13: Liste des Vertrieblers kennzeichnet die Freigabe als ohne Stand", lst and lst[0]["ohne_stand"] is True, lst)
adm = rp.abrechnungen_admin(pid, admin)
chk("N13: Admin-Liste kennzeichnet ohne_stand", adm and adm[0]["ohne_stand"] is True and adm[0]["freigegeben_am"], adm)
with db.tx("admin") as cur:
    cur.execute("SELECT count(*) AS n FROM v_abrechnung_freigaben_ohne_stand WHERE vertriebspartner_id=%s", (pid,)); n = cur.fetchone()["n"]
    cur.execute("SELECT stand FROM abrechnung_freigaben WHERE vertriebspartner_id=%s", (pid,)); st = cur.fetchone()["stand"]
chk("N13: Prüf-View findet den Bestandsfall, der Stand wurde nicht still aufgefüllt", n == 1 and st is None)
# Provision ändert sich, danach Neufreigabe: fester Stand
with db.tx("system") as cur:
    cur.execute("UPDATE provisionen SET betrag_cent=1500, basis_cent=15000 WHERE vertriebspartner_id=%s", (pid,))
r = rp.abrechnung_freigeben(pid, "2026-09", admin)
chk("N13: Neufreigabe setzt den aktuellen Betrag", r["ok"] and r["summe_cent"] == 1500, r)
resp = rp.abrechnung_vertrieb("2026-09", vuser)
chk("N13: nach Neufreigabe liefert der Vertriebler die PDF", resp.status_code == 200 and resp.body[:4] == b"%PDF", (resp.status_code, resp.body[:20]))
with db.tx("admin") as cur:
    cur.execute("SELECT version, stand IS NOT NULL AS hat FROM abrechnung_freigaben WHERE vertriebspartner_id=%s", (pid,)); z = cur.fetchone()
    cur.execute("SELECT count(*) AS n FROM v_abrechnung_freigaben_ohne_stand WHERE vertriebspartner_id=%s", (pid,)); n2 = cur.fetchone()["n"]
chk("N13: Version 2 mit Stand, nicht mehr im Prüf-View", z["version"] == 2 and z["hat"] and n2 == 0, (z, n2))
# Nach Neufreigabe geänderte Provision verändert die freigegebene PDF nicht (Stand fest)
lst2 = rp.abrechnungen_vertrieb(vuser)
chk("N13: Vertriebler-Liste: ohne_stand jetzt false", lst2[0]["ohne_stand"] is False)
with db.tx("system") as cur:
    cur.execute("UPDATE provisionen SET betrag_cent=9999 WHERE vertriebspartner_id=%s", (pid,))
adm2 = rp.abrechnungen_admin(pid, admin)
chk("N13: Änderung nach Freigabe wird als geändert gemeldet, Stand bleibt fest", adm2[0]["geaendert"] is True and adm2[0]["ohne_stand"] is False, adm2)
