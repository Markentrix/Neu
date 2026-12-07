// Vertriebler-Startseite: „Dein Fokus“ (Feedback von Markentrix) und „Deine erste Woche“ (Wochenplan nach der Rollenvergabe).
import { h, api } from './common.js';

/** Liefert { oben, unten }: kleine Karten für die Heute-Seite (leer, wenn nichts anliegt). */
export async function startKarten() {
  const [f, w] = await Promise.all([api('/api/vertrieb/fokus').catch(() => ({ fokus: null })), api('/api/vertrieb/startwoche').catch(() => ({ plan: null }))]);
  let oben = '', unten = '';
  if (f.fokus) {
    const k = f.fokus, karte = h('div', { class: 'card', 'aria-label': 'Dein Fokus', style: 'border-left:4px solid var(--accent,#2b8cff)' }, h('h2', {}, 'Dein Fokus diese Woche'), h('p', {}, k.text),
      h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' }, k.link ? h('a', { class: 'btn sec small', href: k.link }, k.thema + ' öffnen') : '',
        k.gelesen ? '' : h('button', { class: 'btn small', onclick: async (e) => { e.target.disabled = true; try { await api('/api/vertrieb/fokus/' + k.id + '/gelesen', { method: 'POST' }); karte.remove(); } catch { e.target.disabled = false; } } }, 'Verstanden')));
    if (!k.gelesen) oben = karte; else unten = karte;
  }
  if (w.plan && !w.plan.fertig) {
    const p = w.plan, offen = p.punkte.filter(x => !x.erledigt).length;
    unten = h('div', { style: 'display:contents' }, unten, h('details', { class: 'card', open: p.tag <= 3, 'aria-label': 'Deine erste Woche' }, h('summary', { style: 'cursor:pointer;font-weight:600' }, p.titel + ' · ' + offen + ' von ' + p.punkte.length + ' Schritten offen'),
      h('p', {}, p.text), h('ul', { style: 'list-style:none;padding:0;margin:0' }, p.punkte.map(x => h('li', { style: 'margin:6px 0' }, x.erledigt ? '✅ ' : '⬜ ', h('span', { class: 'small muted' }, x.tag + ': '), x.erledigt ? x.text : h('a', { href: x.link }, x.text))))));
  }
  return { oben, unten };
}
