// Karte „Nächster Schritt“ oben im Kunden: der eine wichtigste nächste Schritt, sonst „alles in Ordnung“.
import { h, api } from '../common.js';

export async function naechsterSchrittKarte(kid) {
  const d = await api('/api/admin/kunden/' + kid + '/naechster-schritt');
  const s = d.schritt;
  if (!s) return h('div', { class: 'card naechster ok', id: 'naechster-schritt' }, h('p', { style: 'margin:0' }, h('span', { class: 'pill ok' }, '✓ Nächster Schritt'), ' Bei diesem Kunden wartet gerade nichts auf dich.'));
  return h('div', { class: 'card naechster', id: 'naechster-schritt' }, h('div', { class: 'row' },
    h('div', { class: 'grow' }, h('span', { class: 'pill warn' }, 'Nächster Schritt'), h('p', { style: 'margin:6px 0 2px' }, h('b', {}, s.titel)), h('p', { class: 'small muted', style: 'margin:0' }, s.text)),
    s.link ? h('a', { class: 'btn', href: s.link }, s.knopf) : ''));
}
