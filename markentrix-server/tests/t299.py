"""B02: Kapazität je Closer – zwei Closer dürfen parallel Gespräche führen, ein Closer nur eines; ohne Closer bleibt es bei einem."""
import os, sys, time
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from app import db, kapazitaet as k
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:300])
db.open_pool()
S = datetime(2027, 3, 3, 9, 0, tzinfo=timezone.utc); E = S + timedelta(minutes=30)
c1 = {"id": "c1", "abwesend_von": None, "abwesend_bis": None, "sperrzeiten": []}
c2 = {"id": "c2", "abwesend_von": None, "abwesend_bis": None, "sperrzeiten": []}
g1 = [(S, E, "c1", "g1")]
chk("Ohne Closer: ein Gespräch zur Zeit (wie bisher)", not k.frei([], g1, [], S, E) and k.frei([], [], [], S, E))
chk("Zwei Closer: zweites Gespräch zur gleichen Zeit erlaubt", k.frei([c1, c2], g1, [], S, E))
chk("Zwei Closer: Closer 1 ist belegt, Closer 2 frei", not k.frei([c1, c2], g1, [], S, E, closer_id="c1") and k.frei([c1, c2], g1, [], S, E, closer_id="c2"))
g2 = g1 + [(S, E, "c2", "g2")]
chk("Beide Closer belegt: Zeit nicht mehr frei", not k.frei([c1, c2], g2, [], S, E))
chk("Überlappend verschoben beginnend zählt auch", not k.frei([c1, c2], g2, [], S + timedelta(minutes=15), E + timedelta(minutes=15)))
chk("Eigenes Gespräch ausgenommen (Verschieben)", k.frei([c1, c2], g2, [], S, E, closer_id="c1", ausser_id="g1"))
ab = dict(c2, abwesend_von=S.date(), abwesend_bis=S.date())
chk("Ein Closer abwesend: nur noch ein Gespräch", not k.frei([c1, ab], g1, [], S, E))
chk("Alle Closer abwesend: der Admin-Platz bleibt (Kapazität mindestens 1)", k.frei([ab], [], [], S, E) and not k.frei([ab], g1, [], S, E))
chk("Admin-Kalender-Blockade sperrt für alle", not k.frei([c1, c2], [], [(S, E)], S, E) and k.frei([c1, c2], [], [(S, E)], S, E, sperren_beachten=False))
