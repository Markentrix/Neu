// Handy: lange Erklärtexte direkt unter einer Kartenüberschrift werden auf zwei Zeilen gekürzt; „mehr“ klappt sie auf.
// Die Seiten selbst bleiben unverändert, am Rechner passiert nichts.
import { h } from './common.js';

const LANG = 110;                       // ab so vielen Zeichen wird gekürzt
const WAEHLER = '.main .card > h2 + p.small.muted, .main .card > h2 + p.muted.small';

export function kompakt() {
  if (typeof document === 'undefined' || !window.matchMedia) return;
  const mq = window.matchMedia('(max-width: 900px)');
  let geplant = false;
  const lauf = () => {
    geplant = false;
    if (!mq.matches) return;
    document.querySelectorAll(WAEHLER).forEach((el) => {
      const p = /** @type {HTMLElement} */ (el);
      if (p.dataset.kompakt) return;
      p.dataset.kompakt = '1';
      if ((p.textContent || '').trim().length < LANG) return;
      p.classList.add('erkl');
      const id = p.id || (p.id = 'erkl' + Math.random().toString(36).slice(2, 8));
      const k = h('button', { type: 'button', class: 'erklmehr', 'aria-expanded': 'false', 'aria-controls': id }, 'mehr');
      k.addEventListener('click', () => {
        const auf = p.classList.toggle('erklauf');
        k.setAttribute('aria-expanded', String(auf)); k.textContent = auf ? 'weniger' : 'mehr';
      });
      p.after(k);
    });
  };
  const plane = () => { if (!geplant) { geplant = true; requestAnimationFrame(lauf); } };
  new MutationObserver(plane).observe(document.body, { childList: true, subtree: true });
  mq.addEventListener('change', plane);
  plane();
}
