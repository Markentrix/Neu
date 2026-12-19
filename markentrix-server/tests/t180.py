"""Setter, Closer, Vertriebsleiter: Rollen, Closer-Zuteilung, Sicht des Closers, Übergabe (auch in der Kundenakte), Provisionsaufteilung und Leiter-Aufschlag (ab Werk aus)."""
import httpx, time, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+1800)
a=httpx.Client(base_url=B,headers=H,timeout=90); a.post("/api/login",json={"email":"chef@test.de","password":PW})
def partner(name,rolle=None):
    p=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} {sfx}","email":f"{name.lower()}{sfx}@v.de","status":"aktiv"}).json(); pid=p["id"]
    l=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":f"{name.lower()}{sfx}@v.de","per_mail":False}).json()["einladungslink"].replace(B,"")
    httpx.post(B+"/api/einladung",headers=H,json={"token":l.split("token=")[1],"password":name+"Passwort123456"})
    c=httpx.Client(base_url=B,headers=H,timeout=90); c.post("/api/login",json={"email":f"{name.lower()}{sfx}@v.de","password":name+"Passwort123456"})
    if rolle: assert a.patch(f"/api/admin/vertrieb/partner/{pid}",json={"unterrolle":rolle}).status_code==200
    return pid,c
L,cl=partner("Leiter","leiter"); S,cs=partner("Setter","setter"); C,cc=partner("Closer","closer"); X,cx=partner("Fremd")
chk("Standardrolle ist „Setter und Closer“",sql(f"select unterrolle from vertriebspartner where id='{X}'")=="beides")
chk("Unbekannte Rolle: 400",a.patch(f"/api/admin/vertrieb/partner/{X}",json={"unterrolle":"boss"}).status_code==400)
chk("Anwerben nur durch einen Leiter",a.patch(f"/api/admin/vertrieb/partner/{S}",json={"angeworben_von":X}).status_code==400)
chk("Nicht von sich selbst angeworben",a.patch(f"/api/admin/vertrieb/partner/{L}",json={"angeworben_von":L}).status_code==400)
chk("Setter und Closer von Leiter angeworben",a.patch(f"/api/admin/vertrieb/partner/{S}",json={"angeworben_von":L}).status_code==200 and a.patch(f"/api/admin/vertrieb/partner/{C}",json={"angeworben_von":L}).status_code==200)
chk("Partnerliste zeigt Rolle",[p for p in a.get("/api/admin/vertrieb/partner").json() if p["id"]==S][0]["unterrolle"]=="setter")
chk("Meine Rolle",cs.get("/api/vertrieb/rolle").json()["unterrolle"]=="setter" and cl.get("/api/vertrieb/rolle").json()["leiter"] is True)
chk("Team nur für den Leiter",cs.get("/api/vertrieb/team").status_code==403 and len(cl.get("/api/vertrieb/team").json()["mitglieder"])==2)
# Lead des Setters
lid=a.post("/api/admin/leads",json={"firma":f"Rolle {sfx} GmbH","telefon":f"0511 80{sfx[-5:]}","ort":"Celle","plz":"29221","email":f"rolle{sfx}@lead.de","ansprechpartner":"Frau Rolle"}).json()["id"]
a.patch(f"/api/admin/leads/{lid}",json={"vertriebspartner_id":S})
chk("Setter sieht seinen Lead, Closer noch nicht",cs.get(f"/api/vertrieb/leads/{lid}").status_code==200 and cc.get(f"/api/vertrieb/leads/{lid}").status_code==404)
chk("Setter trägt die Übergabe ein",cs.put(f"/api/vertrieb/leads/{lid}/gespraechsbogen",json={"u_gesehen":"Die Seite lädt 9 Sekunden","u_zitate":"Abends geht keiner ran","u_einwaende":"Zu teuer – Beispiel gezeigt","u_hinweise":"Frau entscheidet mit","A":5,"W":2000}).status_code==200)
chk("Setter-Rolle kann nicht Closer werden",a.put(f"/api/admin/leads/{lid}/closer",json={"closer_id":S}).status_code==400 and a.put(f"/api/admin/leads/{lid}/closer",json={"closer_id":X+"x"}).status_code==404)
chk("Closer-Zuteilung nur durch Admin",cs.put(f"/api/admin/leads/{lid}/closer",json={"closer_id":C}).status_code in (401,403))
r=a.put(f"/api/admin/leads/{lid}/closer",json={"closer_id":C}); chk("Admin teilt den Closer zu",r.status_code==200,r.text)
chk("Closer sieht den Lead jetzt und er steht in „Meine Leads“",cc.get(f"/api/vertrieb/leads/{lid}").status_code==200 and any(x["id"]==lid for x in cc.get("/api/vertrieb/leads").json()))
chk("Fremder Vertriebler sieht ihn nicht",cx.get(f"/api/vertrieb/leads/{lid}").status_code==404)
u=cc.get(f"/api/vertrieb/leads/{lid}/uebergabe").json()
chk("Übergabe zeigt Betrieb, Zitate, Einwände, Hinweise, Setter",u["betrieb"].startswith("Rolle") and u["zitate"]=="Abends geht keiner ran" and "Zu teuer" in u["einwaende"] and u["hinweise"]=="Frau entscheidet mit" and u["setter"].startswith("Setter") and u["closer"].startswith("Closer") and "5 Anfragen" in u["zahlen"],u)
chk("Closer darf bearbeiten (Bogen, Zusammenfassung)",cc.put(f"/api/vertrieb/leads/{lid}/gespraechsbogen",json={**cc.get(f"/api/vertrieb/leads/{lid}/gespraechsbogen").json()["antworten"],"ziel":"Mehr Termine"}).status_code==200 and cc.post(f"/api/vertrieb/leads/{lid}/zusammenfassung/entwurf").status_code==200)
chk("Fremder bekommt keine Übergabe",cx.get(f"/api/vertrieb/leads/{lid}/uebergabe").status_code==404)
# zum Kunden machen
r=a.post(f"/api/admin/leads/{lid}/zu-kunde",json={"paket_code":"KI_ONE","beginn":"2026-08-01"}); chk("Lead wird Kunde",r.status_code==200,r.text)
time.sleep(1.5); chk("Setter bekommt die Abschluss-Meldung",sql(f"select count(*) from benachrichtigungen where titel like 'Abschluss%' and url='/vertrieb#lead/{lid}' and benutzer_id in (select id from benutzer where vertriebspartner_id='{S}')")=="1")
chk("Closer bekommt sie nicht als Setter",sql(f"select count(*) from benachrichtigungen where titel like 'Abschluss%' and url='/vertrieb#lead/{lid}' and benutzer_id in (select id from benutzer where vertriebspartner_id='{C}')")=="0")
kid=sql(f"select kunden_id from leads where id='{lid}'")
chk("Kunde kennt Setter und Closer",sql(f"select vertriebspartner_id||'/'||closer_id from kunden where id='{kid}'")==f"{S}/{C}")
ku=a.get(f"/api/admin/kunden/{kid}/uebergabe").json()
chk("Übergabe liegt in der Kundenakte",ku["uebergabe"] and ku["uebergabe"]["zitate"]=="Abends geht keiner ran" and ku["uebergabe"]["setter"].startswith("Setter"),ku)
sql(f"update buchungen set status='aktiv' where kunden_id='{kid}'")
sql("update provisionsregeln set status='freigegeben' where art='laufend'")
def vorschau():
    return [z for z in a.post("/api/admin/vertrieb/provisionen/berechnen",json={"monat":"2026-10","vorschau":True}).json()["zeilen"] if z["kunden_id"]==kid]
