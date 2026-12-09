// Closer-Sicht auf „Heute“: neu übergebene Leads mit Wartezeit, Gespräche ohne Ergebnis, nächste Gespräche. Ohne Einträge erscheint nichts.
import { h, api, zeit } from './common.js';

const warte = (std) => std == null ? '' : std < 1 ? 'gerade eben übergeben' : std < 24 ? 'wartet seit ' + std + ' Std.' : 'wartet seit ' + Math.floor(std / 24) + ' Tag(en)';

export async function closerKarte() {
  const d = await api('/api/vertrieb/closer/uebersicht', { leise: true }).catch(() => null);
  if (!d || !(d.neu.length || d.ergebnis_offen.length || d.kommend.length)) return '';
  const zeile = (l, text, klasse = '') => h('li', {}, h('a', { href: '#lead/' + l.id, class: klasse, style: 'font-weight:600' }, l.firma), h('span', { class: 'small muted' }, ' · ' + text));
  return h('div', { class: 'card', id: 'closerkarte' }, h('h2', {}, 'Als Closer'),
    d.neu.length ? h('div', {}, h('h3', { style: 'margin:0 0 4px' }, 'Neu übergeben (' + d.neu.length + ')'), h('p', { class: 'small muted', style: 'margin:0 0 6px' }, 'Bitte die Übergabe lesen, bevor du anrufst. Der Kunde kennt den Setter schon.'),
      h('ul', { style: 'margin:0;padding-left:18px' }, d.neu.map(l => zeile(l, [l.setter ? 'von ' + l.setter : '', warte(l.wartet_stunden), l.termin ? 'Gespräch ' + zeit(l.termin) : 'noch kein Termin'].filter(Boolean).join(' · '), 'neuuebergeben')))) : '',
    d.ergebnis_offen.length ? h('div', {}, h('h3', { style: 'margin:8px 0 4px' }, 'Gespräch war, Ergebnis fehlt (' + d.ergebnis_offen.length + ')'),
      h('ul', { style: 'margin:0;padding-left:18px' }, d.ergebnis_offen.map(l => zeile(l, 'Gespräch endete ' + zeit(l.ende) + '. Angebot, Wiedervorlage oder „kein Interesse“ eintragen.', 'ergebnisoffen')))) : '',
    d.kommend.length ? h('div', {}, h('h3', { style: 'margin:8px 0 4px' }, 'Deine nächsten Gespräche'),
      h('ul', { style: 'margin:0;padding-left:18px' }, d.kommend.map(l => zeile(l, zeit(l.start), 'kommend')))) : '');
}
