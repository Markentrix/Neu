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
routes_websites.SITES = __import__("pathlib").Path("/var/tmp/pt/nzz-sites"); (routes_websites.SITES / "live" / f"f18-{sfx}.example").mkdir(parents=True, exist_ok=True)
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
offboarding.dateien_entfernen = orig_d; routes_websites.auftrag = lambda d: __import__("shutil").rmtree(routes_websites.SITES / "live" / d["name"], ignore_errors=True)   # Worker räumt sofort auf
routes_websites.SITES = __import__("pathlib").Path("/var/tmp/pt/nzz-sites"); (routes_websites.SITES / "live").mkdir(parents=True, exist_ok=True)   # kein Ordner mehr vorhanden = Nachweis der Entfernung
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

# ---- N05: Website-Ziele bleiben im Löschauftrag, angenommener Auftrag ist noch kein Nachweis, Prozessabbruch verliert nichts
import pathlib, json
with db.tx("system") as cur:
    cur.execute("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'beendet') RETURNING id, kundennummer", (f"N05 {sfx}", f"n05{sfx}@probe.de")); k3 = cur.fetchone()
    dom = f"n05-{sfx}.example"
    cur.execute("INSERT INTO websites (kunden_id, art, domain) VALUES (%s,'live',%s)", (k3["id"], dom))
kid3 = str(k3["id"]); data3 = ro.LoeschIn(bestaetigung=k3["kundennummer"], export_uebergeben=True)
site = routes_websites.SITES / "live" / dom; site.mkdir(parents=True, exist_ok=True); (site / "index.html").write_text("x")
aufträge = []
def kaputt2(d): raise HTTPException(500, "queue weg")
offboarding.dateien_entfernen = lambda kid: True
routes_websites.auftrag = kaputt2
r = ro.loeschen(kid3, data3, user)
chk("N05: Worker-Auftrag scheitert → Website als offen gemeldet", r["vollstaendig"] is False and r["offen"].get("websites") == [dom], r)
with db.tx("admin") as cur:
    cur.execute("SELECT count(*) AS n FROM websites WHERE kunden_id=%s", (kid3,)); n = cur.fetchone()["n"]
    cur.execute("SELECT loeschauftrag FROM kunden WHERE id=%s", (kid3,)); la = cur.fetchone()["loeschauftrag"]
chk("N05: Website-Datensätze sind gelöscht, das Ziel steht aber im gespeicherten Löschauftrag", n == 0 and la["websites"][0]["domain"] == dom, la)
routes_websites.auftrag = lambda d: aufträge.append(d)
r = ro.loeschen(kid3, data3, user)
chk("N05: Wiederholung führt den Website-Auftrag anhand der gespeicherten Domain erneut aus", aufträge == [{"aktion": "loeschen", "art": "live", "name": dom}], aufträge)
chk("N05: Auftrag angenommen, Ordner noch da → NICHT vollständig", r["vollstaendig"] is False and r["offen"].get("websites_wartet") == [dom], r)
r = ro.loeschen(kid3, data3, user)
chk("N05: sofortige Wiederholung legt keinen zweiten Auftrag ab", len(aufträge) == 1 and r["vollstaendig"] is False, aufträge)
import shutil; shutil.rmtree(site)       # Worker hat aufgeräumt
r = ro.loeschen(kid3, data3, user)
chk("N05: erst nach Nachweis (Ordner weg) vollständig", r["vollstaendig"] is True and r["offen"] == {}, r)
# Prozessabbruch zwischen Datenbanklöschung und Aufräumen: Zustand steht schon in der Transaktion
with db.tx("system") as cur:
    cur.execute("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'beendet') RETURNING id, kundennummer", (f"N05b {sfx}", f"n05b{sfx}@probe.de")); k4 = cur.fetchone()
    dom4 = f"n05b-{sfx}.example"; cur.execute("INSERT INTO websites (kunden_id, art, domain) VALUES (%s,'live',%s)", (k4["id"], dom4))
site4 = routes_websites.SITES / "live" / dom4; site4.mkdir(parents=True, exist_ok=True)
orig_auf = ro._aufraeumen
def abbruch(kid, auftrag): raise RuntimeError("Prozess abgebrochen")
ro._aufraeumen = abbruch
try: ro.loeschen(str(k4["id"]), ro.LoeschIn(bestaetigung=k4["kundennummer"], export_uebergeben=True), user)
except RuntimeError: pass
ro._aufraeumen = orig_auf
with db.tx("admin") as cur:
    cur.execute("SELECT geloescht_am, loeschung_rest, loeschauftrag FROM kunden WHERE id=%s", (str(k4["id"]),)); z = cur.fetchone()
chk("N05: Prozessabbruch: Rest und Ziele sind bereits gespeichert", z["geloescht_am"] and z["loeschung_rest"] and z["loeschauftrag"]["websites"][0]["domain"] == dom4, z)
r = ro.loeschen(str(k4["id"]), ro.LoeschIn(bestaetigung=k4["kundennummer"], export_uebergeben=True), user)
chk("N05: nach Abbruch setzt die Wiederholung fort (Auftrag für die gespeicherte Domain)", any(a["name"] == dom4 for a in aufträge) and r["vollstaendig"] is False, r)
shutil.rmtree(site4)
