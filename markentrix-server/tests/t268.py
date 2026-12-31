import httpx, time, subprocess, asyncio
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
"""App-Optik Teil 2: Menü als Kachelraster mit Linien-Symbolen, keine Emojis in Hauptknöpfen, kompaktere Seiten, ruhige Karten."""
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+11000)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
adr=f"appk{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":"AppK Test","email":adr,"status":"aktiv"}).json()["id"]
sql(f"update vertriebspartner set unterrolle='setter', spielregeln_gelesen_am=now(), eignung_erforderlich=false where id='{pid}'")
t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"})
lid=a.post("/api/admin/leads",json={"firma":f"AppK Lead {sfx}","telefon":f"0519{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":pid}).json()["id"]
sql(f"update leads set email='dl{sfx}@kunde.de', wiedervorlage_am=current_date where id='{lid}'")


def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:400])
EMOJI="[\\u{1F300}-\\u{1FAFF}\\u{2600}-\\u{27BF}\\u{23F0}\\u{23F1}\\u{2B50}]"
async def menue(pg,name):
    await pg.click(".tabbar button"); await pg.wait_for_timeout(700)
    r=await pg.evaluate("""(()=>{const k=[...document.querySelectorAll('.dlgoverlay .mehrblatt a.nav')];const l=document.querySelector('.dlgoverlay .mehrblatt .navliste');
      return {n:k.length,svg:k.filter(a=>a.querySelector('.sym svg')).length,emoji:k.filter(a=>/"""+EMOJI+"""/u.test(a.textContent)).length,
      spalten:l?getComputedStyle(l).gridTemplateColumns.split(' ').length:0,hoch:k.length?Math.round(k[0].getBoundingClientRect().height):0,
      verschieden:new Set(k.map(a=>a.querySelector('.sym svg')?.innerHTML)).size}})()""")
    chk(name+": Menü zeigt Kacheln mit Linien-Symbol je Eintrag",r["n"]>=5 and r["svg"]==r["n"],r)
    chk(name+": Menü hat keine Emojis",r["emoji"]==0,r)
    chk(name+": Menü ist ein 3-Spalten-Raster mit tippgroßen Kacheln",r["spalten"]==3 and r["hoch"]>=64,r)
    chk(name+": Symbole sind unterscheidbar (mindestens 70 % verschieden)",r["verschieden"]>=0.7*r["n"],r)
    await pg.keyboard.press("Escape"); await pg.evaluate("document.querySelector('.dlgoverlay button[aria-label=Schließen]')?.click()"); await pg.wait_for_timeout(500)
