// Browser-Test Website-Check (Playwright), Ablauf: Adresse -> Prüfen -> Fenster mit Wahl -> einfache Übersicht ODER ausführlicher Bericht.
// check.php und anfrage.php werden nachgestellt; es wird nichts an Dritte gesendet.
// Umgebung: PW_DIR, BASE (Standard http://localhost:8766). Zuvor dist/ bauen und lokal ausliefern.
const BASE = process.env.BASE || 'http://localhost:8766';
import { createRequire } from 'module';
const require = createRequire((process.env.PW_DIR||'/opt/node-tools')+'/'); const { chromium } = require('playwright');
const b = await chromium.launch();
const CHECK = {ok:true,host:'beispiel.de',score:62,grade:'mittel',checks:55,counts:{ok:30,warn:15,bad:10},cap:'',token:'a'.repeat(32),seconds:8,sample:[],
  top:[{bereich:'SEO',status:'bad',impact:'high',title:'Seitentitel fehlt',detail:'Ohne Titel fehlt der wichtigste Platz in der Trefferliste.',fix:'Leistung und Ort im Titel nennen.'},{bereich:'GEO',status:'warn',impact:'mid',title:'Keine llms.txt',detail:'KI-Assistenten finden keine Kurzbeschreibung.',fix:''},{bereich:'SEO',status:'warn',impact:'low',title:'<b>Test</b> Escape',detail:'Text mit <i>Markup</i> bleibt Text.',fix:'Als Text anzeigen.'}],
  categories:[{title:'SEO und lokale Sichtbarkeit',score:70,open:3,open_high:1,good:['Titel vorhanden']},{title:'GEO',score:40,open:5,open_high:2,good:[]}],
  ki:{branche:'Handwerk',branche_sicher:true,belege:['Leistungen'],reife:45,reife_text:'Mittel.',chancen:[],hinweis:'Hinweis.'}};
