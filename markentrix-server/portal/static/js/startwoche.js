// Vertriebler-Startseite: „Dein Fokus“ (Feedback von Markentrix) und „Deine erste Woche“ (Wochenplan nach der Rollenvergabe).
import { h, api } from './common.js';

/** Liefert { oben, unten }: kleine Karten für die Heute-Seite (leer, wenn nichts anliegt). */
export async function startKarten() {
  const [f, w, ns] = await Promise.all([api('/api/vertrieb/fokus').catch(() => ({ fokus: null })), api('/api/vertrieb/startwoche').catch(() => ({ plan: null })), api('/api/vertrieb/naechster-schritt', { leise: true }).catch(() => ({ schritt: null }))]);
  let oben = '', unten = '';
  const sch = ns && ns.schritt, schrittKarte = sch ? h('div', { class: 'card', role: 'region', 'aria-label': 'Dein nächster Schritt', style: 'border-left:4px solid var(--accent,#2b8cff);display:flex;flex-wrap:wrap;align-items:center;gap:10px' }, h('div', { class: 'grow', style: 'min-width:220px' }, h('span', { class: 'small muted' }, 'Dein nächster Schritt'), h('div', {}, h('b', {}, sch.titel)), h('div', { class: 'small' }, sch.text)), h('a', { class: 'btn', href: sch.link }, sch.knopf)) : '';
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
  return { oben: h('div', { style: 'display:contents' }, schrittKarte, oben), unten };
}
