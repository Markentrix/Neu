// Öffnet JEDE gebaute Seite (auch die nicht in der Sitemap) im Browser (Handy- und Desktopbreite) und meldet: Skriptfehler, Konsolenfehler, fehlgeschlagene Anfragen an die eigene Seite,
// Antworten mit Status ab 400 für eigene Dateien, Bilder ohne Inhalt, horizontales Überlaufen. Fremde Hosts sind gesperrt (nichts geht an Dritte).
// Umgebung: PW_DIR, BASE (Standard http://localhost:8766, gebaute Seite, z. B. python3 -m http.server 8766 in dist/ oder der PHP-Server aus ende-zu-ende.py).
import fs from 'fs'; import { createRequire } from 'module';
const BASE = (process.env.BASE || 'http://localhost:8766').replace(/\/$/, ''); const require = createRequire((process.env.PW_DIR || '/opt/node-tools') + '/'); const { chromium } = require('playwright');
const DIST = process.env.DIST || 'dist'; const walk = d => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(d + '/' + e.name) : [d + '/' + e.name]);
const paths = walk(DIST).filter(f => f.endsWith('.html') && !/\/(google|BingSite)/.test(f)).map(f => '/' + f.slice(DIST.length + 1).replace(/index\.html$/, '').replace(/\.html$/, ''));
const b = await chromium.launch(); let fehler = 0; const queue = [...paths];
async function worker() {
  while (queue.length) {
    const path = queue.shift();
    for (const w of [390, 1280]) {
      const ctx = await b.newContext({ viewport: { width: w, height: 900 } }); const p = await ctx.newPage(); const probs = [];
      await p.addInitScript(() => { try { localStorage.setItem('mx-consent', JSON.stringify({ v: 2, analytics: false, ts: Date.now() })); } catch (e) {} });
      await p.route(url => !/^https?:\/\/(localhost|127\.0\.0\.1)/.test(url.href) && !/^(data|blob):/.test(url.href), r => r.abort());
      p.on('pageerror', e => probs.push('Skriptfehler: ' + String(e).slice(0, 140)));
      p.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|ERR_FAILED|ERR_BLOCKED/.test(m.text())) probs.push('Konsole: ' + m.text().slice(0, 140)); });
      p.on('response', r => { if (r.url().startsWith(BASE) && r.status() >= 400 && !/\/api\//.test(r.url()) && !/favicon/.test(r.url())) probs.push(`Status ${r.status()}: ${r.url().replace(BASE, '')}`); });
      p.on('requestfailed', r => { if (r.url().startsWith(BASE) && !/ERR_ABORTED/.test(r.failure()?.errorText || '')) probs.push('Anfrage fehlgeschlagen: ' + r.url().replace(BASE, '')); });
      try {
        await p.goto(BASE + path, { waitUntil: 'load', timeout: 30000 }); await p.waitForTimeout(500);
        await p.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 700) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 40)); } window.scrollTo(0, 0); });
        const r = await p.evaluate(() => ({
          over: document.documentElement.scrollWidth - document.documentElement.clientWidth,
          imgs: [...document.images].filter(i => i.complete && i.naturalWidth === 0 && i.currentSrc && !i.currentSrc.startsWith('data:')).map(i => i.currentSrc.slice(-60)),
          h1: document.querySelectorAll('h1').length, main: !!document.querySelector('main'), foot: !!document.querySelector('footer'), emptyLinks: [...document.querySelectorAll('a')].filter(a => !a.textContent.trim() && !a.getAttribute('aria-label') && !a.querySelector('img[alt]:not([alt=""]),svg[aria-label],svg title')).length,
          raw: /\{\{|undefined|\[object Object\]|NaN/.test(document.body.innerText) }));
        if (r.over > 1) probs.push('Seite läuft seitlich über um ' + r.over + ' px'); if (r.imgs.length) probs.push('Bild ohne Inhalt: ' + r.imgs.join(', '));
        if (r.h1 !== 1) probs.push(r.h1 + ' H1'); if ((!r.main || !r.foot) && !path.startsWith('/karte')) probs.push('main oder footer fehlt'); if (r.emptyLinks) probs.push(r.emptyLinks + ' Link(s) ohne Text'); if (r.raw) probs.push('Platzhalter/undefined/NaN im sichtbaren Text');
      } catch (e) { probs.push('Laden fehlgeschlagen: ' + String(e).slice(0, 100)); }
      if (probs.length) { fehler++; console.log(`FEHLER ${w}px ${path}\n   ` + [...new Set(probs)].join('\n   ')); }
      await ctx.close();
    }
  }
}
await Promise.all([worker(), worker(), worker()]); await b.close();
console.log(`${paths.length} Seiten bei 390 und 1280 px geöffnet, Seiten mit Befund: ${fehler}`); process.exit(fehler ? 1 : 0);
