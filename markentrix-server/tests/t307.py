"""N10: Lead-Zusammenführung: Vorschau ohne Änderung, Bestätigung bei Konflikten, vollständige strukturierte Archivierung (keine Kürzung)."""
import os, sys, time, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from fastapi import HTTPException
from psycopg.types.json import Jsonb
from app import db, routes_leadmerge as rm
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:400])
def psql(q): return subprocess.run(["su", "postgres", "-c", f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""], capture_output=True, text=True)
db.open_pool()
sfx = str(int(time.time())); user = {"email": "chef@test.de", "id": None}
r = psql("CREATE TABLE IF NOT EXISTS n10_probe (lead_id uuid PRIMARY KEY REFERENCES leads(id) ON DELETE CASCADE, inhalt text, extra jsonb); GRANT ALL ON n10_probe TO mk_app")
def lead(n, **kw):
    with db.tx("system") as cur:
        cur.execute("INSERT INTO leads (firma, telefon, status, ansprechpartner, branche) VALUES (%s,%s,'neu',%s,%s) RETURNING id", (f"N10 {n} {sfx}", f"0517{n}{sfx}", kw.get("ap"), kw.get("br")))
        return str(cur.fetchone()["id"])
A, B = lead("A", ap="Frau Alt", br="Kfz"), lead("B", ap="Herr Doppel")
lang = "x" * 5000
with db.tx("system") as cur:
    cur.execute("INSERT INTO n10_probe (lead_id, inhalt, extra) VALUES (%s,'bleibt',%s), (%s,%s,%s)", (A, Jsonb({"k": 1}), B, lang, Jsonb({"tief": {"liste": list(range(50))}})))
    cur.execute("INSERT INTO lead_gespraechsbogen (lead_id, antworten) VALUES (%s,%s), (%s,%s)", (A, Jsonb({"f1": "A1"}), B, Jsonb({"f1": "B1", "f2": "nur B"})))
def zaehle(q, *a):
    with db.tx("admin") as cur:
        cur.execute(q, a); return cur.fetchone()["n"]
v = None
with db.tx("admin") as cur:
    pass
# Vorschau
from app.routes_leadmerge import zusammenfuehren_vorschau, zusammenfuehren, zusammenfuehrungen
v = zusammenfuehren_vorschau(A, B, user)
chk("N10: Vorschau nennt Konflikttabelle, abweichende Antwort und abweichendes Feld", v["konflikte"].get("n10_probe") == 1 and "f1" in v["bogen_abweichend"] and "ansprechpartner" in v["felder_abweichend"] and v["braucht_bestaetigung"], v)
chk("N10: Vorschau ändert nichts (beide Leads, Proben und Bogen unverändert)", zaehle("SELECT count(*) AS n FROM leads WHERE id IN (%s,%s)", A, B) == 2 and zaehle("SELECT count(*) AS n FROM n10_probe") == 2 and zaehle("SELECT count(*) AS n FROM lead_merge_archiv WHERE behalten_id=%s", A) == 0)
# ohne Bestätigung
try: zusammenfuehren(A, rm.MergeIn(mit=B), user); chk("N10: ohne Bestätigung → 409", False)
except HTTPException as e: chk("N10: ohne Bestätigung → 409 mit Vorschau", e.status_code == 409 and e.detail["fehler"] == "konflikte" and e.detail["vorschau"]["konflikte"]["n10_probe"] == 1, e.detail)
chk("N10: nach 409 ist nichts verändert", zaehle("SELECT count(*) AS n FROM leads WHERE id=%s", B) == 1 and zaehle("SELECT count(*) AS n FROM lead_merge_archiv WHERE behalten_id=%s", A) == 0)
# mit Bestätigung
r = zusammenfuehren(A, rm.MergeIn(mit=B, konflikte_bestaetigt=True), user)
chk("N10: Zusammenführung mit Bestätigung, Archiv-ID geliefert", r["ok"] and r["archiv"] and r["nicht_uebernommen"] == {"n10_probe": 1}, r)
arch = zusammenfuehrungen(A, user)
chk("N10: ein Archiveintrag", len(arch) == 1)
a0 = arch[0]
chk("N10: komplette Zeile des gelöschten Leads archiviert", a0["geloescht_lead"]["firma"] == f"N10 B {sfx}" and a0["geloescht_lead"]["ansprechpartner"] == "Herr Doppel", a0["geloescht_lead"])
row = a0["konflikte"]["n10_probe"][0]
chk("N10: Konfliktzeile ungekürzt (5000 Zeichen) und strukturiert (verschachteltes JSON)", len(row["inhalt"]) == 5000 and row["extra"]["tief"]["liste"][49] == 49, len(row["inhalt"]))
chk("N10: Bogen beider Seiten und abweichende Antwort archiviert", a0["bogen"]["doppelt"]["f2"] == "nur B" and a0["bogen"]["abweichend"]["f1"] == {"behalten": "A1", "doppelt": "B1"} and a0["bogen"]["behalten"]["f1"] == "A1", a0["bogen"])
chk("N10: Verlauf verweist auf das Archiv", zaehle("SELECT count(*) AS n FROM lead_aktivitaeten WHERE lead_id=%s AND inhalt LIKE '%%vollständig archiviert (Archiv%%'", A) == 1)
chk("N10: Ergänzung 'f2' im Bogen des behaltenen Leads", zaehle("SELECT count(*) AS n FROM lead_gespraechsbogen WHERE lead_id=%s AND antworten ? 'f2'", A) == 1)
# ohne Konflikte: keine Bestätigung nötig
C, D = lead("C", br="Kfz"), lead("D", ap="Frau D")
with db.tx("system") as cur: cur.execute("UPDATE leads SET telefon=(SELECT telefon FROM leads WHERE id=%s) WHERE id=%s", (C, D))
r = zusammenfuehren(C, rm.MergeIn(mit=D), user)
chk("N10: ohne Konflikte geht es ohne Bestätigung, Archiv trotzdem angelegt", r["ok"] and not r["nicht_uebernommen"] and zaehle("SELECT count(*) AS n FROM lead_merge_archiv WHERE behalten_id=%s", C) == 1, r)
psql("DROP TABLE IF EXISTS n10_probe")
