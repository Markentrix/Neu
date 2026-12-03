import { h, api, zeit, datum, euro } from './common.js';

const ARTEN = { mail: 'E-Mails', anmeldung: 'Anmeldungen', aktion: 'Aktionen im Portal', auftrag: 'Aufträge', anfrage: 'Anfragen', aufgabe: 'Aufgaben', termin: 'Termine', notiz: 'Notizen', zeit: 'Arbeitszeit', kontakt: 'Telefon/WhatsApp u. a.' };
const SYMBOL = { mail: '✉', anmeldung: '🔑', aktion: '⚙', auftrag: '🛠', anfrage: '💬', aufgabe: '☑', termin: '📅', notiz: '📝', zeit: '⏱', kontakt: '📞' };

/** Zeitleiste: alles, was bei diesem Kunden/Lead passiert ist, neueste zuerst, mit Filter nach Art und „Als Nächstes“ oben. `url` liefert { eintraege, naechste }. */
const ERSTE = 5, SCHRITT = 10;
/** Kompakte Liste: zuerst nur die neuesten Einträge, Rest per „Weitere anzeigen“; lange Texte sind gekürzt und lassen sich antippen. */
function liste(eintraege) {
  let sichtbar = ERSTE;
  const ul = h('ul', { class: 'zl' }), mehr = h('p', { class: 'zlmehr' });
  const zeile = (e) => {
    const detail = e.detail ? h('div', { class: 'small muted zldetail', tabindex: '0', role: 'button', 'aria-expanded': 'false', title: 'Antippen zum Aufklappen' }) : null;
    if (detail) {
      detail.textContent = e.detail;
      const umschalten = () => { const auf = detail.classList.toggle('auf'); detail.setAttribute('aria-expanded', String(auf)); };
      detail.addEventListener('click', umschalten);
      detail.addEventListener('keydown', (ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); umschalten(); } });
    }
    return h('li', {}, h('span', { class: 'zlsym', 'aria-hidden': 'true' }, SYMBOL[e.art] || '•'),
      h('div', { class: 'zltext' }, h('div', { class: 'zltitel' }, e.titel), detail, h('div', { class: 'small muted' }, zeit(e.zeit) + (e.von ? ' · ' + e.von : ''))));
  };
  const zeichnen = () => {
    ul.replaceChildren(...eintraege.slice(0, sichtbar).map(zeile));
    const rest = Math.min(eintraege.length, 500) - sichtbar;
    mehr.replaceChildren(rest > 0 ? h('button', { type: 'button', class: 'btn sec', onclick: () => { sichtbar += SCHRITT; zeichnen(); } }, 'Weitere anzeigen (' + rest + ')') : '');
  };
  zeichnen();
  return h('div', {}, ul, mehr);
}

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
      d.eintraege.length ? liste(d.eintraege) : h('p', { class: 'small muted' }, 'Noch keine Einträge.'));
  };
  await laden();
  return box;
}