z=vorschau(); chk("Ab Werk: nur der Setter bekommt die volle Provision",len(z)==1 and str(z[0]["pid"])==S and z[0]["art"]=="laufend" and z[0]["betrag_cent"]>0,z)
voll=z[0]["betrag_cent"]; basis=z[0]["basis_cent"]
chk("Einstellung prüfen: Anteil über 100 abgelehnt",a.put("/api/admin/vertrieb/rollen-einstellung",json={"aufteilung_aktiv":True,"setter_anteil":101}).status_code==422)
chk("Einstellung nur für Admin",cl.put("/api/admin/vertrieb/rollen-einstellung",json={"aufteilung_aktiv":True}).status_code in (401,403))
a.put("/api/admin/vertrieb/rollen-einstellung",json={"aufteilung_aktiv":True,"setter_anteil":25,"leiter_aktiv":False,"leiter_prozent":5})
z=vorschau(); s=[x for x in z if x["rolle"]=="Setter"]; c=[x for x in z if x["rolle"]=="Closer"]
chk("Aufteilung B: Setter 25 %, Closer 75 % der Provision, Summe unverändert",len(z)==2 and s and c and str(s[0]["pid"])==S and str(c[0]["pid"])==C and s[0]["betrag_cent"]+c[0]["betrag_cent"]==voll and abs(s[0]["betrag_cent"]-voll*0.25)<=1,z)
a.put("/api/admin/vertrieb/rollen-einstellung",json={"aufteilung_aktiv":True,"setter_anteil":25,"leiter_aktiv":True,"leiter_prozent":5})
z=vorschau(); l=[x for x in z if x["art"]=="leiter"]
chk("Leiter-Aufschlag 5 % der Basis als eigene Zeile, einmal je Abschluss",len(z)==3 and len(l)==1 and str(l[0]["pid"])==L and l[0]["betrag_cent"]==round(basis*5/100),z)
r=a.post("/api/admin/vertrieb/provisionen/berechnen",json={"monat":"2026-10","vorschau":False}).json(); chk("Berechnen legt die Zeilen an",r["angelegt"]>=3,r)
chk("Zweites Berechnen doppelt nichts",a.post("/api/admin/vertrieb/provisionen/berechnen",json={"monat":"2026-10","vorschau":False}).json()["angelegt"]==0)
chk("Closer sieht seine Provision, Leiter seinen Aufschlag",sql(f"select count(*) from provisionen where vertriebspartner_id='{C}' and kunden_id='{kid}'")=="1")
t=cl.get("/api/vertrieb/team").json(); chk("Leiter-Team zeigt Summe",t["leiter_provision_cent"]==round(basis*5/100) and t["leiter_aktiv"],t)
chk("Leiter-Zeile im Provisionsverlauf des Leiters",any(x["art"]=="leiter" for x in cl.get("/api/vertrieb/provisionen").json()))
a.put("/api/admin/vertrieb/rollen-einstellung",json={"aufteilung_aktiv":False,"setter_anteil":25,"leiter_aktiv":False,"leiter_prozent":5})
chk("Aufteilung wieder aus: voller Betrag beim Setter",len(vorschau())==1)
chk("Closer-Zuteilung aufheben",a.put(f"/api/admin/leads/{lid}/closer",json={"closer_id":None}).status_code==200 and sql(f"select closer_id is null from leads where id='{lid}'")=="t")
