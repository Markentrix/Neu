"""Handgeschriebenes Angebot: Beschreibungen der Positionen und monatlich wiederkehrende Positionen stehen im PDF."""
import httpx, time, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:700])
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+1820)
a=httpx.Client(base_url=B,headers=H,timeout=90); a.post("/api/login",json={"email":"chef@test.de","password":PW})
kid=a.post("/api/admin/kunden",json={"firma":f"Beleg {sfx} GmbH","ansprechpartner":"Kai Beleg","email":f"b{sfx}@k.de","telefon":f"0511 82{sfx[-5:]}","strasse":"Weg 1","plz":"29221","ort":"Celle"}).json()["id"]
pos=[{"text":"Website","menge":1,"einheit":"","preis_cent":109900,"beschreibung":"Bis zu sieben Seiten, Deutsch und Englisch\nPortal-Login nach Rollen\nGoogle-Profil einmalig überarbeitet"},
     {"text":"Hosting, Pflege und Wartung","menge":1,"einheit":"","preis_cent":3990,"monatlich":True,"beschreibung":"Updates und Sicherungen"},
     {"text":"Social Media Paket","menge":1,"einheit":"","preis_cent":99900,"monatlich":True,"beschreibung":"Contentplan mit Freigabe\nPosting auf Instagram und Facebook"}]
r=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"angebot","betreff":"Angebot wie besprochen","positionen":pos}); chk("Entwurf",r.status_code==200,r.text); bid=r.json()["id"]
g=a.get(f"/api/admin/kunden/{kid}/belege/{bid}").json() if a.get(f"/api/admin/kunden/{kid}/belege/{bid}").status_code==200 else {}
open("/var/tmp/pt/t182.pdf","wb").write(a.get(f"/api/admin/belege/{bid}/pdf").content)
t=subprocess.run(["pdftotext","-layout","/var/tmp/pt/t182.pdf","-"],capture_output=True,text=True).stdout
chk("Beschreibung der Einmal-Position steht im PDF",all(x in t for x in ("Bis zu sieben Seiten","Portal-Login nach Rollen","Google-Profil einmalig")),t[:900])
chk("Beschreibungen der Monatspositionen stehen im PDF",all(x in t for x in ("Updates und Sicherungen","Contentplan mit Freigabe","Posting auf Instagram")))
chk("Eigene Tabelle „Monatlich wiederkehrend“ mit Summe",("Monatlich wiederkehrend" in t) and ("1.038,90" in t),t[-900:])
chk("Netto oben nur die Einmalsumme (1.099,00 €), nicht die Monatsbeträge",t.count("1.099,00")>=2 and "2.137,90" not in t)
chk("Monatsbeträge nicht in der Bruttosumme (1.307,81 €)","1.307,81" in t)
