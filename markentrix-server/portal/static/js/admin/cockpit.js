import { h, api, rueckgaengig } from '../common.js';
import { sicherApi, zeige } from './kern.js';

/** Start-Karte „Was braucht heute mich?“: nur Dinge mit Entscheidungsbedarf, je mit einem Knopf. Leer = „Alles erledigt“. */
export async function braucheMichKarte() {
  const d = await sicherApi('/api/admin/braucht-mich');
  if (!d) return '';
  const aktion = (p) => {
    const a = p.aktion;
    if (a.typ === 'link') return h('a', { class: 'btn sec small', href: a.href }, a.text);
    return h('button', { class: 'btn sec small', onclick: async (e) => {
      e.target.disabled = true;
      try {
        if (a.typ === 'erinnern') await api('/api/admin/vertrieb/partner/' + a.id + '/erinnern', { method: 'POST', body: { per_mail: false } });
        else {
          await api('/api/admin/aufgaben/' + a.id, { method: 'PATCH', body: { status: 'erledigt' } });
          rueckgaengig('Aufgabe erledigt.', async () => { await api('/api/admin/aufgaben/' + a.id, { method: 'PATCH', body: { status: 'offen' } }); zeige(); });
        }
        e.target.closest('li').classList.add('weg'); e.target.textContent = 'Erledigt ✓';
      } catch (x) { e.target.disabled = false; alert(x.message); }
    } }, a.text);
  };
  return h('div', { class: 'card', id: 'braucht-mich' }, h('h2', {}, 'Was braucht heute mich?', d.anzahl ? h('span', { class: 'badge', style: 'margin-left:8px' }, d.anzahl) : ''),
    d.anzahl ? h('ul', { class: 'prio' }, d.punkte.map(p => h('li', {}, h('span', { class: 'pill ' + (p.prio === 1 ? 'err' : 'warn') }, p.prio === 1 ? 'Jetzt' : 'Heute'),
      h('div', { class: 'pt' }, h('b', {}, p.titel), h('span', { class: 'small muted' }, p.text)), aktion(p))))
      : h('p', {}, h('span', { class: 'pill ok' }, '✓ Alles erledigt'), ' Nichts wartet auf deine Entscheidung.'),
    d.anzahl ? h('p', { class: 'small muted' }, h('button', { class: 'btn sec small', onclick: () => zeige() }, 'Neu laden')) : '');
}