let fails = 0; const ok = (c, m) => { console.log((c ? 'OK     ' : 'FEHLER ') + m); if (!c) fails++; };
async function start(){
  const ctx = await b.newContext({viewport:{width:1280,height:900}}); const p = await ctx.newPage(); const posts = [], events = [];
  await p.addInitScript(()=>{ try{localStorage.setItem('mx-consent',JSON.stringify({v:2,analytics:false,ts:Date.now()}))}catch(e){} });
  await p.route('**/api/check.php', r => r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(CHECK)}));
  await p.route('**/api/anfrage.php', async r => { const body = JSON.parse(r.request().postData()||'{}'); posts.push(body); await r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'}); });
  await p.goto(BASE+'/website-check.html', {waitUntil:'networkidle'});
  await p.addStyleTag({content:'.reveal{opacity:1!important;transform:none!important}'});
  return {ctx,p,posts};
}
async function run(p){ await p.fill('form[data-check] [name=url]','www.beispiel.de'); await p.click('form[data-check] [type=submit]'); await p.waitForSelector('dialog[open]',{timeout:8000}); }

// 1) Formular hat nur noch das Adressfeld, keine Kontaktfelder
{ const {ctx,p} = await start();
  ok(await p.locator('form[data-check] input[name=email]').count()===0, 'Hauptformular ohne E-Mail-Feld');
  ok(await p.locator('form[data-check] input[name=einwilligung]').count()===0, 'Hauptformular ohne Einwilligungsfeld');
  ok(!(await p.locator('dialog').evaluate(e=>e.open)), 'Fenster vor der Prüfung geschlossen');
  await p.fill('form[data-check] [name=url]','abc'); await p.click('form[data-check] [type=submit]'); await p.waitForTimeout(300);
  ok(!(await p.locator('dialog').evaluate(e=>e.open)), 'ungültige Adresse öffnet kein Fenster');
  await ctx.close(); }

// 2) Einfache Übersicht: keine Kontaktdaten, kein Versand, nur Werte, Upgrade-Hinweis sichtbar
{ const {ctx,p,posts} = await start(); await run(p);
  ok(await p.locator('dialog [data-chk-step=wahl]').isVisible(), 'Wahl im Fenster sichtbar');
  ok((await p.locator('dialog [data-chk-title]').textContent()).includes('beispiel.de'), 'Fenstertitel nennt die Adresse');
  ok(await p.locator('[data-check-result]').isHidden(), 'Ergebnis vor der Wahl verborgen');
  await p.click('dialog [data-chk-choose=uebersicht]'); await p.waitForTimeout(300);
  ok(!(await p.locator('dialog').evaluate(e=>e.open)), 'Fenster nach Wahl geschlossen');
  ok(await p.locator('[data-check-result] .chk-ring').isVisible(), 'Gesamtwert sichtbar');
  ok(await p.locator('[data-check-result] .chk-bar').count()===2, 'Bereichswerte sichtbar (2 Balken)');
  ok(await p.locator('[data-check-result] .chk-top .chk-item').count()===3, 'die drei wichtigsten Punkte sichtbar (auch ohne Kontaktdaten)');
  ok((await p.locator('[data-check-result] .chk-top').textContent()).includes('Leistung und Ort im Titel nennen'), 'Empfehlung zum ersten Punkt sichtbar');
  ok(await p.locator('[data-check-result] .chk-top b', {hasText:'Test'}).count()===0 || (await p.locator('[data-check-result] .chk-top').innerHTML()).includes('&lt;b&gt;Test&lt;/b&gt;'), 'Markup im Befund wird als Text ausgegeben');
  ok((await p.locator('[data-check-result] .chk-top .chk-item').nth(1).textContent()).includes('Keine llms.txt') && !(await p.locator('[data-check-result] .chk-top .chk-item').nth(1).textContent()).includes('Das hilft'), 'Punkt ohne Empfehlung zeigt kein leeres "Das hilft"');
  ok(await p.locator('[data-check-result] .ki-box').count()===0, 'kein KI-Potenzial in der Übersicht');
  ok(await p.locator('[data-check-findings]').isHidden(), 'keine Befunde in der Übersicht');
  ok(await p.locator('[data-check-upgrade]').isVisible(), 'Hinweis „ausführlicher Bericht“ sichtbar');
  ok(posts.length===0, 'nichts an anfrage.php gesendet');
  // Upgrade über den Hinweis
  await p.click('[data-check-upgrade] [data-chk-choose=bericht]'); await p.waitForSelector('dialog[open] form[data-check-lead]:not([hidden])');
  ok(true, 'Hinweis öffnet das Formular für den Bericht');
  await ctx.close(); }

// 3) Fenster per Escape schließen: Übersicht erscheint trotzdem
{ const {ctx,p,posts} = await start(); await run(p); await p.keyboard.press('Escape'); await p.waitForTimeout(400);
  ok(await p.locator('[data-check-result] .chk-ring').isVisible(), 'Escape: einfache Übersicht wird gezeigt');
  ok(posts.length===0, 'Escape: nichts gesendet'); await ctx.close(); }

// 4) Bericht: Pflichtfelder, dann Versand, dann voller Bericht
{ const {ctx,p,posts} = await start(); await run(p);
  await p.click('dialog [data-chk-choose=bericht]'); await p.waitForSelector('dialog form[data-check-lead]:not([hidden])');
  const f = p.locator('dialog form[data-check-lead]');
  await f.locator('[type=submit]').click(); await p.waitForTimeout(300);
  ok(posts.length===0, 'ohne Angaben nichts gesendet');
  await f.locator('[name=email]').fill('max@example.org'); await f.locator('[name=einwilligung]').check(); await f.locator('[type=submit]').click(); await p.waitForTimeout(300);
  ok(posts.length===0, 'ohne Unternehmer-Bestätigung nichts gesendet');
  ok(!(await f.locator('[name=einwilligung]').evaluate(e=>e.defaultChecked)), 'Einwilligung nicht vorangekreuzt');
  await f.locator('[name=unternehmer]').check(); await f.locator('[type=submit]').click(); await p.waitForTimeout(800);
  ok(posts.length===1, 'mit Angaben genau eine Anfrage gesendet');
  const q = posts[0]||{};
  ok(q.quelle==='Website-Check' && q.email==='max@example.org' && q.einwilligung==='ja' && q.unternehmer==='ja', 'Anfrage: Quelle, E-Mail, Einwilligung, Unternehmer');
  ok(q.bericht_token==='a'.repeat(32) && /beispiel\.de/.test(q.website_check||''), 'Anfrage: Bericht-Token und geprüfte Adresse');
  ok(!(await p.locator('dialog').evaluate(e=>e.open)), 'Fenster nach Versand geschlossen');
  ok(await p.locator('[data-check-result] .ki-box').count()===1, 'Bericht: KI-Potenzial sichtbar');
  ok(await p.locator('[data-check-findings]').isVisible(), 'Bericht: Befunde sichtbar');
  ok(await p.locator('[data-check-gate]').isVisible(), 'Bericht: Danke-Hinweis sichtbar');
  ok(await p.locator('[data-check-upgrade]').isHidden(), 'Bericht: Hinweis „ausführlicher Bericht“ verborgen');
  await ctx.close(); }

// 5) Nur Telefon genügt, ungültige Nummer wird abgelehnt
{ const {ctx,p,posts} = await start(); await run(p);
  await p.click('dialog [data-chk-choose=bericht]'); const f = p.locator('dialog form[data-check-lead]');
  await f.locator('[name=tel]').fill('12'); await f.locator('[name=einwilligung]').check(); await f.locator('[name=unternehmer]').check(); await f.locator('[type=submit]').click(); await p.waitForTimeout(300);
  ok(posts.length===0, 'zu kurze Telefonnummer abgelehnt');
  await f.locator('[name=tel]').fill('0511 123456'); await f.locator('[type=submit]').click(); await p.waitForTimeout(800);
  ok(posts.length===1 && posts[0].tel==='0511 123456' && !posts[0].email, 'nur Telefon wird angenommen');
  await ctx.close(); }

// 6) Honeypot: nichts gesendet
{ const {ctx,p,posts} = await start(); await run(p);
  await p.click('dialog [data-chk-choose=bericht]'); const f = p.locator('dialog form[data-check-lead]');
  await f.locator('[name=email]').fill('max@example.org'); await f.locator('[name=einwilligung]').check(); await f.locator('[name=unternehmer]').check();
  await f.locator('.hp input').evaluate(e=>{e.value='x'}); await f.locator('[type=submit]').click(); await p.waitForTimeout(600);
  ok(posts.length===0, 'Honeypot: nichts gesendet'); await ctx.close(); }

// 7) Versandfehler: Meldung im Fenster, Fenster bleibt offen, erneuter Versuch klappt
{ const ctx = await b.newContext({viewport:{width:390,height:800}}); const p = await ctx.newPage(); const posts=[]; let fail=true;
  await p.addInitScript(()=>{ try{localStorage.setItem('mx-consent',JSON.stringify({v:2,analytics:false,ts:Date.now()}))}catch(e){} });
  await p.route('**/api/check.php', r => r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(CHECK)}));
  await p.route('**/api/anfrage.php', async r => { if(fail){ await r.fulfill({status:500,contentType:'application/json',body:'{"ok":false}'}); } else { posts.push(1); await r.fulfill({status:200,contentType:'application/json',body:'{"ok":true}'}); } });
  await p.goto(BASE+'/website-check.html',{waitUntil:'networkidle'}); await run(p);
  await p.click('dialog [data-chk-choose=bericht]'); const f=p.locator('dialog form[data-check-lead]');
  await f.locator('[name=email]').fill('max@example.org'); await f.locator('[name=einwilligung]').check(); await f.locator('[name=unternehmer]').check(); await f.locator('[type=submit]').click(); await p.waitForTimeout(800);
  ok(await p.locator('dialog').evaluate(e=>e.open) && (await f.locator('.chk-lead-msg').textContent()).length>10, 'Fehler: Meldung im offenen Fenster');
  fail=false; await f.locator('[type=submit]').click(); await p.waitForTimeout(800);
  ok(posts.length===1 && await p.locator('[data-check-findings]').isVisible(), 'Fehler: erneuter Versuch klappt, Bericht erscheint');
  const w = await p.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth); ok(w, 'Handy 390 px: kein seitliches Scrollen');
  await ctx.close(); }

