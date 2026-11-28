import { h, api, zeit, datum, euro } from './common.js';

const ARTEN = { mail: 'E-Mails', anmeldung: 'Anmeldungen', aktion: 'Aktionen im Portal', auftrag: 'Aufträge', anfrage: 'Anfragen', aufgabe: 'Aufgaben', termin: 'Termine', notiz: 'Notizen', zeit: 'Arbeitszeit', kontakt: 'Telefon/WhatsApp u. a.' };
const SYMBOL = { mail: '✉', anmeldung: '🔑', aktion: '⚙', auftrag: '🛠', anfrage: '💬', aufgabe: '☑', termin: '📅', notiz: '📝', zeit: '⏱', kontakt: '📞' };

/** Zeitleiste: alles, was bei diesem Kunden/Lead passiert ist, neueste zuerst, mit Filter nach Art und „Als Nächstes“ oben. `url` liefert { eintraege, naechste }. */
export async function zeitleisteKarte(url, titel = 'Zeitleiste') {
  const box = h('div', { class: 'card' });
  const laden = async (art = '') => {
    const d = await api(url + (art ? '?art=' + art : '')).catch(() => null);
    if (!d) { box.replaceChildren(); return; }
    const n = d.naechste || {}, hat = (n.aufgaben || []).length + (n.termine || []).length + (n.rechnungen || []).length;
    const filter = h('select', { 'aria-label': 'Art filtern', onchange: () => laden(filter.value) }, h('option', { value: '' }, 'Alles'), Object.entries(ARTEN).map(([k, v]) => h('option', { value: k, selected: k === art }, v)));
    box.replaceChildren(h('div', { class: 'row', style: 'align-items:center;gap:8px;flex-wrap:wrap' }, h('h2', { class: 'grow', style: 'margin:0' }, titel), filter),
      hat ? h('div', { class: 'small', style: 'margin:8px 0;padding:8px;border:1px solid var(--line);border-radius:8px' }, h('b', {}, 'Als Nächstes'),
        (n.termine || []).map(t => h('div', {}, '📅 ' + zeit(t.start) + ' · Beratungsgespräch')),
        (n.aufgaben || []).map(t => h('div', {}, '☑ ' + t.titel + (t.faellig_am ? ' · fällig ' + datum(t.faellig_am) : '') + (t.zustaendig ? ' · ' + t.zustaendig : ''))),
        (n.rechnungen || []).map(t => h('div', {}, '💶 Rechnung ' + t.nummer + ' offen: ' + euro(t.brutto_cent) + (t.faellig_am ? ' · fällig ' + datum(t.faellig_am) : '')))) : '',
      d.eintraege.length ? h('ul', { style: 'list-style:none;padding:0;margin:8px 0 0' }, d.eintraege.slice(0, 60).map(e => h('li', { style: 'display:flex;gap:10px;padding:6px 0;border-bottom:1px solid var(--line)' },
        h('span', { 'aria-hidden': 'true' }, SYMBOL[e.art] || '•'), h('div', { class: 'grow' }, h('div', {}, e.titel), e.detail ? h('div', { class: 'small muted' }, e.detail) : ''),
        h('div', { class: 'small muted', style: 'text-align:right;white-space:nowrap' }, zeit(e.zeit), h('div', {}, e.von || ''))))) : h('p', { class: 'small muted' }, 'Noch keine Einträge.'),
      d.eintraege.length > 60 ? h('p', { class: 'small muted' }, 'Die 60 neuesten Einträge. Mit dem Filter siehst du gezielt eine Art.') : '');
  };
  await laden();
  return box;
}
