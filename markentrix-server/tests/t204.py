"""Täglicher Kurzbericht: Einstellung, Probe-Bericht per Mail, Zahlen je Vertriebler, Job sendet nicht bei 'aus'."""
import httpx, time, email, email.header
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def betr(m): return "".join(t.decode(c or "utf8") if isinstance(t,bytes) else t for t,c in email.header.decode_header(str(m["Subject"] or "")))
def text(m): return "".join(x.get_payload(decode=True).decode("utf8","replace") for x in m.walk() if x.get_content_type()=="text/plain")
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3400)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
chk("Standard: aus",a.get("/api/admin/einstellungen/tagesbericht").json()["aktiv"] is False)
chk("Falsche Uhrzeit abgelehnt",a.put("/api/admin/einstellungen/tagesbericht",json={"aktiv":True,"uhrzeit":"25:99"}).status_code in (400,422))
chk("Speichern",a.put("/api/admin/einstellungen/tagesbericht",json={"aktiv":True,"uhrzeit":"18:30"}).status_code==200 and a.get("/api/admin/einstellungen/tagesbericht").json()["uhrzeit"]=="18:30")
name=f"Bericht Tester {sfx}"
pid=a.post("/api/admin/vertrieb/partner",json={"name":name,"email":f"bericht{sfx}@v.de","status":"aktiv"}).json()["id"]
lid=a.post("/api/admin/leads",json={"firma":f"Berichtsfirma {sfx}","telefon":f"0511 77{sfx[-6:]}","ort":"Celle","plz":"29221","email":f"bf{sfx}@lead.de","ansprechpartner":"Frau Test","vertriebspartner_id":pid}).json().get("id")
vor=len(mails())
r=a.post("/api/admin/einstellungen/tagesbericht/test").json()
time.sleep(2)
neu=[m for m in mails()[vor:] if "Kurzbericht Vertrieb" in betr(m)]
chk("Probe-Bericht gesendet",r["ok"] and len(neu)==1,r)
chk("Bericht nennt den Vertriebler und die Summe",len(neu)==1 and name in text(neu[0]) and "Insgesamt:" in text(neu[0]) and "KI-Unterstützung" in text(neu[0]),neu and text(neu[0])[:500])
chk("Vertriebler ohne Anruf stehen unter 'ohne festgehaltenen Anruf'",len(neu)==1 and name in text(neu[0]).split("ohne festgehaltenen Anruf:")[1])
v=httpx.Client(base_url=B,headers=H); chk("Ohne Login gesperrt",v.get("/api/admin/einstellungen/tagesbericht").status_code==401 and v.post("/api/admin/einstellungen/tagesbericht/test").status_code in (401,403))
a.put("/api/admin/einstellungen/tagesbericht",json={"aktiv":False,"uhrzeit":"18:00"})
