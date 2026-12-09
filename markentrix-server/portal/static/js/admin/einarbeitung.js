// Auswertung der Einarbeitung: Zeit bis zu den Schritten, bis zum ersten Anruf, wer hängt.
import { h, api, melde } from '../common.js';
import { tabelle } from './kern.js';

export async function einarbeitungAuswertungKarte() {
  const d = await api('/api/admin/vertrieb/einarbeitung-auswertung');
  if (!d.anzahl) return h('div', { class: 'card' }, h('h2', {}, 'Einarbeitung: Auswertung'), h('p', { class: 'small muted' }, 'Noch keine Vertriebler.'));
  const es = await api('/api/admin/vertrieb/einarbeitung-einstellung').catch(() => null), sm = h('span', { 'aria-live': 'polite' });
  const haken = h('input', { type: 'checkbox', checked: !!(es && es.stillstand_aufgabe), style: 'width:auto', onchange: async () => { try { await api('/api/admin/vertrieb/einarbeitung-einstellung', { method: 'PUT', body: { stillstand_aufgabe: haken.checked } }); melde(sm, haken.checked ? 'Eingeschaltet.' : 'Ausgeschaltet.', 'ok'); } catch (x) { haken.checked = !haken.checked; melde(sm, x.message); } } });
  const schalter = es ? h('p', { style: 'margin-top:10px' }, h('label', { class: 'row small' }, haken, ' Aufgabe für mich anlegen, wenn ein Vertriebler mehr als ' + es.tage + ' Tage hängt (Standard aus; es geht keine Mail an den Vertriebler)'), ' ', sm) : '';
  const t = (x) => x === null || x === undefined ? '–' : x + ' Tage';
  return h('div', { class: 'card' }, h('h2', {}, 'Einarbeitung: Auswertung'), h('p', { class: 'small muted' }, d.hinweis),
    h('p', {}, h('b', {}, 'Bis zum ersten Anruf (Median): '), t(d.median_bis_anruf), ' · ', h('b', {}, 'Hängen: '), d.haengen.length ? d.haengen.map((p) => p.name + ' (bei „' + p.naechster + '“)').join(', ') : 'niemand (länger als ' + d.haengt_ab_tage + ' Tage ohne Fortschritt)'),
    tabelle([['Schritt', z => z.name], ['Erreicht', z => z.erreicht + ' von ' + d.anzahl + ' (' + z.quote + ' %)'], ['Median', z => t(z.median_tage)], ['Schnellster', z => t(z.schnellster)], ['Langsamster', z => t(z.langsamster)]], d.schritte),
    h('details', { style: 'margin-top:10px' }, h('summary', {}, 'Je Vertriebler'), tabelle([['Name', z => z.name], ['Seit', z => z.seit_tagen + ' Tagen'], ['Erledigt', z => z.erledigt + ' von ' + z.gesamt], ['Nächster Schritt', z => z.naechster || 'fertig'], ['Ohne Fortschritt', z => z.naechster ? t(z.ohne_fortschritt_tage) : '–'], ['Bis 1. Anruf', z => t(z.tage_bis_anruf)]], d.partner)),
    schalter);
}