async def ui():
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":844},bypass_csp=True,has_touch=True,is_mobile=True); pg=await ctx.new_page(); fe=[]
        pg.on("pageerror",lambda e: fe.append(str(e)))
        await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        await pg.goto(B+"/vertrieb#leads"); await pg.reload(); await pg.wait_for_timeout(2000)
        await menue(pg,"Vertrieb")
        # Knöpfe ohne Emoji
        r=await pg.evaluate("""(()=>{const b=[...document.querySelectorAll('.main button,.main .tabs button,.main a.btn')];const t=s=>b.filter(x=>x.textContent.includes(s));
          return {schnell:t('Schnell anlegen').every(x=>x.querySelector('svg')&&!/"""+EMOJI+"""/u.test(x.textContent))&&t('Schnell anlegen').length>0,
          faellig:t('Fällig').every(x=>x.querySelector('svg')),foto:b.filter(x=>/Foto/.test(x.textContent)).length,
          emoji:b.filter(x=>/"""+EMOJI+"""/u.test(x.textContent)).map(x=>x.textContent.trim().slice(0,30))}})()""")
        chk("Leads: „Schnell anlegen“ und „Fällig“ mit Linien-Symbol",r["schnell"] and r["faellig"],r)
        chk("Leads: genau ein Foto-Knopf (kein doppelter Zusatzknopf)",r["foto"]==1,r)
        chk("Leads: keine Emojis in Knöpfen",not r["emoji"],r)
        # Erklärtext kürzen
        await pg.evaluate("""(()=>{const m=document.querySelector('.main');const c=document.createElement('div');c.className='card';c.id='kt';
          c.innerHTML='<h2>Test</h2><p class="small muted" id="kp">'+'Dies ist ein langer Erklärtext, der am Handy auf zwei Zeilen gekürzt werden soll. '.repeat(4)+'</p>';m.prepend(c)})()""")
        await pg.wait_for_timeout(600)
        h0=await pg.evaluate("document.getElementById('kp').getBoundingClientRect().height")
        chk("Langer Erklärtext wird gekürzt und bekommt „mehr“",await pg.evaluate("document.getElementById('kp').classList.contains('erkl')&&!!document.querySelector('#kt .erklmehr')") and h0<60,h0)
        await pg.click("#kt .erklmehr"); await pg.wait_for_timeout(300)
        h1=await pg.evaluate("document.getElementById('kp').getBoundingClientRect().height")
        chk("„mehr“ klappt den ganzen Text auf (aria-expanded=true)",h1>h0+20 and await pg.evaluate("document.querySelector('#kt .erklmehr').getAttribute('aria-expanded')")=="true",(h0,h1))
        await pg.click("#kt .erklmehr"); await pg.wait_for_timeout(300)
        chk("„weniger“ klappt wieder zu",await pg.evaluate("document.getElementById('kp').getBoundingClientRect().height")<60)
        # kurzer Text bleibt
        await pg.evaluate("document.getElementById('kt').remove()")
        # Karten ohne Rahmen
        bc=await pg.evaluate("(()=>{const c=document.querySelector('.main .card');if(!c)return null;const s=getComputedStyle(c);return {t:s.borderTopColor,sh:s.boxShadow}})()")
        chk("Karten am Handy ohne Rahmen und Schatten",bc and bc["t"] in ("rgba(0, 0, 0, 0)","transparent") and bc["sh"]=="none",bc)
        await pg.evaluate("location.hash='#pipeline'"); await pg.wait_for_timeout(1500)
        tb=await pg.evaluate("(()=>{const b=document.querySelector('.tbalken');return b?Math.round(b.getBoundingClientRect().height):0})()")
        chk("Pipeline: Trichter-Balken schlank (höchstens 14 px)",0<tb<=14,tb)
        chk("Pipeline: kein seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
        chk("Keine JavaScript-Fehler (Vertrieb)",not fe,fe)
        await br.close()
        # Admin: Menü
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":844},bypass_csp=True,has_touch=True,is_mobile=True); pg=await ctx.new_page(); fe=[]
        pg.on("pageerror",lambda e: fe.append(str(e)))
        await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*"); await pg.wait_for_timeout(2500)
        await menue(pg,"Admin")
        lid=await pg.evaluate("""(async()=>{const r=await fetch('/api/admin/leads',{method:'POST',headers:{'X-MK':'1','Content-Type':'application/json'},body:JSON.stringify({firma:'Kopf Lead '+Date.now(),ansprechpartner:'Max Muster',telefon:'0511'+String(Date.now()).slice(-6),ort:'Celle'})});return (await r.json()).id})()""")
        await pg.evaluate("location.hash='#lead/%s'"%lid); await pg.wait_for_timeout(2200)
        r=await pg.evaluate("""(()=>{const k=document.querySelector('.leadkopf');if(!k)return null;const t=k.querySelector('a[href^="tel:"]');const l=[...k.querySelectorAll('.nurdesktop')];
          return {tel:!!t&&!!t.querySelector('svg'),breit:t?Math.round(t.getBoundingClientRect().width):0,emoji:/"""+EMOJI+"""/u.test([...k.querySelectorAll('a,button')].map(x=>x.textContent).join(' ')),liste:l.length>0&&l.every(e=>getComputedStyle(e).display==='none'),hoch:Math.round(k.getBoundingClientRect().height)}})()""")
        chk("Admin-Lead: großer Anruf-Knopf mit Symbol, „← Liste“ am Handy ausgeblendet, keine Emojis im Kopf",r and r["tel"] and r["breit"]>300 and r["liste"] and not r["emoji"],r)
        chk("Admin-Lead: Kopfzeile höchstens 230 px hoch (vorher viele Knopfzeilen)",r and r["hoch"]<=230,r)
        chk("Admin-Lead: kein seitliches Überlaufen",not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+2"))
        await pg.evaluate("fetch('/api/admin/kunden',{method:'POST',headers:{'X-MK':'1','Content-Type':'application/json'},body:JSON.stringify({firma:'Lohnunternehmen Linneweh '+Date.now(),ansprechpartner:'Tina',email:'lk'+Date.now()+'@k.de',telefon:'0511',strasse:'Weg 1',plz:'29221',ort:'Celle',paket_code:'KI_ONE'})})")
        await pg.evaluate("location.hash='#kunden'"); await pg.wait_for_timeout(2500)
        r=await pg.evaluate("""(()=>{const t=document.querySelector('table.kompakt td[data-rolle=titel]');const c=document.querySelector('.main .card:not(.hero)');if(!t)return null;const s=getComputedStyle(c);
          return {breit:Math.round(t.getBoundingClientRect().width),links:s.borderLeftColor,oben:s.borderTopColor,zeilen:Math.round(t.getBoundingClientRect().height/parseFloat(getComputedStyle(t).lineHeight))}})()""")
        chk("Kundenliste: Name hat die volle Breite (kein Umbruch mitten im Wort), Karte ohne Rand-Rest",r and r["breit"]>200 and (r["links"] in ("rgba(0, 0, 0, 0)","transparent") or r["links"]==r["oben"]),r)
        await pg.evaluate("location.hash='#meintag'"); await pg.wait_for_timeout(2000)
        r=await pg.evaluate("(()=>{const a=document.querySelector('.ampel .ap');return a?{r:getComputedStyle(a).borderTopWidth,lb:getComputedStyle(a).borderBottomWidth}:null})()")
        chk("Mein Tag: Betriebs-Status als flache Zeilen (ohne Kasten)",r and r["r"]=="0px",r)
        chk("Keine JavaScript-Fehler (Admin)",not fe,fe)
        await br.close()
        # Rechner: nichts davon
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":1280,"height":800},bypass_csp=True); pg=await ctx.new_page()
        await pg.goto(B+"/"); await pg.fill("#e",adr); await pg.fill("#p","CloserPasswort2026x"); await pg.click("#b"); await pg.wait_for_url("**/vertrieb*"); await pg.evaluate("location.hash='#leads'"); await pg.wait_for_timeout(1800)
        d=await pg.evaluate("(()=>{const c=document.querySelector('.main .card');const s=getComputedStyle(c);return {rand:s.borderTopColor,mehr:[...document.querySelectorAll('.erklmehr')].filter(e=>e.offsetParent).length}})()")
        chk("Rechner: Karten behalten den Rahmen, kein „mehr“-Knopf",d["rand"] not in ("rgba(0, 0, 0, 0)","transparent") and d["mehr"]==0,d)
        await br.close()
asyncio.run(ui())
