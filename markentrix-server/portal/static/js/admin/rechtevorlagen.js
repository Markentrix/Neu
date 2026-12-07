import { h } from '../common.js';

/** Typische Rollen als Vorlage: setzt die Rechte-Häkchen in einem Block mit einem Klick (danach noch änderbar). */
const VORLAGEN = [
  ['Buchhaltung', ['finanzen'], 'Angebote, Rechnungen und Preise'],
  ['Vertriebsleitung', ['leads', 'nachrichten'], 'Leads, Vertrieb und Nachrichten'],
  ['Support', ['kunden', 'nachrichten'], 'Kunden und Nachrichten'],
  ['Alles außer Einstellungen', ['kunden', 'nachrichten', 'leads', 'finanzen'], 'Alles, nur nicht Einstellungen und Protokoll'],
];

export function vorlagenLeiste(block) {
  return h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap;margin:6px 0' }, h('span', { class: 'small muted' }, 'Vorlage:'),
    VORLAGEN.map(([name, rechte, titel]) => h('button', { type: 'button', class: 'btn sec small', title: titel, onclick: () => block.querySelectorAll('input[data-r]').forEach(i => { i.checked = rechte.includes(i.dataset.r); }) }, name)));
}
