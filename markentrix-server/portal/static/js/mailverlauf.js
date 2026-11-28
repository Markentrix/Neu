import { h, api, zeit, melde } from './common.js';

const ART = { erinnerung: 'Erinnerung', mahnung: 'Mahnung', rechnung: 'Rechnung', angebot: 'Angebot', termin: 'Termin', zugang: 'Zugang', bericht: 'Bericht', vertrag: 'Vertrag', website: 'Website', freigabe: 'Freigabe', anfrage: 'Anfrage', ticket: 'Ticket', system: 'Sonstiges' };

/** Karte „Gesendete E-Mails“: Anzahl, Aufteilung nach Art (z. B. wie oft erinnert wurde) und die letzten Mails mit Zustellstatus. `url` liefert { mails, arten, gesamt, fehler }.
 * `admin` = true: Rückläufer (Bounce-Mail im Postfach) lassen sich pro Mail markieren; sie zählen dann als nicht zugestellt. */
export async function mailKarte(url, admin = false) {
  const d = await api(url).catch(() => null);
  if (!d) return '';
  const erinnerungen = d.arten.filter(a => ['erinnerung', 'mahnung'].includes(a.art)).reduce((s, a) => s + a.n, 0);
  const kopf = h('div', { class: 'row', style: 'align-items:center;gap:8px;flex-wrap:wrap' }, h('h2', { class: 'grow', style: 'margin:0' }, 'Gesendete E-Mails (' + d.gesamt + ')'),
    erinnerungen ? h('span', { class: 'pill warn' }, erinnerungen + ' Erinnerung' + (erinnerungen === 1 ? '' : 'en') + '/Mahnung' + (erinnerungen === 1 ? '' : 'en')) : '',
    d.fehler ? h('span', { class: 'pill bad' }, d.fehler + ' nicht zugestellt') : '', d.zurueck ? h('span', { class: 'pill bad' }, d.zurueck + ' Rückläufer') : '',
    d.uebersprungen ? h('span', { class: 'pill', title: 'Wegen der Obergrenze für Erinnerungen nicht gesendet' }, d.uebersprungen + ' zurückgehalten') : '');
  if (!d.gesamt) return h('div', { class: 'card' }, kopf, h('p', { class: 'small muted' }, 'Bisher wurde keine E-Mail über das Portal verschickt.'));
  const zusammen = h('p', { class: 'small muted' }, d.arten.map(a => (ART[a.art] || a.art) + ' ' + a.n + (a.fehler ? ' (' + a.fehler + ' fehlgeschlagen)' : '')).join(' · ') + ' · zuletzt ' + zeit(d.mails[0].zeit));
  const tab = h('table', {}, h('thead', {}, h('tr', {}, ['Datum', 'Art', 'Betreff', 'Status'].map(t => h('th', {}, t)))),
    h('tbody', {}, d.mails.map(x => h('tr', {}, h('td', {}, zeit(x.zeit)), h('td', {}, ART[x.art] || x.art), h('td', {}, x.betreff || '', h('div', { class: 'small muted' }, x.an || '')),
      h('td', {}, x.uebersprungen ? h('span', { class: 'pill', title: x.fehler || '' }, 'zurückgehalten') : x.ok ? (x.zurueck ? h('span', { class: 'pill bad', title: 'Rückläufer seit ' + zeit(x.zurueck_am) }, 'Rückläufer') : h('span', { class: 'pill ok' }, 'gesendet')) : h('span', { class: 'pill bad', title: x.fehler || '' }, 'fehlgeschlagen'),
        admin && x.ok && !x.uebersprungen ? h('button', { class: 'btn sec small', style: 'margin-left:6px', onclick: async (e) => { try { await api(url.replace(/\/mails$/, '/mails/' + x.id + '/zurueck'), { method: 'POST', body: { zurueck: !x.zurueck } }); e.target.replaceWith(h('span', { class: 'small muted' }, 'gespeichert, Seite neu laden')); } catch (z) { melde(e.target.parentNode, z.message); } } }, x.zurueck ? 'doch zugestellt' : 'Rückläufer') : '')))));
  return h('div', { class: 'card' }, kopf, zusammen, h('details', {}, h('summary', {}, 'Alle anzeigen'), h('div', { class: 'tablewrap' }, tab)));
}