// 8) Optionale Ladezeit-Messung: Schaltfläche nur wenn freigeschaltet, nichts ohne Klick, Ergebnis als Text, Fehlerfall
{ for (const enabled of [false, true]) {
    const ctx = await b.newContext({viewport:{width:390,height:800}}); const p = await ctx.newPage(); const calls=[]; let mode='ok';
    await p.addInitScript(()=>{ try{localStorage.setItem('mx-consent',JSON.stringify({v:2,analytics:false,ts:Date.now()}))}catch(e){} });
    await p.route('**/api/check.php', r => r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({...CHECK, messung: enabled})}));
    await p.route('**/api/messung.php', async r => { calls.push(JSON.parse(r.request().postData()||'{}'));
      if (mode==='fail') return r.fulfill({status:200,contentType:'application/json',body:'{"ok":false,"error":"provider"}'});
      if (mode==='target') return r.fulfill({status:200,contentType:'application/json',body:'{"ok":false,"error":"target"}'});
      return r.fulfill({status:200,contentType:'application/json',body:JSON.stringify({ok:true,at:'28.12.2026 10:00',cats:[{key:'performance',title:'Geschwindigkeit',score:62}],metrics:[{id:'lcp',title:'Größter sichtbarer Inhalt (LCP)',value:'<b>4,6 s</b>',status:'bad',hint:'Hinweis.'}],field:[{title:'LCP',category:'SLOW'}]})}); });
    await p.goto(BASE+'/website-check.html',{waitUntil:'networkidle'}); await run(p); await p.click('dialog [data-chk-choose=uebersicht]');
    const btn = p.locator('[data-check-result] .chk-psi button');
    if (!enabled) { ok(await btn.count()===0, 'Messung: ohne Freischaltung keine Schaltfläche'); await ctx.close(); continue; }
    ok(await btn.isVisible(), 'Messung: Schaltfläche sichtbar, wenn freigeschaltet');
    ok((await p.locator('[data-check-result] .chk-psi').textContent()).includes('Google PageSpeed Insights') && calls.length===0, 'Messung: Hinweis auf Google sichtbar, vor dem Klick kein Abruf');
    mode='fail'; await btn.click(); await p.waitForTimeout(500);
    ok(calls.length===1 && calls[0].token==='a'.repeat(32) && await btn.isEnabled() && (await p.locator('.chk-psi .chk-msg').textContent()).length>10, 'Messung: Fehler zeigt Meldung, Schaltfläche wieder bedienbar, nur Token gesendet');
    { const t = await p.locator('.chk-psi .chk-msg').textContent(); ok(!/blockiert|nicht schnell genug/.test(t) && /Messdienst/.test(t), 'Messung: Anbieterfehler wird neutral beschrieben (kein Vorwurf an die Seite)'); }
    mode='target'; await btn.click(); await p.waitForTimeout(500);
    { const t = await p.locator('.chk-psi .chk-msg').textContent(); ok(/laden oder messen/.test(t) && /kann an der Seite oder/.test(t), 'Messung: nicht ladbare Seite wird vorsichtig beschrieben'); }
    mode='ok'; await btn.click(); await p.waitForTimeout(500);
    ok(calls.length===3 && await p.locator('.chk-psi .chk-bar').count()===1 && await p.locator('.chk-psi .chk-list .chk-item').count()===1, 'Messung: Ergebnis mit Wert und Messgröße');
    ok((await p.locator('.chk-psi').innerHTML()).includes('&lt;b&gt;4,6 s&lt;/b&gt;') && (await p.locator('.chk-psi').textContent()).includes('LCP schlecht'), 'Messung: Markup als Text, Nutzerdaten genannt');
    ok(await p.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth), 'Messung: Handy 390 px ohne seitliches Scrollen');
    await ctx.close(); } }

await b.close(); console.log(fails ? fails+' Fehler' : 'alle bestanden'); process.exit(fails?1:0);
