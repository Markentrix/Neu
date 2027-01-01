"""Audit F12: Terminwahl auf der Angebotsseite ordnet das Gespräch dem Closer des Leads zu."""
import os, sys, time, subprocess
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from app import db, routes_angebottermin as at
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:400])
db.open_pool()
sfx = str(int(time.time()))
with db.tx("system") as cur:
    cur.execute("INSERT INTO vertriebspartner (name, email, status, unterrolle) VALUES (%s,%s,'aktiv','closer') RETURNING id", (f"Closer F12 {sfx}", f"c{sfx}@v.de")); cid = cur.fetchone()["id"]
    cur.execute("INSERT INTO benutzer (email, name, rolle, vertriebspartner_id, aktiv, passwort_hash) VALUES (%s,%s,'vertrieb',%s,true,'x')", (f"cb{sfx}@v.de", "Closer F12", cid))
    cur.execute("INSERT INTO leads (firma, closer_id, status) VALUES (%s,%s,'neu') RETURNING id", (f"Lead F12 {sfx}", cid)); lid = cur.fetchone()["id"]
    cur.execute("INSERT INTO belege (art, status, nummer, lead_id, brutto_cent, netto_cent, positionen) VALUES ('angebot','versendet',%s,%s,1000,840,'[]') RETURNING id", (f"AF12-{sfx}", lid)); bid = cur.fetchone()["id"]
tag = datetime.now(timezone.utc) + timedelta(days=9)
tag = tag.replace(hour=9, minute=30, second=0, microsecond=0)
b = {"id": bid, "status": "versendet", "terminvorschlaege": [tag.isoformat()], "empfaenger": {"firma": "X", "email": f"x{sfx}@kunde.de"}, "lead_firma": "X", "lead_id": lid, "nummer": f"AF12-{sfx}"}
with db.tx("system") as cur:
    g = at.waehlen(cur, b, tag.isoformat())
with db.tx("system") as cur:
    cur.execute("SELECT closer_id FROM gespraechstermine WHERE id=%s", (g["id"],)); z = cur.fetchone()
chk("Gespräch aus dem Angebot trägt die closer_id des Leads", str(z["closer_id"]) == str(cid), z)
chk("Rückgabe enthält den Closer für Push und Mail", g.get("closer") and str(g["closer"]["id"]) == str(cid), g.get("closer"))
