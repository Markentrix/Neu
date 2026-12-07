import { h, api, euro, melde } from '../common.js';
import { V, kopf } from './kern.js';

const vormonat = () => { const d = new Date(); d.setDate(1); d.setMonth(d.getMonth() - 1); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0'); };

/** Monatsabschluss für Provisionen in 4 Schritten. Das Portal überweist nichts. */
V.monatsabschluss = async (arg) => {
  const monat = /^\d{4}-\d{2}$/.test(arg || '') ? arg : vormonat();
  const d = await api('/api/admin/vertrieb/abschluss?monat=' + monat), m = h('div');
  const ausnahmen = new Set();
  const neu = () => { location.hash = '#monatsabschluss/' + monat + '?' + Date.now(); };
  const schritt = (nr, titel, ...inhalt) => h('div', { class: 'card' }, h('h2', {}, h('span', { class: 'badge', style: 'margin-right:8px' }, nr), titel), ...inhalt);
  const wahl = h('input', { type: 'month', value: monat, 'aria-label': 'Monat', onchange: (e) => { if (e.target.value) location.hash = '#monatsabschluss/' + e.target.value; } });
  if (!d.partner.length) return h('div', { class: 'stack' }, kopf('Monatsabschluss'), h('div', { class: 'card' }, h('p', {}, 'Monat ', wahl), h('p', { class: 'muted' }, 'Für diesen Monat gibt es noch keine Provisionen. Zuerst unter Vertrieb → „Provisionen berechnen“ erzeugen.'), h('p', {}, h('a', { class: 'btn sec', href: '#vertrieb' }, 'Zum Vertrieb'))));
  const zeile = (p) => h('tr', {}, h('td', {}, h('a', { href: '#partner/' + p.id }, p.name)), h('td', { class: 'zahl' }, euro(p.summe_cent)), h('td', {}, p.anzahl),
    h('td', {}, p.ausgezahlt_cent && p.ausgezahlt_cent === p.summe_cent ? 'ausgezahlt' : p.freigegeben_cent ? 'freigegeben' : 'berechnet'));
  const auff = d.partner.filter(p => p.hinweise.length);
  const freigeben = h('input', { type: 'checkbox', id: 'ma-ok' }), ueberwiesen = h('input', { type: 'checkbox', id: 'ma-ue' });
  return h('div', { class: 'stack' }, kopf('Monatsabschluss'),
    h('div', { class: 'card' }, h('p', {}, h('label', {}, 'Monat ', wahl)), h('p', { class: 'small muted' }, 'Vier Schritte. Das Portal überweist nichts: Die Auszahlung machst du selbst, hier hältst du nur fest, was geprüft und freigegeben ist.'), m),
    schritt(1, 'Vorschau prüfen', h('p', {}, h('b', {}, euro(d.summe_cent)), ' für ', d.partner.length, d.partner.length === 1 ? ' Vertriebler' : ' Vertriebler', ' (berechnet ', euro(d.berechnet_cent), ', freigegeben ', euro(d.freigegeben_cent), ', ausgezahlt ', euro(d.ausgezahlt_cent), ').'),
      h('table', { class: 'tabelle' }, h('thead', {}, h('tr', {}, ['Vertriebler', 'Summe', 'Positionen', 'Stand'].map(t => h('th', {}, t)))), h('tbody', {}, d.partner.map(zeile)))),
    schritt(2, 'Auffälliges prüfen', auff.length ? h('div', {}, h('p', { class: 'small muted' }, 'Hier lohnt ein zweiter Blick. Wer angehakt ist, wird in Schritt 3 noch nicht freigegeben.'),
      h('ul', { class: 'prio' }, auff.map(p => h('li', {}, h('input', { type: 'checkbox', 'aria-label': p.name + ' noch nicht freigeben', onchange: (e) => e.target.checked ? ausnahmen.add(p.id) : ausnahmen.delete(p.id) }),
        h('div', { class: 'pt' }, h('b', {}, p.name + ' · ' + euro(p.summe_cent)), h('span', { class: 'small muted' }, p.hinweise.join(' · '))), h('a', { class: 'btn sec small', href: '#partner/' + p.id }, 'Öffnen')))))
      : h('p', {}, h('span', { class: 'pill ok' }, '✓ Nichts Auffälliges'))),
    schritt(3, 'Freigeben', d.berechnet_cent || d.partner.some(p => p.berechnet_cent) ? h('div', {}, h('p', { class: 'small muted' }, 'Setzt alle berechneten Provisionen dieses Monats auf „freigegeben“ (außer den angehakten).'),
      h('p', {}, h('label', {}, freigeben, ' Ich habe die Vorschau geprüft.')),
      h('p', {}, h('button', { class: 'btn', onclick: async (e) => { if (!freigeben.checked) return melde(m, 'Bitte zuerst bestätigen, dass du geprüft hast.');
        e.target.disabled = true; try { const r = await api('/api/admin/vertrieb/abschluss/freigeben', { method: 'POST', body: { monat, ausnahmen: [...ausnahmen], bestaetigt: true } }); melde(m, r.freigegeben + ' Provisionen freigegeben.', 'ok'); setTimeout(neu, 800); } catch (x) { e.target.disabled = false; melde(m, x.message); } } }, 'Alles freigeben')))
      : h('p', {}, h('span', { class: 'pill ok' }, '✓ Nichts mehr freizugeben'))),
    schritt(4, 'Auszahlungsliste', h('p', { class: 'small muted' }, 'Liste der freigegebenen Beträge für deine Überweisung oder den Steuerberater (Excel-tauglich, Semikolon). Enthält keine Kontonummern.'),
      h('p', { class: 'row' }, h('a', { class: 'btn', href: '/api/admin/vertrieb/abschluss/auszahlungsliste.csv?monat=' + monat }, 'Als CSV herunterladen'), h('button', { class: 'btn sec', onclick: () => window.print() }, 'Drucken / als PDF speichern')),
      d.freigegeben_cent ? h('div', {}, h('p', {}, h('label', {}, ueberwiesen, ' Ich habe die freigegebenen Beträge selbst überwiesen.')),
        h('p', {}, h('button', { class: 'btn sec', onclick: async (e) => { if (!ueberwiesen.checked) return melde(m, 'Bitte bestätigen, dass du überwiesen hast.');
          e.target.disabled = true; try { const r = await api('/api/admin/vertrieb/abschluss/ausgezahlt', { method: 'POST', body: { monat, bestaetigt: true } }); melde(m, r.ausgezahlt + ' Provisionen als ausgezahlt vermerkt.', 'ok'); setTimeout(neu, 800); } catch (x) { e.target.disabled = false; melde(m, x.message); } } }, 'Als ausgezahlt vermerken')))
        : ''));
};
