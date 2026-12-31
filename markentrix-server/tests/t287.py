"""Responsive-Audit (Playwright, echte gerenderte Ansichten): Kunde (Inhaber, Büro, Empfang), Setter, Closer, Admin bei 320 bis 1920 px.
Misst je Seite: seitliches Überlaufen, Größe der Bedienflächen, Schriftgrößen, feste Leisten über Inhalten, JavaScript-Fehler, Sichtbarkeit des Suchknopfs.
Schreibt Bericht und Screenshots nach /var/tmp/ui-audit (Umgebungsvariable UI_AUDIT_DIR). Wiederholt sich nicht: Befunde werden je Kategorie gezählt."""
import asyncio, httpx, time, subprocess, os, sys, json, re, email
from playwright.async_api import async_playwright
B="http://localhost:8000"; H={"X-MK":"1"}
OUT=os.environ.get("UI_AUDIT_DIR","/var/tmp/ui-audit"); os.makedirs(OUT,exist_ok=True)
BREITEN=[int(x) for x in os.environ.get("UI_BREITEN","320,390,768,1024,1280").split(",")]
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:700])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
def mails():
    try: return [email.message_from_string(x) for x in open("/var/tmp/pt/mails.txt").read().split("\n=====\n") if x.strip()]
    except FileNotFoundError: return []
def text(m):
    for p in m.walk():
        if p.get_content_type()=="text/plain": return p.get_payload(decode=True).decode("utf8","replace")
