import { h, api, datum, euro, melde } from '../common.js';
import { BELEG_ST } from './belege.js';
import { tabelle } from './kern.js';

/** Alle Rechnungen eines Jahres: Umsatz je Monat, Liste, Export für die Steuerberatung (ZIP mit PDFs und Rechnungsliste). */
export async function rechnungenJahrKarte() {
  const huelle = h('div', { class: 'card' });
  const zeige = async (jahr, monat = 0) => {
    const d = await api('/api/admin/rechnungen-jahr' + (jahr ? '?jahr=' + jahr : ''));
    const s = d.summe;
    const kachel = (t, w, sub) => h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, t), h('b', {}, w), sub ? h('span', { class: 'small muted' }, sub) : '');
    const jahrWahl = h('select', { 'aria-label': 'Jahr', onchange: () => zeige(Number(jahrWahl.value), 0) }, d.jahre.map(j => h('option', { value: j, selected: j === d.jahr }, j)));
    const monatWahl = h('select', { 'aria-label': 'Monat für den Export' }, h('option', { value: 0 }, 'ganzes Jahr'), d.monate.map(m => h('option', { value: m.monat, selected: m.monat === monat }, m.name)));
    const zip = h('a', { class: 'btn', href: '#', target: '_blank', rel: 'noopener' }, 'Export für Steuerberater (ZIP)');
    const link = () => { zip.href = '/api/admin/belege-export.zip?jahr=' + d.jahr + (Number(monatWahl.value) ? '&monat=' + monatWahl.value : ''); };
    monatWahl.onchange = link; link();
    const datevLink = h('a', { class: 'btn sec', href: '#', target: '_blank', rel: 'noopener' }, 'DATEV-Buchungsstapel (CSV)');
    const datevHref = () => { datevLink.href = '/api/admin/datev-export.csv?jahr=' + d.jahr + (Number(monatWahl.value) ? '&monat=' + monatWahl.value : ''); };
    monatWahl.addEventListener('change', datevHref); datevHref();
    const mit = d.monate.filter(m => m.anzahl);
    huelle.replaceChildren(
      h('h2', {}, 'Rechnungen nach Jahr'),
      h('div', { class: 'row', style: 'align-items:center;gap:8px;flex-wrap:wrap' }, h('label', { class: 'small' }, 'Jahr '), jahrWahl, h('label', { class: 'small' }, ' Export für '), monatWahl, zip, datevLink),
      await datevEinstellungen(),
      h('p', { class: 'small muted' }, 'Das ZIP enthält den Ordner „Rechnungen ' + d.jahr + '“ mit allen Rechnungen als PDF (mit eingebetteter E-Rechnung) und eine Rechnungsliste als CSV. Stornorechnungen mindern den Umsatz.'),
      h('div', { class: 'grid3' }, kachel('Umsatz netto ' + d.jahr, euro(s.netto_cent), s.anzahl + ' Rechnungen'), kachel('Umsatzsteuer', euro(s.ust_cent), 'brutto ' + euro(s.brutto_cent)),
        kachel('Bezahlt / offen', euro(s.bezahlt_cent), euro(s.offen_cent) + ' noch offen')),
      mit.length ? h('div', { class: 'tablewrap' }, h('table', {}, h('thead', {}, h('tr', {}, ['Monat', 'Rechnungen', 'Netto', 'USt', 'Brutto'].map(t => h('th', {}, t)))),
        h('tbody', {}, mit.map(m => h('tr', {}, h('td', {}, m.name), h('td', {}, m.anzahl), h('td', {}, euro(m.netto_cent)), h('td', {}, euro(m.ust_cent)), h('td', {}, euro(m.brutto_cent))))))) : '',
      h('details', {}, h('summary', {}, 'Alle Rechnungen ' + d.jahr + ' (' + d.rechnungen.length + ')'),
        tabelle([['Nr.', z => h('a', { href: '#beleg/' + z.id }, z.nummer)], ['Datum', z => datum(z.datum)], ['Kunde', z => z.kunde], ['Brutto', z => euro(z.brutto_cent)],
          ['Status', z => h('span', { class: 'pill ' + (BELEG_ST[z.status] || '') }, z.storno ? 'Storno' : z.status)], ['Datei', z => h('span', { class: 'small muted' }, z.datei)]], d.rechnungen, 'Keine Rechnungen in diesem Jahr.')));
  };
  await zeige(0);
  return huelle;
}

async function datevEinstellungen() {
  const c = await api('/api/admin/datev-einstellungen').catch(() => null);
  if (!c) return '';
  const m = h('div'), f = {};
  const feld = (name, label, hilfe) => { f[name] = h('input', { value: c[name] || '', inputmode: 'numeric', style: 'width:110px', 'aria-label': label }); return h('label', { class: 'small', style: 'display:block;margin:4px 0' }, label, ' ', f[name], hilfe ? h('span', { class: 'muted' }, ' ' + hilfe) : ''); };
  const skr = h('select', { 'aria-label': 'Kontenrahmen' }, ['03', '04'].map(x => h('option', { value: x, selected: x === c.skr }, 'SKR ' + x)));
  skr.onchange = () => { const st = c.standard[skr.value]; for (const n of Object.keys(st)) if (!f[n].value) f[n].placeholder = st[n]; };
  const box = h('details', {}, h('summary', {}, 'DATEV-Einstellungen' + (c.berater && c.mandant ? '' : ' (zuerst ausfüllen)')),
    h('p', { class: 'small muted' }, 'Beraternummer und Mandantennummer bekommst du vom Steuerberater. Die Konten sind Vorschläge für den gewählten Kontenrahmen: bitte mit dem Steuerberater abstimmen und mit einem Probestück prüfen, bevor du den echten Export einspielst.'),
    h('label', { class: 'small' }, 'Kontenrahmen ', skr), feld('berater', 'Beraternummer'), feld('mandant', 'Mandantennummer'),
    feld('erloes', 'Erlöskonto 19 %', 'leer = ' + (c.standard[c.skr].erloes)), feld('erloes_7', 'Erlöskonto 7 %', 'leer = ' + c.standard[c.skr].erloes_7),
    feld('erloes_steuerfrei', 'Erlöskonto ohne USt (z. B. Kleinunternehmer)', c.standard[c.skr].erloes_steuerfrei ? 'leer = ' + c.standard[c.skr].erloes_steuerfrei : 'bei SKR 04 selbst eintragen'), feld('bank', 'Bankkonto', 'leer = ' + c.standard[c.skr].bank), feld('aufwand', 'Aufwandskonto für Ausgaben', 'leer = ' + c.standard[c.skr].aufwand), feld('kreditor', 'Konto für offene Lieferantenrechnungen', 'leer = ' + c.standard[c.skr].kreditor),
    h('p', {}, h('button', { class: 'btn small', onclick: async () => { try { await api('/api/admin/datev-einstellungen', { method: 'PUT', body: { skr: skr.value, ...Object.fromEntries(Object.entries(f).map(([n, el]) => [n, el.value.trim()])) } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } } }, 'Speichern')), m,
    h('p', { class: 'small muted' }, 'Kunden bekommen als Debitor 10000 plus die Zahl ihrer Kundennummer (MK-1001 wird 11001). Der Export enthält die Rechnungen und auf Wunsch die Zahlungseingänge des Zeitraums.'));
  return box;
}
