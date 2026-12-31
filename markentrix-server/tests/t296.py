"""Audit F18: Kundenlöschung meldet Teilerfolg, solange Dateien/Aufträge offen sind, und ist wiederholbar."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from fastapi import HTTPException
from app import db, offboarding, routes_offboarding as ro, routes_websites
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:400])
db.open_pool()
sfx = str(int(time.time()))
with db.tx("system") as cur:
    cur.execute("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'beendet') RETURNING id, kundennummer", (f"F18 {sfx}", f"f18{sfx}@probe.de"))
    k = cur.fetchone(); kid, nr = str(k["id"]), k["kundennummer"]
    cur.execute("INSERT INTO websites (kunden_id, art, domain) VALUES (%s,'live',%s)", (kid, f"f18-{sfx}.example"))
user = {"email": "chef@test.de", "id": None}
data = ro.LoeschIn(bestaetigung=nr, export_uebergeben=True)
orig_d, orig_a = offboarding.dateien_entfernen, routes_websites.auftrag
offboarding.dateien_entfernen = lambda kid: False          # Dateifehler simulieren
def kaputt(d): raise HTTPException(500, "queue weg")
routes_websites.auftrag = kaputt                              # Worker-Auftrag schlägt fehl
r = ro.loeschen(kid, data, user)
chk("F18: Dateifehler → nicht vollständig, Rest benannt", r["ok"] and r["vollstaendig"] is False and r["offen"].get("uploads") and f"f18-{sfx}.example" in r["offen"].get("websites", []), r)
with db.tx("admin") as cur:
    cur.execute("SELECT geloescht_am, loeschung_rest FROM kunden WHERE id=%s", (kid,)); z = cur.fetchone()
chk("F18: Rest ist in der Datenbank festgehalten", z["geloescht_am"] and z["loeschung_rest"], z)
offboarding.dateien_entfernen = orig_d; routes_websites.auftrag = lambda d: None
r = ro.loeschen(kid, data, user)
chk("F18: Wiederholung räumt nur den Rest auf und schließt ab", r["vollstaendig"] is True and r["offen"] == {}, r)
with db.tx("admin") as cur:
    cur.execute("SELECT loeschung_rest FROM kunden WHERE id=%s", (kid,)); z = cur.fetchone()
chk("F18: Rest geleert", z["loeschung_rest"] is None, z)
try:
    ro.loeschen(kid, data, user); chk("F18: nach Abschluss erneut löschen abgelehnt", False)
except HTTPException as e:
    chk("F18: nach Abschluss erneut löschen abgelehnt", e.status_code == 400, e.detail)
# B05: offene Rechnung blockiert die Löschung
with db.tx("system") as cur:
    cur.execute("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'beendet') RETURNING id, kundennummer", (f"B05 {sfx}", f"b05{sfx}@probe.de")); k2 = cur.fetchone()
    cur.execute("INSERT INTO belege (kunden_id, art, status, nummer, brutto_cent, netto_cent, positionen) VALUES (%s,'rechnung','versendet',%s,10000,8403,'[]') RETURNING id", (k2["id"], f"B05-{sfx}"))
    bid = cur.fetchone()["id"]
try:
    ro.loeschen(str(k2["id"]), ro.LoeschIn(bestaetigung=k2["kundennummer"], export_uebergeben=True), user); chk("B05: offene Rechnung blockiert Löschung", False)
except HTTPException as e:
    chk("B05: offene Rechnung blockiert Löschung", e.status_code == 400 and f"B05-{sfx}" in e.detail, e.detail)
with db.tx("system") as cur:
    cur.execute("UPDATE belege SET status='bezahlt', bezahlt_cent=10000 WHERE id=%s", (bid,))
r = ro.loeschen(str(k2["id"]), ro.LoeschIn(bestaetigung=k2["kundennummer"], export_uebergeben=True), user)
chk("B05: nach Bezahlung ist Löschen möglich", r["ok"], r)
