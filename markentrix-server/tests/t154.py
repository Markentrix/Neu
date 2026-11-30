import subprocess
"""Zeitleiste bei Kunde und Lead (Admin, Vertrieb)."""
import httpx, time, re, email, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
def token(adr):
    time.sleep(1.2)
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m) or "")
            if g: return g.group(1)
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":open("/var/tmp/pt/adminpw").read().strip()})
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","bank":"Testbank","kleinunternehmer":False,"mwst_satz":19})
sfx=str(int(time.time()))
k=a.post("/api/admin/kunden",json={"firma":f"Zeitkunde {sfx}","ansprechpartner":"Zora Zeit","email":f"zz{sfx}@k.de","telefon":"0511 123456","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json(); kid=k["id"]
httpx.post(B+"/api/einladung",headers=H,json={"token":token(f"zz{sfx}@k.de"),"password":"InhaberPasswort1"})
c=httpx.Client(base_url=B,headers=H); c.post("/api/login",json={"email":f"zz{sfx}@k.de","password":"InhaberPasswort1"})
a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"rechnung","betreff":"Z","positionen":[{"text":"L","menge":1,"einheit":"","preis_cent":10000}]})
rid=a.get(f"/api/admin/kunden/{kid}/belege").json()[0]["id"]; a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","steuernummer":"12/345/67890","zahlungsziel_tage":14,"mwst_satz":19,"kleinunternehmer":False}); subprocess.run(["su","postgres","-c","psql -q -h /var/tmp/pgtest -p 54329 markentrix -c \"update kunden set strasse=coalesce(nullif(strasse,''),'Teststr. 1'), plz=coalesce(nullif(plz,''),'29221'), ort=coalesce(nullif(ort,''),'Celle')\""],capture_output=True); a.post(f"/api/admin/belege/{rid}/ausstellen"); a.post(f"/api/admin/belege/{rid}/senden")
z=a.get(f"/api/admin/kunden/{kid}/zeitleiste"); chk("Zeitleiste lädt",z.status_code==200,z.text[:200]); d=z.json()
arten={e["art"] for e in d["eintraege"]}; chk("Mail, Anmeldung und Aktion enthalten",{"mail","anmeldung","aktion"}<=arten,arten)
chk("Neueste zuerst",all(d["eintraege"][i]["zeit"]>=d["eintraege"][i+1]["zeit"] for i in range(len(d["eintraege"])-1)))
chk("Aktionen lesbar übersetzt",any(e["titel"]=="Beleg per Mail gesendet" for e in d["eintraege"]),[e["titel"] for e in d["eintraege"] if e["art"]=="aktion"])
chk("Anmeldung ohne Login-Aktion doppelt",not any(e["art"]=="aktion" and e["titel"].lower().startswith("login") for e in d["eintraege"]))
chk("Als Nächstes: offene Rechnung",len(d["naechste"]["rechnungen"])==1,d["naechste"])
f=a.get(f"/api/admin/kunden/{kid}/zeitleiste",params={"art":"mail"}).json(); chk("Filter nach Art",f["eintraege"] and {e["art"] for e in f["eintraege"]}=={"mail"})
chk("Unbekannte Art: 400",a.get(f"/api/admin/kunden/{kid}/zeitleiste",params={"art":"x"}).status_code==400)
chk("Unbekannter Kunde: 404",a.get("/api/admin/kunden/00000000-0000-0000-0000-000000000000/zeitleiste").status_code==404)
chk("Kunde darf nicht",c.get(f"/api/admin/kunden/{kid}/zeitleiste").status_code in (401,403))
# Lead + Vertrieb
pr=a.post("/api/admin/vertrieb/partner",json={"name":"Zeit Vertrieb","email":f"zv{sfx}@v.de"}).json(); pid=pr["id"]
lk=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":f"zv{sfx}@v.de","per_mail":False}).json()["einladungslink"].replace(B,"")
httpx.post(B+"/api/einladung",headers=H,json={"token":re.search(r"token=([A-Za-z0-9_-]+)",lk).group(1),"password":"VeraPasswort123456"})
v=httpx.Client(base_url=B,headers=H); v.post("/api/login",json={"email":f"zv{sfx}@v.de","password":"VeraPasswort123456"})
l1=a.post("/api/admin/leads",json={"firma":f"Zeitlead {sfx}","telefon":f"0511 79{sfx[-5:]}","ort":"Celle","plz":"29221","email":f"zl{sfx}@lead.de","vertriebspartner_id":pid,"trotzdem":True}).json()["id"]
l2=a.post("/api/admin/leads",json={"firma":f"Fremdzeit {sfx}","telefon":f"0511 80{sfx[-5:]}","ort":"Celle","plz":"29221","email":f"fz{sfx}@lead.de","trotzdem":True}).json()["id"]
a.post(f"/api/admin/leads/{l1}/aktivitaet",json={"art":"notiz","inhalt":"Rückruf vereinbart"})
zl=a.get(f"/api/admin/leads/{l1}/zeitleiste"); chk("Admin: Lead-Zeitleiste mit Notiz",zl.status_code==200 and any(e["art"]=="notiz" and "Rückruf" in (e["detail"] or "") for e in zl.json()["eintraege"]),zl.text[:200])
r=v.get(f"/api/vertrieb/leads/{l1}/zeitleiste"); chk("Vertriebler: eigener Lead",r.status_code==200 and isinstance(r.json()["eintraege"],list),r.text[:200])
chk("Vertriebler: fremder Lead 404",v.get(f"/api/vertrieb/leads/{l2}/zeitleiste").status_code==404)
chk("Vertriebler: Admin-Weg gesperrt",v.get(f"/api/admin/leads/{l1}/zeitleiste").status_code in (401,403))
