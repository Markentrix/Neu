// Closer-Sicht auf „Heute“: neu übergebene Leads mit Wartezeit, Gespräche ohne Ergebnis, nächste Gespräche. Ohne Einträge erscheint nichts.
import { h, api, zeit, datum, melde } from './common.js';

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

/** Abwesend? Für Closer: in dieser Zeit bekommst du keine neuen Gespräche zugeteilt. Nur sichtbar für Closer (und Setter und Closer). */
const WT = [[1, 'Mo'], [2, 'Di'], [3, 'Mi'], [4, 'Do'], [5, 'Fr'], [6, 'Sa'], [7, 'So']];

/** Feste Sperrzeiten je Wochentag (z. B. Mittagspause): In dieser Zeit werden keine Gespräche gebucht. */
async function sperrzeitenBlock() {
  const d = await api('/api/vertrieb/sperrzeiten'), m = h('div');
  const speichern = async (liste) => { try { await api('/api/vertrieb/sperrzeiten', { method: 'PUT', body: { sperrzeiten: liste } }); location.reload(); } catch (x) { melde(m, x.message); } };
  const boxen = WT.map(([n, t]) => h('label', { style: 'display:inline-flex;gap:3px;align-items:center;margin-right:8px' }, h('input', { type: 'checkbox', value: String(n), style: 'width:auto' }), t));
  const von = h('input', { type: 'time', value: '12:00', 'aria-label': 'Sperrzeit von' }), bis = h('input', { type: 'time', value: '13:00', 'aria-label': 'Sperrzeit bis' });
  return h('div', { class: 'stack', style: 'margin-top:12px' }, h('h3', { style: 'margin:0' }, 'Feste Sperrzeiten'), h('p', { class: 'small muted', style: 'margin:0' }, 'Zum Beispiel Mittagspause oder ein fester freier Tag. In diesen Zeiten werden dir keine Gespräche gebucht.'),
    d.sperrzeiten.length ? h('ul', { style: 'margin:0;padding-left:18px' }, d.sperrzeiten.map((e, i) => h('li', {}, d.text[i] + ' ', h('button', { class: 'btn sec small', type: 'button', onclick: () => speichern(d.sperrzeiten.filter((_, j) => j !== i)) }, 'Entfernen')))) : h('p', { class: 'small muted', style: 'margin:0' }, 'Keine Sperrzeiten eingetragen.'),
    h('div', {}, boxen), h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;align-items:center' }, von, h('span', {}, 'bis'), bis,
      h('button', { class: 'btn sec', type: 'button', onclick: () => { const tage = boxen.map(b => b.querySelector('input')).filter(i => i.checked).map(i => Number(i.value)); if (!tage.length) return melde(m, 'Bitte mindestens einen Wochentag wählen.'); speichern([...d.sperrzeiten, { tage, von: von.value, bis: bis.value }]); } }, 'Sperrzeit hinzufügen')), m);
}

export async function abwesenheitKarte() {
  const r = await api('/api/vertrieb/rolle', { leise: true }).catch(() => null);
  if (!r || !['closer', 'beides'].includes(r.unterrolle)) return '';
  const a = await api('/api/vertrieb/abwesenheit');
  const m = h('div'), von = h('input', { type: 'date', value: a.von || '', 'aria-label': 'Abwesend von' }), bis = h('input', { type: 'date', value: a.bis || '', 'aria-label': 'Abwesend bis' });
  const speichern = async (leer) => { try { await api('/api/vertrieb/abwesenheit', { method: 'PUT', body: leer ? { von: null, bis: null } : { von: von.value || null, bis: bis.value || null } }); location.reload(); } catch (x) { melde(m, x.message); } };
  return h('details', { class: 'card', id: 'abwesenheit', open: a.aktiv }, h('summary', {}, a.aktiv ? '🌴 Du bist abwesend bis ' + datum(a.bis) : 'Abwesend? Dann bekommst du keine neuen Gespräche'),
    h('div', { class: 'stack', style: 'margin-top:8px' }, h('p', { class: 'small muted' }, 'In diesem Zeitraum teilt das Portal dir keine neuen Leads und Gespräche zu. Schon zugeteilte Leads, die du nicht öffnest, gehen an einen anderen Closer, wenn Markentrix die automatische Neuverteilung eingeschaltet hat.'),
      h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;align-items:center' }, h('label', { style: 'margin:0' }, 'Von'), von, h('label', { style: 'margin:0' }, 'bis'), bis),
      m, h('div', { class: 'row', style: 'gap:8px' }, h('button', { class: 'btn', type: 'button', onclick: () => speichern(false) }, 'Speichern'), a.von ? h('button', { class: 'btn sec', type: 'button', onclick: () => speichern(true) }, 'Wieder da') : ''), await sperrzeitenBlock().catch(() => '')));
}
