"""Globale Suche und Postfach-Übersicht."""
import httpx, time, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
sfx=str(int(time.time())); wort=f"Zebrafink{sfx}"
kid=a.post("/api/admin/kunden",json={"firma":f"{wort} GmbH","email":f"z{sfx}@k.de","ansprechpartner":"Zora Z","paket_code":"KI_ONE"}).json()["id"]
lid=a.post("/api/admin/leads",json={"firma":f"{wort} Lead","telefon":f"0511 79{sfx[-5:]}","ort":"Celle","plz":"29221","email":f"zl{sfx}@l.de","trotzdem":True}).json()["id"]
a.post(f"/api/admin/leads/{lid}/aktivitaet",json={"art":"notiz","inhalt":f"Spezialnotiz {wort} wichtig"})
a.post(f"/api/admin/kunden/{kid}/kontakte",json={"kanal":"telefon","notiz":f"Anruf wegen {wort}"})
a.post(f"/api/admin/kunden/{kid}/aufgaben",json={"titel":f"Aufgabe {wort}"}) if False else None
sql(f"insert into postfach_eingang (message_id,absender,betreff,art,kunden_id) values ('<s{sfx}@t>','zz{sfx}@k.de','Frage {wort}','eingang','{kid}')")
d=a.get("/api/admin/suche/alles",params={"q":wort}).json()
chk("Kunde gefunden",any(x["id"]==kid for x in d["kunden"]),d["kunden"])
chk("Lead gefunden",any(x["id"]==lid for x in d["leads"]))
chk("Notiz gefunden",any(wort in x["inhalt"] for x in d["notizen"]))
chk("Telefonat gefunden",any(wort in x["notiz"] for x in d["kontakte"]))
chk("Mail gefunden",any(wort in (x["betreff"] or "") for x in d["mails"]))
chk("Trefferzahl stimmt",d["treffer"]==sum(len(d[g]) for g in ("kunden","leads","belege","aufgaben","mails","notizen","kontakte")))
chk("Groß-/Kleinschreibung egal",a.get("/api/admin/suche/alles",params={"q":wort.lower()}).json()["treffer"]>=5)
chk("Kundennummer findet Kunden",any(x["id"]==kid for x in a.get("/api/admin/suche/alles",params={"q":sql(f"select kundennummer from kunden where id='{kid}'")}).json()["kunden"]))
chk("Zu kurz: 422",a.get("/api/admin/suche/alles",params={"q":"a"}).status_code==422)
chk("Zu lang: 422",a.get("/api/admin/suche/alles",params={"q":"x"*81}).status_code==422)
chk("Sonderzeichen % und _ sind keine Platzhalter",a.get("/api/admin/suche/alles",params={"q":"%%"}).json()["treffer"]==0 and a.get("/api/admin/suche/alles",params={"q":"__"}).json()["treffer"]==0)
chk("SQL-Zeichen unschädlich",a.get("/api/admin/suche/alles",params={"q":"'; drop table kunden;--"}).status_code==200 and sql("select count(*)>0 from kunden")=="t")
chk("Ohne Anmeldung gesperrt",httpx.get(B+"/api/admin/suche?q=test").status_code in (401,403))
u=a.get("/api/admin/postfach/uebersicht").json(); chk("Übersicht zählt neue Mail",u["neu"]>=1 and u["gesamt"]>=1,u)
