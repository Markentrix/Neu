"""Audit F17: Kundenexport enthält Galerie (Metadaten + Originaldateien) und Aktuelles, bevor gelöscht wird."""
import os, sys, io, zipfile, json, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from app import db, offboarding
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:400])
db.open_pool()
sfx = str(int(time.time()))
with db.tx("system") as cur:
    cur.execute("INSERT INTO kunden (firma, email, status) VALUES (%s, %s, 'aktiv') RETURNING id", (f"Exportprobe {sfx}", f"exp{sfx}@probe.de"))
    kid = cur.fetchone()["id"]
    cur.execute("INSERT INTO galerie_eintraege (kunden_id, art, mime, titel, daten, groesse) VALUES (%s,'foto','image/webp','Foto',%s,5)", (kid, b"WEBP1"))
    cur.execute("INSERT INTO galerie_eintraege (kunden_id, art, mime, titel, daten, groesse) VALUES (%s,'video','video/mp4','Video',%s,5)", (kid, b"MP4v1"))
    cur.execute("INSERT INTO aktuelles (kunden_id, titel, text) VALUES (%s,'Neuigkeit','Text')", (kid,))
with db.tx("system") as cur:
    data = offboarding.export_zip(cur, kid)
z = zipfile.ZipFile(io.BytesIO(data)); namen = z.namelist()
chk("Galerie-Fotodatei im ZIP", any(n.startswith("galerie/") and n.endswith(".webp") for n in namen), namen)
chk("Galerie-Videodatei im ZIP", any(n.startswith("galerie/") and n.endswith(".mp4") for n in namen), namen)
chk("Originalbytes stimmen", any(z.read(n) == b"MP4v1" for n in namen if n.startswith("galerie/")))
chk("Galerie-Metadaten", len(json.loads(z.read("daten/galerie_eintraege.json"))) == 2)
chk("Aktuelles im Export", json.loads(z.read("daten/aktuelles.json"))[0]["titel"] == "Neuigkeit")
