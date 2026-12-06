import { h, api } from './common.js';

/** Balken oben, solange ein Admin das Portal „als jemand anderes“ ansieht (nur lesen). */
export function ansichtBalken(m) {
  if (document.getElementById('ansichtbalken')) return;
  const bis = new Date(m.ansicht.bis);
  const knopf = h('button', { type: 'button', class: 'btn small', onclick: async () => { knopf.disabled = true; try { const r = await api('/api/ansicht/beenden', { method: 'POST' }); location.href = r.ziel; } catch { location.href = '/admin'; } } }, 'Ansicht beenden');
  document.body.prepend(h('div', { id: 'ansichtbalken', role: 'status' }, h('span', {}, '👁 Ansicht als ' + (m.name || m.email) + ' (' + (m.rolle === 'vertrieb' ? 'Vertriebler' : 'Kunde') + ') – nur Ansehen, nichts wird gespeichert. Endet um ' + bis.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }) + ' Uhr.'), knopf));
  document.body.classList.add('mit-ansichtbalken');
}
