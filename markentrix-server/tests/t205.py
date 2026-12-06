"""Startcheck (lesend) und Hilfe-Rückmeldung mit Seite und Gerät."""
import httpx, time
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3500)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/spielregeln",json={"ablauf":"x","sagen":"x","datenschutz":"x","nach_termin":"x","hilfe":"","erreichbar":"","video_link":""})
d=a.get("/api/admin/startcheck").json()
t={x["titel"]:x for x in d["punkte"]}
chk("Startcheck liefert alle Punkte mit Status",len(d["punkte"])>=10 and all(x["status"] in ("ok","warn","fehlt") and x["hinweis"] for x in d["punkte"]) and "hinweis" in d,d)
chk("Erreichbarkeit leer = gelb",t["Spielregeln und Erreichbarkeit"]["status"]=="warn")
a.put("/api/admin/einstellungen/spielregeln",json={"ablauf":"x","sagen":"x","datenschutz":"x","nach_termin":"x","hilfe":"","erreichbar":"Mo bis Fr","video_link":""})
chk("Erreichbarkeit gesetzt = grün",{x["titel"]:x for x in a.get("/api/admin/startcheck").json()["punkte"]}["Spielregeln und Erreichbarkeit"]["status"]=="ok")
chk("Lead-Verteilung ist standardmäßig manuell",t["Lead-Verteilung"]["status"]=="ok" and "aus" in t["Lead-Verteilung"]["hinweis"])
chk("Ohne Login gesperrt",httpx.Client(base_url=B,headers=H).get("/api/admin/startcheck").status_code==401)
r=a.post("/api/hilfe/rueckmeldung",json={"frage":f"Test {sfx}","artikel":None,"geloest":False,"text":"Knopf tut nichts","seite":"/vertrieb#leads","geraet":"Handy"}).json()
chk("Rückmeldung nimmt Seite und Gerät an, gibt Erreichbarkeit zurück",r["ok"] and r["erreichbar"]=="Mo bis Fr",r)
o=[x for x in a.get("/api/admin/hilfe-rueckmeldungen").json()["offen"] if x["frage"]==f"Test {sfx}"]
chk("Admin sieht Seite und Gerät",len(o)==1 and o[0]["seite"]=="/vertrieb#leads" and o[0]["geraet"]=="Handy",o)
