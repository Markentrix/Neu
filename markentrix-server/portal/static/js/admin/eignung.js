// Admin: Ergebnis des Fragebogens eines Vertrieblers, Rolle bestätigen
import { h, api, melde, datum } from '../common.js';

export async function eignungKarte(pid) {
  const box = h('div', { class: 'card' }), m = h('div');
  const laden = async () => {
    const d = await api('/api/admin/vertrieb/partner/' + pid + '/eignung');
    if (!d.erforderlich && !d.abgegeben) { box.replaceChildren(h('h2', {}, 'Eignung und Einführung'), h('p', { class: 'small muted' }, 'Für diesen Vertriebler ist kein Fragebogen vorgesehen (vorhanden vor Einführung des Fragebogens).')); return; }
    const aktion = async (pfad, body) => { try { await api('/api/admin/vertrieb/partner/' + pid + '/eignung/' + pfad, { method: 'POST', body: body || {} }); await laden(); } catch (x) { melde(m, x.message); } };
    box.replaceChildren(h('h2', {}, 'Eignung und Einführung'), m,
      h('p', { class: 'small' }, 'Einführung: ', d.einfuehrung_am ? 'abgeschlossen am ' + datum(d.einfuehrung_am) : 'noch offen'),
      !d.abgegeben ? h('p', { class: 'muted' }, 'Der Fragebogen ist noch nicht abgegeben.') : h('div', {},
        h('p', {}, h('b', {}, 'Vorschlag: ' + d.vorschlag_text), d.sicherheit ? h('span', { class: 'pill ' + (d.sicherheit === 'eindeutig' ? 'ok' : 'warn'), style: 'margin-left:8px' }, d.sicherheit) : '', '  ·  Setter ' + d.setter + '/' + d.max.setter + '  ·  Closer ' + d.closer + '/' + d.max.closer + '  ·  Grundlagen ' + d.grundlagen + '/' + d.max.grundlagen + (d.version > 1 ? '  ·  Neigung ' + d.neigung_setter + ' Setter / ' + d.neigung_closer + ' Closer  ·  Wunsch: ' + ({ setter: 'Setter', closer: 'Closer', beides: 'beides', offen: 'offen' }[d.wunsch] || '–') : '  ·  (alter Fragebogen)')),
        d.begruendung ? h('p', { class: 'small' }, d.begruendung) : '',
        h('p', { class: 'small muted' }, 'Abgegeben am ' + datum(d.abgegeben_am) + '. Aktuelle Rolle: ' + ({ setter: 'Setter', closer: 'Closer', beides: 'Setter und Closer', leiter: 'Vertriebsleiter' }[d.unterrolle] || d.unterrolle) + (d.bestaetigt_rolle ? ' (bestätigt)' : ' (noch nicht bestätigt)')),
        h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' }, [['setter', 'Als Setter bestätigen'], ['closer', 'Als Closer bestätigen'], ['beides', 'Als Setter und Closer bestätigen']].map(([r, t]) =>
          h('button', { class: r === d.vorschlag ? 'btn' : 'btn sec', onclick: () => aktion('bestaetigen', { rolle: r }) }, t)),
          h('button', { class: 'btn sec', onclick: () => { if (confirm('Fragebogen löschen, damit er noch einmal ausgefüllt werden kann?')) aktion('zuruecksetzen'); } }, 'Zurücksetzen')),
        h('details', { style: 'margin-top:10px' }, h('summary', {}, 'Einzelne Antworten ansehen'), (d.neigung || []).map(a => h('p', { class: 'small' }, h('b', {}, a.frage), h('br'), '➡ ' + a.gewaehlt + ' (Neigung: ' + ({ setter: 'Setter', closer: 'Closer' }[a.rolle]) + ')')), d.antworten.map(a => h('p', { class: 'small' }, h('b', {}, a.frage), h('br'), (a.punkte === 2 ? '✅ ' : a.punkte === 1 ? '🟡 ' : '⚠ ') + a.gewaehlt + ' (' + ({ setter: 'Setter', closer: 'Closer', grundlagen: 'Grundlagen' }[a.achse]) + ', ' + a.punkte + ' von 2)')))));
  };
  try { await laden(); } catch (x) { box.replaceChildren(h('h2', {}, 'Eignung und Einführung'), h('div', { class: 'msg err' }, x.message)); }
  return box;
}
