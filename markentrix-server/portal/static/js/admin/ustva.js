import { h, api, euro, melde } from '../common.js';

/** Umsatzsteuer-Voranmeldung als Auswertung (Vorbereitung für den Steuerberater, keine Meldung ans Finanzamt). */
export function ustvaKarte() {
  const box = h('div', { class: 'card' }), jetzt = new Date(), m = h('div');
  const jahr = h('input', { type: 'number', min: 2000, max: 2100, value: jetzt.getFullYear(), style: 'width:90px', 'aria-label': 'Jahr' });
  const art = h('select', { 'aria-label': 'Zeitraum' }, h('option', { value: 'quartal' }, 'Quartal'), h('option', { value: 'monat' }, 'Monat'));
  const nr = h('input', { type: 'number', min: 1, max: 12, value: Math.floor(jetzt.getMonth() / 3) + 1, style: 'width:70px', 'aria-label': 'Nummer des Quartals oder Monats' });
  const ist = h('input', { type: 'checkbox', style: 'width:auto', id: 'ustist' });
  const erg = h('div', { 'aria-live': 'polite' });
  const zeile = (t, a, b, c) => h('tr', {}, h('td', {}, t), h('td', {}, a), h('td', {}, b), h('td', {}, c));
  const rechnen = async () => {
    try {
      const d = await api('/api/admin/ustva?jahr=' + jahr.value + '&art=' + art.value + '&nr=' + nr.value + '&ist=' + ist.checked);
      const kz = (k, x) => x ? zeile('Kz ' + k + ': Umsätze ' + (k === '81' ? '19 %' : '7 %'), x.anzahl + ' Rechnungen', euro(x.netto), euro(x.ust)) : '';
      erg.replaceChildren(h('div', { class: 'tablewrap' }, h('table', {}, h('thead', {}, h('tr', {}, ['Position', 'Anzahl', 'Netto', 'Steuer'].map(t => h('th', {}, t)))),
        h('tbody', {}, kz('81', d.kz81), kz('86', d.kz86), d.steuerfrei.map(x => zeile('Steuerfrei / ohne USt', x.anzahl + ' Rechnungen', euro(x.netto), '–')), d.sonstige.map(x => zeile('Andere Steuersätze (' + x.satz + ' %)', x.anzahl, euro(x.netto), euro(x.ust))),
          d.vorsteuer.map(x => zeile('Vorsteuer aus Ausgaben (' + x.satz + ' %), Kz 66', x.anzahl + ' Belege', euro(x.netto), euro(x.ust))),
          h('tr', {}, h('th', {}, d.zahllast_cent >= 0 ? 'Zahllast' : 'Erstattung'), h('th', {}, ''), h('th', {}, ''), h('th', {}, euro(Math.abs(d.zahllast_cent))))))),
        d.hinweise.map(x => h('p', { class: 'small' }, '• ' + x)), h('p', { class: 'small muted' }, d.vorbehalt));
    } catch (x) { melde(m, x.message); }
  };
  box.append(h('h2', {}, 'Umsatzsteuer-Voranmeldung (Auswertung)'),
    h('div', { class: 'row', style: 'gap:8px;align-items:center;flex-wrap:wrap' }, jahr, art, nr, h('label', { class: 'row small', style: 'gap:4px;align-items:center', for: 'ustist' }, ist, 'nach Zahlungseingang (Ist-Versteuerung)'), h('button', { class: 'btn small', type: 'button', onclick: rechnen }, 'Berechnen')), m, erg);
  return box;
}
