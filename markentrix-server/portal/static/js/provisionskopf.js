// Kopf der Provisionsseite: die drei Summen auf einen Blick (Dieser Monat, Noch offen, Ausgezahlt dieses Jahr).
import { h, euro } from './common.js';

/** @param {{monat: string, status: string, betrag_cent: number}[]} posten */
export function provisionsKopf(posten) {
  const jetzt = new Date(), monat = jetzt.getFullYear() + '-' + String(jetzt.getMonth() + 1).padStart(2, '0'), jahr = String(jetzt.getFullYear());
  const summe = (f) => posten.filter(z => z.status !== 'storniert' && f(z)).reduce((a, z) => a + z.betrag_cent, 0);
  const kachel = (titel, cent, hinweis) => h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, titel), h('b', {}, euro(cent)), h('span', { class: 'small muted' }, hinweis));
  return h('div', { class: 'grid3' },
    kachel('Dieser Monat', summe(z => String(z.monat).slice(0, 7) === monat), 'berechnet für ' + monat.slice(5) + '/' + jahr),
    kachel('Noch nicht ausgezahlt', summe(z => z.status === 'berechnet' || z.status === 'freigegeben'), 'davon berechnet: ' + euro(summe(z => z.status === 'berechnet')) + ', freigegeben: ' + euro(summe(z => z.status === 'freigegeben'))),
    kachel('Ausgezahlt dieses Jahr', summe(z => z.status === 'ausgezahlt' && String(z.monat).slice(0, 4) === jahr), 'bereits überwiesen'));
}