def token(adr):
    time.sleep(1.5)
    for m in reversed(mails()):
        if adr in str(m["To"]):
            g=re.search(r"einladung\?token=([A-Za-z0-9_-]+)",text(m))
            if g: return g.group(1)
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+8700)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/smtp",json={"host":"127.0.0.1","port":8025,"sicherung":"keine","absender":"info@markentrix.de"})
c0=httpx.Client(base_url=B,headers=H)
# --- Testdaten: Kunde mit langen Namen, Anfragen; Büro/Empfang; Setter, Closer, Leads
lang="Autohaus Beispiel Süd-Ost Fahrzeughandel und Kundendienst Gesellschaft mit beschränkter Haftung"
k=a.post("/api/admin/kunden",json={"firma":f"{lang} {sfx}","ansprechpartner":"Tina Test-Mustermann-Langname","email":f"inhaber{sfx}@langer-domainname-fuer-test.example.de","telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True}).json()
kid=k["id"]; INH=f"inhaber{sfx}@langer-domainname-fuer-test.example.de"
r0=httpx.post(B+"/api/einladung",headers=H,json={"token":token(INH),"password":"InhaberPasswort1"}); chk("Audit: Inhaber-Einladung angenommen",r0.status_code==200,r0.text)
for i in range(10): sql(f"INSERT INTO anfragen (kunden_id,name,kontakt,nachricht,quelle,status,erstellt_am,benachrichtigt) VALUES ('{kid}','Anfrager Langname {i}','a{i}@sehr-langer-domainname.example.de','Bitte um Rückruf, {'x'*60}','{'telefon' if i%3==0 else 'website'}','{'beantwortet' if i<3 else 'neu'}',now()-interval '{i+1} days',true)")
def team(rolle):
    adr=f"{rolle}{sfx}@k.de"
    a.post("/api/admin/kunden",json={"firma":f"{rolle.title()} Kunde {sfx}","ansprechpartner":"Tina Test","email":adr,"telefon":"0511","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE","einladen":True})
    httpx.post(B+"/api/einladung",headers=H,json={"token":token(adr),"password":"InhaberPasswort1"})
    sql(f"update benutzer set kunden_rolle='{rolle}' where lower(email)='{adr}'"); return adr
BUERO=team("buero"); EMPF=team("empfang")
def partner(name,rolle,fertig):
    adr=f"{name}{sfx}@v.de"; pid=a.post("/api/admin/vertrieb/partner",json={"name":f"{name} Test","email":adr,"status":"aktiv"}).json()["id"]
    sql(f"update vertriebspartner set unterrolle='{rolle}', spielregeln_gelesen_am={'now()' if fertig else 'NULL'}, eignung_erforderlich=false where id='{pid}'")
    t=a.post(f"/api/admin/vertrieb/partner/{pid}/einladung",json={"email":adr,"per_mail":False}).json()["einladungslink"].split("token=")[1]
    httpx.post(B+"/api/einladung",headers=H,json={"token":t,"password":"CloserPasswort2026x"}); return pid,adr
S,SA=partner("asetter","setter",True); C,CA=partner("acloser","closer",True); S0,SA0=partner("aneu","setter",False)
for n in range(6):
    lid=a.post("/api/admin/leads",json={"firma":f"Audit Lead {n} {lang} {sfx}","telefon":f"0516{n}{sfx}","ansprache_grundlage":"anfrage","vertriebspartner_id":S}).json()["id"]
    sql(f"update leads set email='al{n}{sfx}@sehr-langer-domainname.example.de', ansprechpartner='Frau Muster-Langname', status='antwort' where id='{lid}'")
LEAD=sql(f"select id from leads where vertriebspartner_id='{S}' limit 1")

ROLLEN={
 "kunde":(INH,"InhaberPasswort1","/app","heute uebersicht status briefing nachrichten freigaben anfragen termine bewertungen kontakte dokumente belege auswertung website avv team hilfe einstellungen".split()),
 "kunde-buero":(BUERO,"InhaberPasswort1","/app","uebersicht nachrichten anfragen termine dokumente hilfe".split()),
 "kunde-empfang":(EMPF,"InhaberPasswort1","/app","uebersicht anfragen termine hilfe".split()),
 "setter":(SA,"CloserPasswort2026x","/vertrieb","heute uebersicht leads pipeline angebote leitfaden rolle konto".split()),
 "closer":(CA,"CloserPasswort2026x","/vertrieb","heute uebersicht leads pipeline angebote kunden provisionen rolle konto".split()),
 "setter-neu":(SA0,"CloserPasswort2026x","/vertrieb","heute uebersicht leitfaden uebung".split()),
 "admin":("chef@test.de",PW,"/admin","heute kunden leads angebote rechnungen einstellungen protokoll".split()),
}
MESS="""(() => {
  const vis = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width>0 && r.height>0 && s.visibility!=='hidden' && s.display!=='none' && s.opacity!=='0' && !e.closest('[hidden],[inert]'); };
  const sel = e => (e.tagName.toLowerCase() + (e.id?'#'+e.id:'') + (e.className&&typeof e.className==='string'?'.'+e.className.trim().split(/\\s+/).slice(0,2).join('.'):'')).slice(0,60);
  const o = {klein:[], schrift:[], eingabe:[], ueberlauf:[], verdeckt:[]};
  const W = innerWidth;
  document.querySelectorAll('a[href],button,summary,select,input:not([type=hidden]),textarea,[role=button],[role=tab],[role=menuitem],[tabindex="0"]').forEach(e => {
    if (!vis(e) || e.disabled) return;
    let r = e.getBoundingClientRect(); const t = e.type;
    if (t==='checkbox'||t==='radio') { const l = e.closest('label') || (e.id && document.querySelector('label[for="'+e.id+'"]')); if (l && vis(l)) r = l.getBoundingClientRect(); }
    if (e.tagName==='A' && !e.classList.length && e.closest('p,li,dd,td,small,span.small,.small,.muted')) return;
    if (e.closest('.skip,.sr-only') || r.bottom<0 || r.top>document.documentElement.scrollHeight) return;
    if ((t==='checkbox'||t==='radio') && !(vis(e.closest('label')||document.body) && e.closest('label'))) { const cs = getComputedStyle(e); r = {width: r.width + parseFloat(cs.marginLeft) + parseFloat(cs.marginRight), height: r.height + parseFloat(cs.marginTop) + parseFloat(cs.marginBottom)}; }
    if (r.width<43.5 || r.height<43.5) o.klein.push([sel(e), Math.round(r.width)+'x'+Math.round(r.height), (e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,24), e.outerHTML.slice(0,110)+'|'+(e.parentElement&&e.parentElement.tagName)]);
  });
  const done = new Set();
  document.querySelectorAll('main *, .side *, .tabbar *, .app-header *, .top *, #main *').forEach(e => {
    if (e.children.length || !(e.textContent||'').trim() || !vis(e) || e.closest('svg,.nur-sr,.sr-only')) return;
    const fs = parseFloat(getComputedStyle(e).fontSize);
    if (fs < 12 && !done.has(e.className+fs)) { done.add(e.className+fs); o.schrift.push([sel(e), fs, e.textContent.trim().slice(0,24)]); }
  });
  if (W<=700) document.querySelectorAll('input:not([type=checkbox]):not([type=radio]):not([type=hidden]):not([type=range]),select,textarea').forEach(e => { if (vis(e) && !e.closest('.kanban,.schnell') && parseFloat(getComputedStyle(e).fontSize) < 16) o.eingabe.push([sel(e), parseFloat(getComputedStyle(e).fontSize)]); });
  const de = document.documentElement; o.docOver = de.scrollWidth - de.clientWidth;
  document.querySelectorAll('main *, #main *').forEach(e => { if (!vis(e)) return; const r = e.getBoundingClientRect(); if ((r.right > W+1 || r.left < -1) && !e.closest('.tablewrap,.kalender,.scroll,.tabs,[class*=scroll],table,pre,.tabbar,svg,.chart,.kanban,.schnell') && o.ueberlauf.length<6) o.ueberlauf.push([sel(e), Math.round(r.left), Math.round(r.right), e.outerHTML.slice(0,90)]); });
  // feste Leisten: Überdeckung des letzten Inhalts
  const fixed = [...document.querySelectorAll('*')].filter(e => { const p = getComputedStyle(e).position; return p==='fixed' && vis(e) && !e.closest('.dlgoverlay'); });
  const bar = fixed.map(e => e.getBoundingClientRect()).filter(r => r.bottom >= innerHeight-4 && r.height<160);
  o.leiste = bar.length ? Math.max(...bar.map(r => innerHeight - r.top)) : 0;
  const main = document.querySelector('main, #main'); o.hauptPadUnten = main ? parseFloat(getComputedStyle(main).paddingBottom) : -1;
  const sk = document.querySelector('.app-directory-button') || document.querySelector('.suchknopf'); if (sk) { const r = sk.getBoundingClientRect(); o.suche = {sichtbar: vis(sk), b: Math.round(r.width), h: Math.round(r.height), symbol: !!sk.querySelector('.sym,svg'), name: (sk.getAttribute('aria-label')||sk.innerText||'').trim().slice(0,30)}; }
  o.abgeschnitten = [...document.querySelectorAll('.tabbar a,.tabbar button')].filter(x => { const l = x.querySelector('span:last-child'); return l && l.scrollWidth > l.clientWidth + 1; }).map(x => x.innerText.trim());
  const hs=[...document.querySelectorAll('h1')].filter(vis); o.h1 = hs.length; o.h1t = hs.map(e=>e.textContent.trim().slice(0,30));
  return o;
})()"""
SESSION={}
def sitzungen():   # je Rolle genau eine Anmeldung (die Anmeldung ist auf 10 je 5 Minuten begrenzt)
    for rolle,(m,pw,pfad,_) in ROLLEN.items():
        if not m: continue
        c=httpx.Client(base_url=B,headers=H); r=c.post("/api/login",json={"email":m,"password":pw}); chk(f"Audit: Anmeldung {rolle}",r.status_code==200,r.text); c.put("/api/me/ansicht",json={"tour_gesehen":True})
        SESSION[rolle]=[{"name":ck.name,"value":ck.value,"domain":"localhost","path":"/"} for ck in c.cookies.jar]
sitzungen()
BEF={}   # (rolle,breite) -> {seite: messung}
FEHLER=[]
async def anmelden(br,rolle,w,h=900):
    m,pw,pfad,_=ROLLEN[rolle]
    ctx=await br.new_context(viewport={"width":w,"height":h},bypass_csp=True,has_touch=w<=900,is_mobile=False); pg=await ctx.new_page(); errs=[]
    pg.on("pageerror",lambda e:errs.append(str(e))); pg.on("console",lambda x: x.type=="error" and "favicon" not in x.text and "Failed to load resource" not in x.text and errs.append(x.text)); pg.on("response",lambda r: r.status>=500 and errs.append(f"HTTP {r.status} {r.url}"))
    await ctx.add_cookies(SESSION[rolle])
    await pg.goto(B+pfad); await pg.wait_for_timeout(1800)
    return ctx,pg,errs
async def rolle_lauf(br,rolle):
    m,pw,pfad,seiten=ROLLEN[rolle]
    if not m: FEHLER.append((rolle,"kein Konto")); return
    for w in BREITEN:
        ctx,pg,errs=await anmelden(br,rolle,w); res={}
        for s in seiten:
            await pg.goto(B+pfad+"#"+s); await pg.wait_for_timeout(500)
            try: await pg.wait_for_function("!document.querySelector('.main.laedt')",timeout=6000)
            except Exception: pass
            await pg.wait_for_timeout(700)
            res[s]=await pg.evaluate(MESS)
            if w in (390,1280) and s in seiten[:2]: await pg.screenshot(path=f"{OUT}/{rolle}-{s}-{w}.png")
        if rolle=="setter" and w in (390,1280) and LEAD:
            await pg.goto(B+pfad+"#lead/"+LEAD); await pg.wait_for_timeout(2200); res["lead"]=await pg.evaluate(MESS); await pg.screenshot(path=f"{OUT}/{rolle}-lead-{w}.png")
        if rolle=="kunde" and w in (390,1280):
            await pg.goto(B+pfad+"#heute"); await pg.wait_for_timeout(1200)
            try:
                await pg.locator("button:text-matches('antworten','i')").first.click(timeout=4000); await pg.wait_for_selector(".dlg",timeout=4000); res["dialog"]=await pg.evaluate(MESS); await pg.screenshot(path=f"{OUT}/{rolle}-dialog-{w}.png"); await pg.keyboard.press("Escape")
            except Exception as e: FEHLER.append((rolle,"Dialog nicht geöffnet "+str(e)[:80]))
        BEF[f"{rolle}@{w}"]=res; BEF[f"{rolle}@{w}"]["_js"]=errs[:5]; await ctx.close()
async def main():
    async with async_playwright() as p:
        br=await p.chromium.launch()
        await asyncio.gather(*[rolle_lauf(br,r) for r in ROLLEN])
        await br.close()
asyncio.run(main())
json.dump(BEF,open(f"{OUT}/bericht.json","w"),ensure_ascii=False,indent=1)
# --- Auswertung
def ges(kat,schlüssel=None):
    n=0;bsp=[]
    for rw,sd in BEF.items():
        for s,m in sd.items():
            if s=="_js": continue
            v=m.get(kat)
            if isinstance(v,list) and v: n+=len(v); bsp+=[(rw,s,x) for x in v[:1]]
            elif isinstance(v,(int,float)) and v>0 and kat=="docOver": n+=1; bsp.append((rw,s,v))
    return n,bsp[:8]
for kat,name in (("docOver","seitliches Überlaufen der ganzen Seite"),("ueberlauf","Elemente ragen seitlich heraus"),("eingabe","Eingabetext unter 16 px (mobil)"),("schrift","Text unter 12 px"),("klein","Bedienflächen unter 44x44 px")):
    n,b=ges(kat); chk(f"Audit: {name} ({n})",n==0,json.dumps(b,ensure_ascii=False))
js=[(rw,m["_js"]) for rw,m in BEF.items() if m["_js"]]; chk("Audit: keine JavaScript-Fehler",not js,js)
abg=[(rw,s,m["abgeschnitten"]) for rw,sd in BEF.items() for s,m in sd.items() if s!="_js" and m.get("abgeschnitten")]; chk("Audit: Beschriftungen der unteren Leiste sind nie abgeschnitten",not abg,abg[:6])
ohne_h1=[(rw,s,m.get("h1t")) for rw,sd in BEF.items() for s,m in sd.items() if s!="_js" and m.get("h1")!=1 and s!="dialog"]; chk("Audit: jede Seite hat genau eine Überschrift h1",not ohne_h1,ohne_h1[:8])
such=[(rw,s,m["suche"]) for rw,sd in BEF.items() for s,m in sd.items() if s not in ("_js","dialog") and "suche" in m and not (m["suche"]["sichtbar"] and m["suche"]["b"]>=44 and m["suche"]["h"]>=44 and m["suche"]["symbol"] and m["suche"]["name"])]
chk("Audit: Suchknopf überall sichtbar, mit Symbol, benannt, mind. 44x44",not such,such[:5])
leiste=[(rw,s,m["leiste"],m["hauptPadUnten"]) for rw,sd in BEF.items() for s,m in sd.items() if s!="_js" and m.get("leiste",0)>0 and m["hauptPadUnten"]<m["leiste"]]
chk("Audit: feste Unterleiste verdeckt nie den letzten Inhalt (Abstand unten >= Leistenhöhe)",not leiste,leiste[:5])
chk("Audit: Testkonten vollständig",not FEHLER,FEHLER)
print("Bericht:",f"{OUT}/bericht.json")
