// Kundenportal: Zahlungsstand einer Rechnung mit Bankverbindung zum Kopieren und die E-Rechnung (ZUGFeRD) als Download.
import { h, api, datum, dialog, euro, toast } from '../common.js';

export async function zahlenDialog(z) {
  const inhalt = h('div', {}, h('p', { class: 'small muted' }, 'Lade …')); dialog('Rechnung ' + z.nummer, inhalt, true);
  try {
    const d = await api('/api/kunde/belege/' + z.id + '/zahlung');
    const kopie = (wert, name) => h('button', { type: 'button', class: 'btn sec small', 'aria-label': name + ' kopieren', onclick: async () => { try { await navigator.clipboard.writeText(wert); toast(name + ' kopiert', 'ok'); } catch { toast('Bitte von Hand markieren und kopieren.'); } } }, 'Kopieren');
    const zeile = (k, v, c) => h('div', { class: 'row' }, h('span', { class: 'muted small', style: 'min-width:120px' }, k), h('b', { class: 'grow' }, v), c || '');
    inhalt.replaceChildren(
      h('p', {}, 'Rechnungsbetrag ', h('b', {}, euro(d.brutto_cent)), d.bezahlt_cent ? [' · bisher gezahlt ', h('b', {}, euro(d.bezahlt_cent))] : '', ' · ', d.offen_cent ? ['noch offen ', h('b', {}, euro(d.offen_cent))] : h('b', {}, 'vollständig bezahlt')),
      d.faellig_am && d.offen_cent ? h('p', { class: 'small muted' }, 'Zahlbar bis ' + datum(d.faellig_am)) : '',
      d.zahlungen.length ? h('ul', {}, d.zahlungen.map(p => h('li', {}, datum(p.datum) + ': ' + euro(p.betrag_cent) + ' erhalten'))) : '',
      d.offen_cent && d.iban ? h('div', { class: 'stack' }, h('h3', {}, 'Überweisung'), zeile('Empfänger', d.empfaenger || ''), zeile('IBAN', d.iban, kopie(d.iban, 'IBAN')), d.bic ? zeile('BIC', d.bic) : '',
        zeile('Betrag', euro(d.offen_cent)), zeile('Verwendungszweck', d.verwendungszweck, kopie(d.verwendungszweck, 'Verwendungszweck'))) : '',
      h('p', { class: 'small muted', style: 'margin-top:12px' }, 'Die PDF-Rechnung enthält die E-Rechnung (ZUGFeRD) bereits eingebettet. Für Ihre Buchhaltungssoftware gibt es sie auch als reine XML-Datei.'),
      h('p', {}, h('a', { class: 'btn sec small', href: '/api/kunde/belege/' + z.id + '/pdf' }, 'PDF (mit E-Rechnung)'), ' ', h('a', { class: 'btn sec small', href: '/api/kunde/belege/' + z.id + '/xml' }, 'E-Rechnung (XML)')));
  } catch (x) { inhalt.replaceChildren(h('div', { class: 'msg err' }, x.message)); }
}
