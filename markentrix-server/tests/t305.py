"""N08: Der Kundenexport enthält die Shop-Produktbilder (auch Entwurfs-Artikel) samt Manifest; Fehler einzelner Bilder werden benannt statt verschwiegen."""
import os, sys, time, io, zipfile, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from app import db, offboarding
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:400])
db.open_pool()
sfx = str(int(time.time()))
with db.tx("system") as cur:
    cur.execute("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'gekuendigt') RETURNING id", (f"N08 {sfx}", f"n08{sfx}@probe.de")); kid = str(cur.fetchone()["id"])
    cur.execute("INSERT INTO shop_produkte (kunden_id, schluessel, name, preis_cent, aktiv) VALUES (%s,'kuerbis-mini','Kürbis',990,true) RETURNING id", (kid,)); p1 = cur.fetchone()["id"]
    cur.execute("INSERT INTO shop_produkte (kunden_id, schluessel, name, preis_cent, aktiv) VALUES (%s,'entwurf-x','Entwurf',500,false) RETURNING id", (kid,)); p2 = cur.fetchone()["id"]
    b1, b2, b3 = b"RIFFaaaaWEBPdata1", b"RIFFbbbbWEBPdata22", b"RIFFccccWEBPdata333"
    for p, d, srt in ((p1, b1, 1), (p1, b2, 2), (p2, b3, 1)):
        cur.execute("INSERT INTO shop_bilder (kunden_id, produkt_id, daten, groesse, w, h, alt, sort) VALUES (%s,%s,%s,%s,1200,900,'Alt',%s)", (kid, p, d, len(d), srt))
def exportieren():
    with db.tx("admin") as cur:
        return zipfile.ZipFile(io.BytesIO(offboarding.export_zip(cur, kid)))
z = exportieren(); namen = z.namelist()
bilder = [n for n in namen if n.startswith("shop/bilder/")]
chk("N08: alle drei Bilder (auch von Entwurfs-Artikel) im Export", len(bilder) == 3 and any("/entwurf-x/" in n for n in bilder), bilder)
inhalte = sorted(z.read(n) for n in bilder)
chk("N08: Bildinhalte sind byte-genau", inhalte == sorted([b1, b2, b3]))
m = json.loads(z.read("shop/MANIFEST.json"))
chk("N08: Manifest: 3 erwartet, 3 exportiert, vollständig", m["erwartet"] == 3 and len(m["exportiert"]) == 3 and m["vollstaendig"] and not m["fehlgeschlagen"], m)
meta = json.loads(z.read("daten/shop_bilder.json"))
chk("N08: Metadaten ohne Binärdaten", len(meta) == 3 and all("daten" not in x for x in meta), meta)
chk("N08: LIESMICH nennt shop/", "shop/" in z.read("LIESMICH.txt").decode())
# Fehlerfall: Größe weicht ab (beschädigtes Bild) wird im Manifest benannt, Export bricht nicht ab
with db.tx("system") as cur:
    cur.execute("UPDATE shop_bilder SET groesse = groesse + 5 WHERE produkt_id=%s AND sort=2", (p1,))
z = exportieren(); m = json.loads(z.read("shop/MANIFEST.json"))
chk("N08: beschädigtes Bild: Manifest unvollständig mit Grund, übrige Bilder da", not m["vollstaendig"] and len(m["fehlgeschlagen"]) == 1 and "Größe" in m["fehlgeschlagen"][0]["grund"] and len(m["exportiert"]) == 2, m)
chk("N08: FEHLER.txt vorhanden", "shop/FEHLER.txt" in z.namelist())
# Kunde ohne Shop: leeres Manifest, kein Fehler
with db.tx("system") as cur:
    cur.execute("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'gekuendigt') RETURNING id", (f"N08b {sfx}", f"n08b{sfx}@probe.de")); k2 = str(cur.fetchone()["id"])
with db.tx("admin") as cur:
    z2 = zipfile.ZipFile(io.BytesIO(offboarding.export_zip(cur, k2)))
m2 = json.loads(z2.read("shop/MANIFEST.json"))
chk("N08: Kunde ohne Shop: leeres, vollständiges Manifest", m2["erwartet"] == 0 and m2["vollstaendig"], m2)
