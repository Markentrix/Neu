"""Audit F09: parallele Zahlungsbuchungen überschreiten den Rechnungsbetrag nicht."""
import os, sys, time, threading
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from fastapi import HTTPException
from app import db, zahlungen
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:400])
db.open_pool()
sfx = str(int(time.time()))
with db.tx("system") as cur:
    cur.execute("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'aktiv') RETURNING id", (f"F09 {sfx}", f"f09{sfx}@probe.de"))
    kid = cur.fetchone()["id"]
    cur.execute("""INSERT INTO belege (kunden_id, art, status, nummer, brutto_cent, netto_cent, positionen)
                   VALUES (%s,'rechnung','gestellt',%s,10000,8403,'[]') RETURNING id""", (kid, f"F09-{sfx}"))
    bid = cur.fetchone()["id"]
erg = []
bar = threading.Barrier(2)
def lauf():
    try:
        with db.tx("admin") as cur:
            cur.execute("SELECT * FROM belege WHERE id=%s", (bid,)); b = cur.fetchone()
            bar.wait(timeout=10)
            zahlungen.buche(cur, b, 7000)
            time.sleep(0.5)       # Transaktion absichtlich offen halten, damit die zweite warten muss
        erg.append("ok")
    except HTTPException:
        erg.append("abgelehnt")
    except Exception as e:
        erg.append("fehler " + repr(e))
ts = [threading.Thread(target=lauf) for _ in range(2)]
[t.start() for t in ts]; [t.join() for t in ts]
with db.tx("admin") as cur:
    cur.execute("SELECT coalesce(sum(betrag_cent),0) AS s FROM beleg_zahlungen WHERE beleg_id=%s", (bid,)); s = cur.fetchone()["s"]
chk("Zwei parallele Zahlungen à 70 € auf 100 €: genau eine gebucht", sorted(erg) == ["abgelehnt", "ok"] and s == 7000, (erg, s))
