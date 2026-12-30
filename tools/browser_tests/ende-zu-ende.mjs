// Ende-zu-Ende-Test OHNE Attrappen im Browser: echte Formulare, echter Website-Check, echte PHP-Endpunkte.
// Wird von tools/tests/ende-zu-ende.py gestartet (das stellt Server, Mailserver und Portal-Ersatz bereit und wertet die Mails aus).
// Umgebung: PW_DIR, BASE, CHECK_URL (lokale Testseite für den Check), OUT (Datei für das Ergebnis als JSON).
import fs from 'fs';
import { createRequire } from 'module';
const require = createRequire((process.env.PW_DIR || '/opt/node-tools') + '/'); const { chromium } = require('playwright');
const BASE = process.env.BASE, CHECK_URL = process.env.CHECK_URL, OUT = process.env.OUT;
const b = await chromium.launch(); const res = []; const ok = (c, m) => { console.log((c ? 'OK     ' : 'FEHLER ') + m); res.push({ ok: !!c, m }); };
async function page(w = 1280) {
  const ctx = await b.newContext({ viewport: { width: w, height: 900 } }); const p = await ctx.newPage();
  const errs = []; p.on('pageerror', e => errs.push(String(e).slice(0, 160)));
  p.on('console', m => { if (m.type() === 'error' && !/portal\.markentrix\.de|ERR_FAILED|ERR_BLOCKED|Failed to load resource/.test(m.text())) errs.push(m.text().slice(0, 160)); });
  await p.addInitScript(() => { try { localStorage.setItem('mx-consent', JSON.stringify({ v: 2, analytics: false, ts: Date.now() })); } catch (e) {} });
  await p.route(/portal\.markentrix\.de|googletagmanager|google-analytics|metricool/, r => r.abort()); // nichts an Dritte
  const apis = []; p.on('response', async r => { if (/\/api\//.test(r.url())) apis.push({ url: r.url().replace(BASE, ''), status: r.status() }); });
  return { ctx, p, errs, apis };
}
const open = async (p, u) => { await p.goto(BASE + u, { waitUntil: 'load' }); await p.addStyleTag({ content: '.reveal{opacity:1!important;transform:none!important}*{animation:none!important;transition:none!important}' }); await p.waitForTimeout(400); };
async function sendForm(name, url, sel, fill, extra) {
  const { ctx, p, errs, apis } = await page(); await open(p, url);
  const form = p.locator(sel).first(); await form.scrollIntoViewIfNeeded();
  for (const [s, v] of Object.entries(fill)) await form.locator(s).fill(v);
  if (extra) await extra(p, form);
  if (await form.locator('input[name=einwilligung]').count()) await form.locator('input[name=einwilligung]').check();
  if (await form.locator('input[name=unternehmer]').count()) await form.locator('input[name=unternehmer]').check();
  await form.locator('[type=submit]').click();
  await p.waitForSelector('.form-msg.is-success, .form-msg.is-error', { state: 'attached', timeout: 20000 }).catch(() => {});
  await p.waitForTimeout(600);
  const post = apis.find(a => /anfrage\.php/.test(a.url));
  ok(post && post.status === 200, `${name}: anfrage.php antwortet 200 (${post ? post.status : 'keine Anfrage gesendet'})`);
  ok(await form.locator('.form-msg.is-success').count() === 1 && await form.locator('.form-msg.is-error').count() === 0, `${name}: Erfolgsmeldung sichtbar, keine Fehlermeldung`);
  ok(errs.length === 0, `${name}: keine Skriptfehler im Browser ${errs.join(' | ')}`);
  await ctx.close();
}
await sendForm('Kontaktformular', '/kontakt.html', 'form[name=kontakt]', { '[name=name]': 'Erika E2E', '[name=email]': 'erika.e2e@example.org', '[name=nachricht_text]': 'Testnachricht aus dem Ende-zu-Ende-Test' },
  async (p, f) => { const s = f.locator('select[name=thema]'); if (await s.count()) await s.selectOption({ index: 1 }); });
await sendForm('Rückruf (Preise)', '/preise.html', 'form[name=rueckruf]', { '[name=name]': 'Rudi Rückruf', '[name=tel]': '0511 123456' });
await sendForm('Bewerbung', '/partner-werden.html', 'form[name=bewerbung]', { '[name=name]': 'Bea Bewerbung', '[name=email]': 'bea.e2e@example.org' },
  async (p, f) => { await f.locator('select[name=rolle]').selectOption({ index: 1 }); });
await sendForm('Checkliste (PDF)', '/website-checkliste.html', 'form[name=checkliste-pdf]', { '[name=name]': 'Carla Check', '[name=email]': 'carla.e2e@example.org' });

// Website-Check: echte Prüfung einer lokalen Testseite, einfache Übersicht, dann Kurzbericht per Mail
{ const { ctx, p, errs, apis } = await page(); await open(p, '/website-check.html');
  await p.fill('form[data-check] [name=url]', CHECK_URL); await p.click('form[data-check] [type=submit]');
  await p.waitForSelector('dialog[open]', { timeout: 60000 }).catch(() => {});
  const err = await p.locator('form[data-check] .chk-msg').textContent().catch(() => '');
  ok(await p.locator('dialog[open]').count() === 1, `Website-Check: Prüfung liefert ein Ergebnis (Meldung: ${JSON.stringify((err || '').slice(0, 80))})`);
  const chk = apis.find(a => /check\.php/.test(a.url)); ok(chk && chk.status === 200, `Website-Check: check.php antwortet 200 (${chk ? chk.status : 'keine'})`);
  if (await p.locator('dialog[open]').count()) {
    await p.click('dialog [data-chk-choose=uebersicht]'); await p.waitForTimeout(500);
    ok(await p.locator('[data-check-result] .chk-ring').isVisible(), 'Website-Check: Gesamtwert sichtbar');
    ok(await p.locator('[data-check-result] .chk-bar').count() >= 4, 'Website-Check: Bereichswerte sichtbar');
    ok(await p.locator('[data-check-result] .chk-top .chk-item').count() === 3, 'Website-Check: die drei wichtigsten Punkte sichtbar');
    await p.click('[data-check-upgrade] [data-chk-choose=bericht]'); await p.waitForSelector('dialog[open] form[data-check-lead]:not([hidden])');
    const f = p.locator('dialog form[data-check-lead]');
    await f.locator('[name=email]').fill('check.e2e@example.org'); await f.locator('[name=einwilligung]').check(); await f.locator('[name=unternehmer]').check();
    await f.locator('[type=submit]').click(); await p.waitForTimeout(2500);
    const an = apis.filter(a => /anfrage\.php/.test(a.url)); ok(an.length === 1 && an[0].status === 200, `Website-Check: Berichtsanfrage an anfrage.php antwortet 200 (${an.map(a => a.status)})`);
    ok(await p.locator('[data-check-findings]').isVisible(), 'Website-Check: Befunde nach der Anfrage sichtbar');
  }
  ok(errs.length === 0, `Website-Check: keine Skriptfehler im Browser ${errs.join(' | ')}`); await ctx.close(); }

// Website-Check mit unerreichbarer Adresse: verständliche Meldung statt Absturz
{ const { ctx, p } = await page(); await open(p, '/website-check.html');
  await p.fill('form[data-check] [name=url]', 'http://127.0.0.1:1/'); await p.click('form[data-check] [type=submit]'); await p.waitForTimeout(6000);
  const m = (await p.locator('form[data-check] .chk-msg').textContent()) || '';
  ok(m.length > 10 && !/undefined|\[object/.test(m), `Website-Check: unerreichbare Adresse ergibt Meldung (${JSON.stringify(m.slice(0, 80))})`); await ctx.close(); }

// Google-Bewertungen auf der Startseite aus dem eigenen Endpunkt
{ const { ctx, p, errs } = await page(); await open(p, '/'); await p.waitForTimeout(1500);
  const n = await p.locator('[data-rev-list] figure').count(); ok(n >= 1, `Startseite: Google-Bewertungen aus /api/bewertungen.php angezeigt (${n})`);
  ok(errs.length === 0, `Startseite: keine Skriptfehler ${errs.join(' | ')}`); await ctx.close(); }
await b.close(); fs.writeFileSync(OUT, JSON.stringify(res)); process.exit(res.every(r => r.ok) ? 0 : 1);
