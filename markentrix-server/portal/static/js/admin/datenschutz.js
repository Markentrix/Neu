// Sammelseite „Datenschutz & Recht“: Prüfungen, Anfragen, Datenpannen, Aufbewahrung und Verzeichnis als Reiter (die alten Adressen funktionieren weiter).
import { h } from '../common.js';
import { V, NAV, erlaubt } from './kern.js';

export const DATENSCHUTZ_TEILE = [['compliance', 'Prüfungen'], ['dsgvo', 'Anfragen'], ['datenpannen', 'Datenpannen'], ['aufbewahrung', 'Aufbewahrung'], ['verzeichnis', 'Verzeichnis']];

V.datenschutz = async (arg) => {
  const teile = DATENSCHUTZ_TEILE.filter(([id]) => erlaubt(id));
  const aktiv = teile.some(([id]) => id === arg) ? String(arg) : (teile[0] ? teile[0][0] : '');
  const reiter = h('nav', { class: 'tabs', 'aria-label': 'Bereiche von Datenschutz und Recht' }, teile.map(([id, t]) => h('a', { href: '#datenschutz/' + id, class: 'tab' + (id === aktiv ? ' on' : ''), ...(id === aktiv ? { 'aria-current': 'page' } : {}) }, t)));
  const seite = aktiv && V[aktiv] ? await V[aktiv]() : h('div', { class: 'card' }, h('p', { class: 'muted' }, 'Für diesen Bereich fehlt Ihnen das Recht.'));
  return h('div', { class: 'stack' }, reiter, seite);
};
NAV.push(['datenschutz', 'Datenschutz & Recht']);
