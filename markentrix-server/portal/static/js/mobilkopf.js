// Handy-Kopfzeile (bis 900 px): schmale, angeheftete Leiste mit Zurück-Pfeil, Seitentitel, Hilfe und Glocke.
// Ersetzt das große Logo-Band samt Namenszeile; die Seiten selbst werden nicht verändert. Am Rechner bleibt alles wie bisher.
import { h } from './common.js';
import { symbol } from './symbole.js';

let navigiert = 0;

function titelVon(side) {
  const an = side.querySelector('a.nav.on');
  const text = an ? [...an.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join('').trim() : '';
  return text || (document.title || 'Markentrix').replace(/^Markentrix\s*/, '') || 'Markentrix';
}

function zurueckZiel() {
  const teile = location.hash.replace(/^#/, '').split('?')[0].split('/').filter(Boolean);
  const erste = [...document.querySelectorAll('.tabbar a')].map((a) => (a.getAttribute('href') || '').replace(/^#/, ''));
  const hauptseite = erste.includes(teile[0] || '');
  return { zeigen: teile.length > 1 || (teile.length === 1 && !hauptseite), start: erste[0] || 'heute' };
}

export function mobilKopf() {
  if (typeof document === 'undefined' || !window.matchMedia) return;
  const mq = window.matchMedia('(max-width: 900px)');
  const seite = () => { document.documentElement.dataset.seite = location.hash.replace(/^#/, '').split(/[/?]/)[0] || 'start'; };
  window.addEventListener('hashchange', () => { navigiert++; seite(); }); seite();
  /** Die erste Kartenüberschrift wiederholt oft den Seitentitel („Meine Leads“): am Handy weglassen. */
  const doppelt = () => {
    const t = document.querySelector('.shell.mobilleiste > .side .kopftitel');
    if (!t || !mq.matches) return;
    const soll = (t.textContent || '').trim().toLowerCase();
    [...document.querySelectorAll('.main h2')].slice(0, 3).forEach((h2) => {
      const x = [...h2.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join('').trim().toLowerCase();
      if (x && x === soll) h2.classList.add('titelwiederholung');
    });
  };
  const lauf = () => {
    const side = document.querySelector('.shell.mobilleiste > .side');
    // The shared application header already handles all viewport sizes.
    if (side && side.closest('.app-shell')) return;
    doppelt();
    if (!side || !mq.matches || side.querySelector('.kopftitel')) return;
    const z = zurueckZiel(), marke = side.querySelector('.brand');
    const titel = h('span', { class: 'kopftitel' }, titelVon(side));
    const hilfe = h('button', { type: 'button', class: 'kopfknopf kopfhilfe', 'aria-label': 'Hilfe zu dieser Seite', onclick: () => { const k = document.getElementById('hilfeknopf'); if (k) k.click(); } }, symbol('hilfe', 22));
    if (marke) marke.after(titel); else side.prepend(titel);
    titel.after(hilfe);
    if (z.zeigen) {
      side.classList.add('mitzurueck');
      side.prepend(h('button', { type: 'button', class: 'kopfknopf kopfzurueck', 'aria-label': 'Zurück', onclick: () => { if (navigiert > 0 && history.length > 1) history.back(); else location.hash = '#' + z.start; } }, symbol('zurueck', 24)));
    }
  };
  new MutationObserver(() => window.setTimeout(lauf, 0)).observe(document.documentElement, { childList: true, subtree: true });
  mq.addEventListener('change', () => { document.querySelectorAll('.kopftitel,.kopfknopf').forEach((e) => e.remove()); document.querySelectorAll('.side.mitzurueck').forEach((e) => e.classList.remove('mitzurueck')); lauf(); });
  lauf();
}
