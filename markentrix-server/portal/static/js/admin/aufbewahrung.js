// Aufbewahrungsfristen, Prüfung der Belegnummern und Verfahrensdokumentation (Entwurf) für den Steuerberater.
import { h, api, datum } from '../common.js';
import { V, kopf, tabelle } from './kern.js';

V.aufbewahrung = async () => {
  const d = await api('/api/admin/aufbewahrung');
  const nummern = (art, titel) => {
    const b = d.belege[art];
    return h('div', {}, h('h3', {}, titel + ' (' + b.anzahl + ')'), b.jahre.length ? tabelle([['Jahr', z => String(z.jahr)], ['Anzahl', z => String(z.anzahl)], ['Höchste Nummer', z => String(z.hoechste)],
      ['Prüfung', z => h('span', { class: 'pill ' + (z.ok ? 'ok' : 'bad') }, z.ok ? 'lückenlos' : (z.fehlen.length ? 'Lücken: ' + z.fehlen.join(', ') : '') + (z.doppelt.length ? ' doppelt: ' + z.doppelt.join(', ') : ''))]], b.jahre) : h('p', { class: 'muted' }, 'Noch keine ausgestellten Belege.'),
      b.unlesbar.length ? h('p', { class: 'small muted' }, 'Nummern in anderem Format (nicht geprüft): ' + b.unlesbar.join(', ')) : '');
  };
  return h('div', { class: 'stack' }, kopf('Aufbewahrung und Verfahrensdokumentation', h('a', { class: 'btn', href: '/api/admin/aufbewahrung/verfahrensdokumentation.pdf', target: '_blank', rel: 'noopener' }, 'Verfahrensdokumentation als PDF (Entwurf)')),
    h('div', { class: 'card' }, h('h2', {}, 'Aufbewahrungsfristen'), h('p', { class: 'small muted' }, d.hinweis),
      tabelle([['Belegart', z => h('div', {}, h('b', {}, z.art), h('div', { class: 'small muted' }, z.beispiele))], ['Frist', z => z.jahre + ' Jahre'], ['Grundlage', z => z.grundlage], ['Im Portal', z => z.im_portal ? 'ja' : 'nein']], d.aufbewahrung),
      h('p', {}, d.aelteste_rechnung ? 'Älteste Rechnung vom ' + datum(d.aelteste_rechnung) + ', aufzubewahren bis ' + datum(d.aelteste_rechnung_bis) + '. ' : 'Noch keine Rechnung ausgestellt. ',
        d.rechnungen_frist_abgelaufen ? d.rechnungen_frist_abgelaufen + ' Rechnung(en) liegen jenseits der 8-Jahres-Frist; vor einer Löschung Steuerberater fragen.' : '')),
    h('div', { class: 'card' }, h('h2', {}, 'Prüfung der Belegnummern'), h('p', { class: 'small muted' }, 'Das Portal vergibt Nummern fortlaufend je Belegart und Jahr. Diese Prüfung zeigt, ob in den vorhandenen Belegen eine Nummer fehlt oder doppelt ist.'),
      nummern('rechnung', 'Rechnungen'), nummern('angebot', 'Angebote')),
    h('div', { class: 'card' }, h('h2', {}, 'Ausgabenbelege'), h('p', {}, d.ausgaben + ' erfasste Ausgaben' + (d.aelteste_ausgabe ? ', die älteste vom ' + datum(d.aelteste_ausgabe) + '.' : '.'))));
};
