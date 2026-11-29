"""Handy-Bedienbarkeit (390 px): Tippflächen mindestens 44 px, Eingabefelder mindestens 16 px (kein Zoomen auf dem iPhone), nichts hinter Tab-Leiste oder Plus-Knopf versteckt."""
import httpx, time, asyncio, os, json
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:1500])
PW=open("/var/tmp/pt/adminpw").read().strip()
a=httpx.Client(base_url=B,headers=H); a.post("/api/login",json={"email":"chef@test.de","password":PW})
sfx=str(int(time.time()))
kid=a.post("/api/admin/kunden",json={"firma":"Mess Kunde "+sfx,"ansprechpartner":"Max Mess","email":f"m{sfx}@s.de","telefon":"0511 123456","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
lid=a.post("/api/admin/leads",json={"firma":"Mess Lead "+sfx,"ansprechpartner":"Lena Lead","telefon":"05141 9"+sfx[-6:],"email":f"l{sfx}@s.de","trotzdem":True}).json().get("id")
a.post("/api/admin/aufgaben",json={"titel":"Mess-Aufgabe "+sfx})
a.post("/api/admin/kalender/termine",json={"titel":"Mess-Termin "+sfx,"start":time.strftime("%Y-%m-%d")+"T23:00","ende":time.strftime("%Y-%m-%d")+"T23:30"})
SEITEN="meintag postfach freigaben aufgaben kennzahlen kunden onboarding vertraege zufriedenheit neu vertrieb leads pipeline auswertung funnel dsgvo websites belege preise compliance katalog einstellungen protokoll kalender".split()+["kunde/"+kid]+(["lead/"+lid] if lid else [])
JS=r"""() => {
  const sichtbar = (e) => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && !e.closest('[hidden],[inert],details:not([open]) > :not(summary)'); };
  const kurz = (e) => (e.tagName.toLowerCase() + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\s+/)[0] : '') + ' "' + ((e.getAttribute('aria-label') || e.textContent || e.value || e.placeholder || '').trim().slice(0, 28)) + '"');
  const alle = [...document.querySelectorAll('main a[href], main button, main input:not([type=hidden]), main select, main textarea, main summary, .tabbar a, .tabbar button, .appleiste button, .dlg button, .dlg a, .dlg input, .dlg select, .dlg textarea')].filter(sichtbar);
  const klein = [], zoom = [];
  for (const e of alle) {
    const r = e.getBoundingClientRect(), inline = e.tagName === 'A' && e.closest('p, li, td, small, .small, h1, h2, h3, label') && getComputedStyle(e).display === 'inline';
    const cb = e.matches('input[type=checkbox],input[type=radio]');
    const m = getComputedStyle(e), ziel = cb ? (e.closest('label') ? e.closest('label').getBoundingClientRect() : { width: r.width + parseFloat(m.marginLeft) + parseFloat(m.marginRight), height: r.height + parseFloat(m.marginTop) + parseFloat(m.marginBottom) }) : r;
    if (!inline && (ziel.height < 44 || ziel.width < 44) && !(e.matches('a,button') && ziel.height >= 44 && e.textContent.trim().length > 2)) klein.push(kurz(e) + ' ' + Math.round(ziel.width) + 'x' + Math.round(ziel.height));
    if (e.matches('input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=file]),select,textarea') && parseFloat(getComputedStyle(e).fontSize) < 16) zoom.push(kurz(e) + ' ' + getComputedStyle(e).fontSize);
  }
  window.scrollTo(0, document.documentElement.scrollHeight); 
  const fest = [...document.querySelectorAll('.tabbar, .hilfeknopf, .fab, .neuknopf')].filter(sichtbar).map(e => e.getBoundingClientRect());
  const verdeckt = [];
  for (const e of [...document.querySelectorAll('main a[href], main button, main input:not([type=hidden]), main select, main textarea')].filter(sichtbar)) {
    const r = e.getBoundingClientRect(); if (r.bottom < 0 || r.top > innerHeight) continue;
    for (const f of fest) if (r.bottom > f.top + 2 && r.top < f.bottom - 2 && r.right > f.left && r.left < f.right && r.top > innerHeight - 200) verdeckt.push(kurz(e));
  }
  return { klein: [...new Set(klein)], zoom: [...new Set(zoom)], verdeckt: [...new Set(verdeckt)] };
}"""
async def main():
    from playwright.async_api import async_playwright
    gesamt={"klein":{}, "zoom":{}, "verdeckt":{}}
    async with async_playwright() as pw:
        br=await pw.chromium.launch(); ctx=await br.new_context(viewport={"width":390,"height":800},bypass_csp=True,has_touch=True,is_mobile=True); pg=await ctx.new_page()
        await pg.goto(B+"/"); await pg.fill("#e","chef@test.de"); await pg.fill("#p",PW); await pg.click("#b"); await pg.wait_for_url("**/admin*")
        await pg.evaluate("fetch('/api/me/ansicht',{method:'PUT',headers:{'Content-Type':'application/json','X-MK':'1'},body:JSON.stringify({tour_gesehen:true})})")
        for s in SEITEN:
            await pg.goto(B+"/admin#"+s); await pg.wait_for_timeout(900)
            try: await pg.wait_for_load_state("networkidle",timeout=6000)
            except Exception: pass
            await pg.evaluate("window.scrollTo(0,0)")
            r=await pg.evaluate(JS)
            for k in gesamt:
                for x in r[k]: gesamt[k].setdefault(x,[]).append(s)
        await br.close()
    if os.environ.get("AUDIT"): json.dump(gesamt,open("/var/tmp/pt/audit.json","w"),ensure_ascii=False,indent=1)
    sicht=lambda d: [f"{k} [{', '.join(v[:3])}{'…' if len(v)>3 else ''}]" for k,v in d.items()]
    chk(f"Tippflächen: keine unter 44 px ({len(gesamt['klein'])} Fundstellen)",not gesamt["klein"],"\n  "+"\n  ".join(sicht(gesamt["klein"])[:40]))
    chk(f"Eingabefelder: keine unter 16 px ({len(gesamt['zoom'])} Fundstellen)",not gesamt["zoom"],"\n  "+"\n  ".join(sicht(gesamt["zoom"])[:40]))
    chk(f"Nichts hinter Tab-Leiste oder Plus-Knopf ({len(gesamt['verdeckt'])} Fundstellen)",not gesamt["verdeckt"],"\n  "+"\n  ".join(sicht(gesamt["verdeckt"])[:40]))
asyncio.run(main())
