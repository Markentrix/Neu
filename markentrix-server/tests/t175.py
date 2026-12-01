"""Place-ID: ein API-Schlüssel (AIza…) wird abgelehnt und gelangt nie in öffentliche Links."""
import httpx, os, sys
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":PW})
KEY="AIzaSyA1234567890abcdefghijklmnopqrstu"
r=a.put("/api/admin/eigene-seite",json={"domain":"markentrix.de","place_id":KEY,"aktiv":True})
chk("Eigene Website: API-Schlüssel als Place-ID abgelehnt",r.status_code==400 and "API-Schlüssel" in r.text,r.text)
r=a.put("/api/admin/eigene-seite",json={"domain":"markentrix.de","place_id":"ChIJN1t_tDeuEmsRUsoyG83frY4","aktiv":False})
chk("Echte Place-ID (ChIJ…) wird gespeichert",r.status_code==200,r.text)
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from app import sitedienste as sd
out=sd.bewertungen_fuer({"kunden_id":"x","bew_place_id":KEY,"bew_link":"https://g.page/r/abc/review","bew_sterne":4.8,"bew_anzahl":12,"bew_cache":None,"bew_stand":None})
chk("Öffentliche Antwort enthält nie den Schlüssel, nutzt den Link und die Handzahlen",KEY not in str(out) and out["schreiben"]=="https://g.page/r/abc/review" and out["sterne"]==4.8 and out["quelle"]=="manuell",out)
try: sd.places_holen("k",KEY); chk("Google-Abruf mit Schlüssel als Place-ID wird verweigert",False)
except ValueError: chk("Google-Abruf mit Schlüssel als Place-ID wird verweigert",True)
