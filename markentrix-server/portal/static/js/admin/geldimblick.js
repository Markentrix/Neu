// Geld im Blick: was offen ist, was nachgefasst werden muss und was bald ausläuft. Nur Anzeige, nichts wird verändert.
import { h, api, datum } from '../common.js';
import { V, kopf, fmtEuro } from './kern.js';

const MONAT = (m) => { const [j, mo] = m.split('-'); return ['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'][parseInt(mo, 10) - 1] + ' ' + j; };

V.geldimblick = async () => {
  const d = await api('/api/admin/geld-im-blick'), f = d.forderungen, w = d.wartung;
  const karte = (titel, hinweis, inhalt, leer) => h('div', { class: 'card' }, h('h2', {}, titel), hinweis ? h('p', { class: 'small muted' }, hinweis) : '', inhalt.length ? h('ul', { class: 'prio' }, inhalt) : h('p', { class: 'muted' }, leer));
  const zeile = (link, titel, rechts, klein) => h('li', {}, h('div', { class: 'pt' }, h('b', {}, titel), klein ? h('span', { class: 'small muted' }, klein) : ''), rechts ? h('span', {}, rechts) : '', h('a', { class: 'btn sec small', href: link }, 'Öffnen'));
  const max = Math.max(1, ...w.geplant.map(x => x.netto_cent));
  return h('div', { class: 'stack' }, kopf('Geld im Blick'),
    h('div', { class: 'card' }, h('div', { class: 'grid3' },
      h('div', {}, h('div', { class: 'small muted' }, 'Offene Rechnungen (brutto)'), h('div', { style: 'font-size:26px;font-weight:700;line-height:1.2' }, fmtEuro(f.summe_cent)), h('div', { class: 'small muted' }, f.anzahl + ' Rechnung(en)')),
      h('div', {}, h('div', { class: 'small muted' }, 'Davon überfällig'), h('div', { style: 'font-size:26px;font-weight:700;line-height:1.2' }, fmtEuro(f.ueberfaellig_cent)), h('div', { class: 'small muted' }, f.ueberfaellig_anzahl + ' Rechnung(en)')),
      h('div', {}, h('div', { class: 'small muted' }, 'Wartung laufend pro Monat (netto)'), h('div', { style: 'font-size:26px;font-weight:700;line-height:1.2' }, fmtEuro(w.laufend_pro_monat_cent)), h('div', { class: 'small muted' }, w.plaene + ' aktive(r) Plan/Pläne')))),
    karte('Offene Rechnungen', 'Am längsten überfällige zuerst. Offener Rest nach Teilzahlungen.', f.liste.map(r => zeile('#beleg/' + r.id, r.firma + ' · ' + r.nummer, fmtEuro(r.offen_cent),
      r.tage_ueberfaellig ? r.tage_ueberfaellig + ' Tage überfällig' + (r.mahnstufe ? ' · Mahnstufe ' + r.mahnstufe : '') : 'fällig ' + (r.faellig_am ? datum(r.faellig_am) : '–'))), 'Keine offenen Rechnungen.'),
    karte('Anzahlung erhalten, Schlussrechnung fehlt', 'Das Angebot ist angenommen und teilweise abgerechnet, aber es gibt noch keine Schlussrechnung.', d.anzahlungen.map(a => zeile('#beleg/' + a.id, a.firma + ' · ' + a.nummer, fmtEuro(a.abgerechnet_cent) + ' netto berechnet',
      a.betreff + (a.letzte_am ? ' · letzte Rechnung ' + datum(a.letzte_am) : ''))), 'Nichts offen.'),
    karte('Angenommen, noch nicht abgerechnet', 'Angenommene Angebote ohne jede Rechnung (älter als 3 Tage). Hier ist vermutlich eine Anzahlung oder Rechnung fällig.', d.ohne_rechnung.map(a => zeile('#beleg/' + a.id, a.firma + ' · ' + a.nummer, fmtEuro(a.netto_cent) + ' netto',
      a.betreff + ' · Angebot vom ' + datum(a.datum))), 'Nichts offen.'),
    karte('Verträge, die in 90 Tagen enden', 'Wartungsverträge mit fester Laufzeit. „Verlängert sich“ heißt: läuft weiter, wenn nicht gekündigt wird.', d.vertraege.map(v => zeile('#kunde/' + v.kunden_id, v.firma + ' · ' + v.titel, datum(v.ende), v.verlaengerung ? 'verlängert sich automatisch' : 'endet, danach keine Abrechnung mehr')), 'Kein Vertrag läuft in den nächsten 90 Tagen aus.'),
    h('div', { class: 'card' }, h('h2', {}, 'Geplante Wartungsrechnungen (netto)'), h('p', { class: 'small muted' }, 'Nach den aktiven Plänen und ihren Abrechnungstagen. Pausierte Pläne sind nicht dabei.'),
      h('table', { class: 'tabelle' }, h('thead', {}, h('tr', {}, ['Monat', 'Betrag', ''].map(t => h('th', {}, t)))), h('tbody', {}, w.geplant.map(x => h('tr', {}, h('td', {}, MONAT(x.monat)), h('td', { class: 'zahl' }, fmtEuro(x.netto_cent)),
        h('td', {}, h('div', { style: 'height:8px;border-radius:4px;background:var(--cyan,#22b8e0);width:' + Math.round(100 * x.netto_cent / max) + '%;min-width:' + (x.netto_cent ? 4 : 0) + 'px', role: 'img', 'aria-label': fmtEuro(x.netto_cent) }))))))));
};
