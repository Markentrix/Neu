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
# Fehlermelder
import base64
JPG=base64.b64encode(b"\xff\xd8\xff\xe0"+b"0"*200).decode()
rf=a.post("/api/hilfe/rueckmeldung",json={"frage":f"Foto {sfx}","geloest":False,"text":f"mit Foto {sfx}","art":"fehler","foto":JPG})
chk("Meldung mit Foto angenommen",rf.status_code==200,rf.text)
fid=rf.json()["id"]; ft=a.get(f"/api/admin/hilfe-rueckmeldungen/{fid}/foto")
chk("Admin kann das Foto abrufen (JPEG, no-store)",ft.status_code==200 and ft.headers["content-type"]=="image/jpeg" and "no-store" in ft.headers["cache-control"])
chk("Liste zeigt hat_foto",any(x["id"]==fid and x["hat_foto"] for x in a.get("/api/admin/hilfe-rueckmeldungen").json()["offen"]))
chk("Kein JPEG abgelehnt",a.post("/api/hilfe/rueckmeldung",json={"frage":"x","geloest":False,"foto":base64.b64encode(b"GIF89a....").decode()}).status_code==400)
chk("Kaputtes Base64 abgelehnt",a.post("/api/hilfe/rueckmeldung",json={"frage":"x","geloest":False,"foto":"%%%"}).status_code==400)
chk("Foto ohne Login gesperrt",httpx.Client(base_url=B,headers=H).get(f"/api/admin/hilfe-rueckmeldungen/{fid}/foto").status_code==401)
a.post(f"/api/admin/hilfe-rueckmeldungen/{fid}/erledigt")
chk("Foto nach Erledigt gelöscht",a.get(f"/api/admin/hilfe-rueckmeldungen/{fid}/foto").status_code==404)
r=a.post("/api/hilfe/rueckmeldung",json={"frage":f"Fehlermeldung: Knopf {sfx}","geloest":False,"text":f"Knopf tut nichts {sfx}","art":"fehler","fehler":"12:00:00 TypeError: x is undefined (kern.js:5)","seite":"/admin#start","geraet":"Computer"})
chk("Fehlermeldung wird angenommen",r.status_code==200 and r.json()["ok"],r.text)
o=[x for x in a.get("/api/admin/hilfe-rueckmeldungen").json()["offen"] if sfx in x["frage"] and x["art"]=="fehler"]
chk("Admin sieht Art und Browser-Fehler",len(o)==1 and o[0]["art"]=="fehler" and "TypeError" in o[0]["fehler"],o)
chk("Ungültige Art abgelehnt",a.post("/api/hilfe/rueckmeldung",json={"frage":"x","geloest":False,"art":"hack"}).status_code==422)
time.sleep(1); chk("Glocke beim Admin: Fehler gemeldet","Fehler gemeldet" in a.get("/api/benachrichtigungen").text)

import asyncio
from playwright.async_api import async_playwright
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True); pg=await ctx.new_page(); fehler=[]
        pg.on("pageerror",lambda e: fehler.append(str(e)))
        await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*"); await pg.wait_for_selector(".kopfhilfe",timeout=10000)
        await pg.click(".kopfhilfe");   # am Handy sitzt „?“ in der Kopfzeile
        await pg.click(".dlg button:has-text('Problem melden')"); await pg.wait_for_timeout(900)
        await pg.wait_for_timeout(500); print(await pg.locator(".dlg").count(), await pg.locator("textarea").count()); await pg.fill(".dlg textarea",f"Browsertest Fehlermelder {sfx}"); await pg.click(".dlg >> text=Meldung senden"); await pg.wait_for_timeout(1500)
        chk("UI: Problem melden zeigt Bestätigung",await pg.locator("text=Team wurde informiert").count()>=1)
        o=[x for x in a.get("/api/admin/hilfe-rueckmeldungen").json()["offen"] if sfx in (x["text"] or "") and x["art"]=="fehler" and x["geraet"]=="Handy"]
        chk("UI: Meldung mit Gerät Handy gespeichert",len(o)==1,o)
        chk("UI: keine JavaScript-Fehler",not fehler,fehler)
        for w,hh in ((1440,900),(390,800)):
            await pg.set_viewport_size({"width":w,"height":hh}); await pg.reload(); await pg.wait_for_selector(".glocke",timeout=10000); await pg.wait_for_timeout(800)
            await pg.locator(".glocke").first.click(); await pg.wait_for_timeout(600)
            ok=await pg.evaluate("""()=>{const p=document.querySelector('.glockepanel');if(!p||getComputedStyle(p).display==='none')return 'zu';const r=p.getBoundingClientRect();
              for(const [x,y] of [[r.left+r.width/2,r.top+20],[r.left+r.width/2,r.top+r.height/2],[r.left+r.width/2,r.bottom-8],[r.right-6,r.bottom-8]]){const e=document.elementFromPoint(x,y);if(!e||!p.contains(e))return 'verdeckt bei '+x+','+y+' von '+(e&&e.className)}return 'ok'}""")
            chk(f"UI: Benachrichtigungen liegen ganz oben ({w}px)",ok=="ok",ok)
            await pg.keyboard.press("Escape"); await pg.mouse.click(w//2,hh//2); await pg.wait_for_timeout(300)
        await br.close()
asyncio.run(ui())
