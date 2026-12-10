"""Provisionsseite: Kopf mit drei Summen und Fehlermelder mit Foto im Browser."""
import httpx, time, asyncio, subprocess
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+3600)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
d=a.post("/api/admin/demo").json(); pid=d["vertriebspartner_id"]; kid=d["kunden_id"]
mail=sql(f"select email from benutzer where vertriebspartner_id='{pid}'")
tok=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":mail,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":tok,"password":"ProvKopf2026Passwort"})
for m,(st,b) in enumerate([("berechnet",20000),("ausgezahlt",10000)]):
    sql(f"insert into provisionen (vertriebspartner_id,kunden_id,monat,vertragsmonat,basis_cent,prozent,betrag_cent,status) values ('{pid}','{kid}',date_trunc('month',current_date)-interval '{m} month',{m+1},{b},10,{b//10},'{st}')")
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch()
        for w in (1280,390):
            ctx=await br.new_context(viewport={"width":w,"height":900},bypass_csp=True); pg=await ctx.new_page(); fe=[]; pg.on("pageerror",lambda e: fe.append(str(e)))
            await pg.goto(B+"/"); await pg.fill("#e",mail); await pg.fill("#p","ProvKopf2026Passwort"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
            await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
            await pg.goto(B+"/vertrieb#provisionen"); await pg.reload(); await pg.wait_for_selector(".stat",timeout=10000); await pg.wait_for_timeout(500)
            t=[await x.inner_text() for x in await pg.locator(".stat").all()]
            chk(f"Provisionskopf zeigt drei Summen ({w}px)",len(t)==3 and "20,00" in t[1] and "10,00" in t[2] and "20,00" in t[0],t)
            ueber=await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2")
            chk(f"Kein seitliches Überlaufen ({w}px)",not ueber)
            if w==390:
                await pg.click("#hilfeknopf" if w>900 else ".kopfhilfe"); await pg.click(".dlg button:has-text('Problem melden')"); await pg.wait_for_timeout(900)
                import zlib,struct
                def ch(t,d): return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
                raw=b"".join(b"\x00"+b"\x40\x80\xc0"*20 for _ in range(20))
                open("/tmp/t.png","wb").write(b"\x89PNG\r\n\x1a\n"+ch(b"IHDR",struct.pack(">IIBBBBB",20,20,8,2,0,0,0))+ch(b"IDAT",zlib.compress(raw))+ch(b"IEND",b""))
                await pg.set_input_files(".dlg input[type=file]","/tmp/t.png"); await pg.wait_for_timeout(600)
                await pg.fill(".dlg textarea",f"Foto-Test {sfx}"); await pg.click(".dlg >> text=Meldung senden"); await pg.wait_for_timeout(1500)
                o=[x for x in a.get("/api/admin/hilfe-rueckmeldungen").json()["offen"] if sfx in (x["text"] or "")]
                chk("Meldung mit Foto im Admin",len(o)==1 and o[0]["hat_foto"],o)
            chk(f"Keine JavaScript-Fehler ({w}px)",not fe,fe)
            await ctx.close()
        await br.close()
asyncio.run(ui())
