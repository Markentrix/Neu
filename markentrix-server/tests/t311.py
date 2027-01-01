"""N05 (Altfälle): Löschprüfung findet verwaiste Upload-Ordner und Website-Ordner ohne Kunde und bereinigt Uploads; Websites nur per Namensbestätigung."""
import httpx, os, subprocess, time, uuid
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H,timeout=60); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
T=os.path.dirname(os.environ.get("UPLOAD_DIR","")) if os.environ.get("UPLOAD_DIR") else None
up=open("/proc/%s/environ"%subprocess.run(["pgrep","-f","uvicorn app.main:app --port 8000$"],capture_output=True,text=True).stdout.split()[0],"rb").read().split(b"\0")
env={x.split(b"=",1)[0].decode():x.split(b"=",1)[1].decode() for x in up if b"=" in x}
UP=env["UPLOAD_DIR"]; SITES=env["SITES_ROOT"]
sfx=str(int(time.time()))
waise=str(uuid.uuid4()); os.makedirs(f"{UP}/{waise}",exist_ok=True); open(f"{UP}/{waise}/x.txt","w").write("Rest")
dom=f"waise-{sfx}.example.de"; os.makedirs(f"{SITES}/live/{dom}",exist_ok=True); open(f"{SITES}/live/{dom}/index.html","w").write("x")
# aktiver Kunde mit Uploads darf nicht erfasst werden
kid=a.post("/api/admin/kunden",json={"firma":f"N05 aktiv {sfx}","email":f"n05{sfx}@kunde-extern.de"}).json()["id"]
os.makedirs(f"{UP}/{kid}",exist_ok=True); open(f"{UP}/{kid}/y.txt","w").write("bleibt")
p=a.get("/api/admin/loeschpruefung").json()
chk("Prüfung findet Waisen-Upload-Ordner",waise in p["waisen_uploads"],p)
chk("Prüfung findet Website-Ordner ohne Eigentümer",dom in p["waisen_websites"],p)
chk("Aktiver Kunde wird nicht als Waise gemeldet",kid not in p["waisen_uploads"])
chk("Prüfung meldet 'nicht sauber'",p["sauber"] is False)
r=a.post("/api/admin/loeschpruefung/uploads-bereinigen").json()
chk("Bereinigung entfernt den Waisen-Upload-Ordner",not os.path.exists(f"{UP}/{waise}") and r["entfernt"]>=1,r)
chk("Aktive Kundendateien bleiben",os.path.exists(f"{UP}/{kid}/y.txt"))
chk("Website-Ordner wird NICHT automatisch entfernt",os.path.isdir(f"{SITES}/live/{dom}") and dom in r["waisen_websites"])
chk("Audit-Eintrag",int(sql("select count(*) from audit_log where aktion='loeschpruefung_uploads_bereinigt'"))>=1)
import shutil; shutil.rmtree(f"{SITES}/live/{dom}",ignore_errors=True)
p2=a.get("/api/admin/loeschpruefung").json()
chk("Nach Bereinigung: keine Upload-Waisen mehr",waise not in p2["waisen_uploads"] and dom not in p2["waisen_websites"])
chk("Ohne Anmeldung gesperrt",httpx.get(B+"/api/admin/loeschpruefung",headers=H).status_code in (401,403))
