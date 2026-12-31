"""B06: Closer-Ausfall erzeugt je Gespräch eine Admin-Aufgabe (keine automatische Umverteilung)."""
import os, sys, time
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from app import db, closerausfall
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:400])
db.open_pool()
sfx = str(int(time.time()))
st = (datetime.now(timezone.utc) + timedelta(days=5)).replace(hour=9, minute=0, second=0, microsecond=0)
with db.tx("system") as cur:
    cur.execute("INSERT INTO vertriebspartner (name,email,status) VALUES (%s,%s,'aktiv') RETURNING id", (f"CA {sfx}", f"ca{sfx}@v.de")); ok_ = cur.fetchone()["id"]
    cur.execute("INSERT INTO vertriebspartner (name,email,status) VALUES (%s,%s,'pausiert') RETURNING id", (f"CD {sfx}", f"cd{sfx}@v.de")); weg = cur.fetchone()["id"]
    for cid, tag, n in ((ok_, 5, "ok"), (weg, 6, "weg")):
        s = st + timedelta(days=tag - 5)
        cur.execute("INSERT INTO gespraechstermine (start,ende,name,email,token,closer_id) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id", (s, s + timedelta(minutes=30), f"B06 {n} {sfx}", f"b06{n}{sfx}@x.de", f"t{n}{sfx}", cid))
        if n == "weg": gid = cur.fetchone()["id"]
closerausfall.auto_lauf()
with db.tx("system") as cur:
    cur.execute("SELECT count(*) AS n FROM aufgaben WHERE auto_schluessel=%s", (f"closer-ausfall-{gid}",)); a = cur.fetchone()["n"]
    cur.execute("SELECT count(*) AS n FROM aufgaben WHERE titel LIKE %s", (f"%B06 ok {sfx}%",)); b = cur.fetchone()["n"]
chk("B06: Gespräch eines deaktivierten Closers → Aufgabe", a == 1, a)
chk("B06: Gespräch eines aktiven Closers → keine Aufgabe", b == 0, b)
closerausfall.auto_lauf()
with db.tx("system") as cur:
    cur.execute("SELECT count(*) AS n FROM aufgaben WHERE auto_schluessel=%s", (f"closer-ausfall-{gid}",)); a = cur.fetchone()["n"]
chk("B06: zweiter Lauf legt keine Dublette an", a == 1, a)
