import { h, api, datum, euro, melde, dialog } from '../common.js';
import { bildVorbereiten } from '../bildlesen.js';
import { tabelle } from './kern.js';

const KAT = { software: 'Software', hosting: 'Hosting/Server', werbung: 'Werbung', material: 'Material', fahrzeug: 'Fahrzeug', buero: 'Büro', beratung: 'Beratung', telefon: 'Telefon/Internet', sonstiges: 'Sonstiges' };
const MB5 = 5 * 1024 * 1024;

/** Datei (Foto, Screenshot oder PDF) als { typ, daten } vorbereiten: Bilder werden verkleinert, PDFs bis 5 MB direkt übernommen. */
async function dateiVorbereiten(datei) {
  if (datei.type === 'application/pdf') {
    if (datei.size > MB5) throw new Error('Das PDF ist größer als 5 MB.');
    const buf = new Uint8Array(await datei.arrayBuffer()); let s = '';
    for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000));
    return { typ: 'application/pdf', daten: btoa(s) };
  }
  if (/\.xml$/i.test(datei.name) || /xml/.test(datei.type)) {
    if (datei.size > 2000000) throw new Error('Die XML-Datei ist größer als 2 MB.');
    const buf = new Uint8Array(await datei.arrayBuffer()); let s = '';
    for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000));
    return { typ: 'application/xml', daten: btoa(s) };
  }
  if (!/^image\//.test(datei.type)) throw new Error('Bitte ein Foto, einen Screenshot, ein PDF oder eine E-Rechnung (XML) wählen.');
  return { typ: 'image/jpeg', daten: await bildVorbereiten(datei) };
}

function belegDialog(nachSpeichern) {
  const m = h('div'), f = h('form', { class: 'stack' });
  let datei = null;
  const feld = (name, label, attrs = {}) => h('label', { class: 'small' }, label, h('input', { name, ...attrs }));
  const kat = h('select', { name: 'kategorie', 'aria-label': 'Kategorie' }, Object.entries(KAT).map(([k, v]) => h('option', { value: k }, v)));
  const satz = h('select', { name: 'ust_satz', 'aria-label': 'Steuersatz' }, ['19', '7', '0'].map(x => h('option', { value: x }, x + ' %')));
  const wahl = /** @type {HTMLInputElement} */ (h('input', { type: 'file', accept: 'image/*,application/pdf,.xml,text/xml,application/xml', 'aria-label': 'Beleg wählen' }));
  wahl.onchange = async () => {
    const d = wahl.files && wahl.files[0]; if (!d) return;
    melde(m, 'Der Beleg wird gelesen …', 'info');
    try {
      datei = await dateiVorbereiten(d);
      const r = await api('/api/admin/ausgaben/lesen', { method: 'POST', body: datei });
      const e = r.felder, set = (n, w) => { const el = /** @type {HTMLInputElement|null} */ (f.elements.namedItem(n)); if (el && w) el.value = w; };
      set('lieferant', e.lieferant); set('datum', e.datum); set('belegnummer', e.belegnummer); set('bezeichnung', e.bezeichnung); set('brutto', e.brutto); set('kategorie', e.kategorie);
      if (['0', '7', '19'].includes(e.ust_satz)) set('ust_satz', e.ust_satz);
      m.replaceChildren(h('div', { class: 'msg ok' }, r.info), r.hinweis ? h('div', { class: 'msg info' }, 'Achtung: ' + r.hinweis) : '');
    } catch (x) { m.replaceChildren(h('div', { class: 'msg err' }, x.message + ' Du kannst die Angaben auch von Hand eintragen, die Datei wird trotzdem mit gespeichert.')); }
  };
  f.append(h('label', { class: 'small' }, 'Beleg (Foto, Screenshot, PDF oder E-Rechnung als XML) – wird automatisch gelesen. E-Rechnungen werden exakt ausgelesen.', wahl),
    feld('lieferant', 'Lieferant', { required: true, maxlength: 200 }), feld('datum', 'Rechnungsdatum', { type: 'date', required: true }), feld('belegnummer', 'Belegnummer', { maxlength: 60 }),
    feld('bezeichnung', 'Wofür?', { maxlength: 200 }), feld('brutto', 'Bruttobetrag in Euro', { required: true, inputmode: 'decimal' }),
    h('label', { class: 'small' }, 'Steuersatz', satz), h('label', { class: 'small' }, 'Kategorie', kat), feld('bezahlt_am', 'Bezahlt am (leer = noch offen)', { type: 'date' }),
    h('button', { class: 'btn', type: 'submit' }, 'Speichern'));
  f.onsubmit = async (e) => {
    e.preventDefault();
    const v = Object.fromEntries(new FormData(f).entries());
    const cent = Math.round(parseFloat(String(v.brutto).replace(',', '.')) * 100);
    if (!(cent >= 0)) { melde(m, 'Bitte einen gültigen Betrag eintragen.'); return; }
    try {
      await api('/api/admin/ausgaben', { method: 'POST', body: { datum: v.datum, lieferant: v.lieferant, bezeichnung: v.bezeichnung, kategorie: v.kategorie, belegnummer: v.belegnummer, brutto_cent: cent, ust_satz: Number(v.ust_satz), bezahlt_am: v.bezahlt_am || null, datei } });
      dlg.zu(); nachSpeichern();
    } catch (x) { melde(m, x.message); }
  };
  const dlg = dialog('Ausgabe erfassen', h('div', { class: 'stack' }, m, f));
}

/** Ausgaben und Eingangsbelege eines Jahres, Monatsergebnis (Einnahmen gegen Ausgaben) und Erfassung per Beleg-Foto. */
export async function ausgabenKarte() {
  const huelle = h('div', { class: 'card' });
  const zeige = async (jahr) => {
    const [a, e] = await Promise.all([api('/api/admin/ausgaben' + (jahr ? '?jahr=' + jahr : '')), api('/api/admin/ausgaben-ergebnis' + (jahr ? '?jahr=' + jahr : ''))]);
    const jahrWahl = h('select', { 'aria-label': 'Jahr', onchange: () => zeige(Number(jahrWahl.value)) }, [a.jahr + 1, a.jahr, a.jahr - 1, a.jahr - 2].map(j => h('option', { value: j, selected: j === a.jahr }, j)));
    const mit = e.monate.filter(x => x.einnahmen_cent || x.ausgaben_cent);
    huelle.replaceChildren(h('div', { class: 'row', style: 'align-items:center;gap:8px;flex-wrap:wrap' }, h('h2', { class: 'grow', style: 'margin:0' }, 'Ausgaben und Ergebnis'), jahrWahl, h('button', { class: 'btn', onclick: () => belegDialog(() => zeige(a.jahr)) }, 'Ausgabe erfassen')),
      h('p', { class: 'small muted' }, 'Eingangsrechnungen mit Beleg erfassen (Foto oder PDF, die Angaben werden vorgeschlagen). Sie gehen in den DATEV-Export. Das Ergebnis ist netto: Einnahmen aus Rechnungen minus Ausgaben, eine Übersicht und keine Steuerberechnung.'),
      h('div', { class: 'grid3' }, [['Einnahmen netto', e.summe.einnahmen_cent], ['Ausgaben netto', e.summe.ausgaben_cent], ['Ergebnis', e.summe.ergebnis_cent]].map(([t, w]) => h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, t), h('b', {}, euro(w))))),
      mit.length ? h('div', { class: 'tablewrap' }, h('table', {}, h('thead', {}, h('tr', {}, ['Monat', 'Einnahmen', 'Ausgaben', 'Ergebnis'].map(t => h('th', {}, t)))),
        h('tbody', {}, mit.map(x => h('tr', {}, h('td', {}, x.name), h('td', {}, euro(x.einnahmen_cent)), h('td', {}, euro(x.ausgaben_cent)), h('td', {}, euro(x.ergebnis_cent))))))) : '',
      e.kategorien.length ? h('p', { class: 'small muted' }, 'Nach Kategorie: ' + e.kategorien.map(k => (KAT[k.kategorie] || k.kategorie) + ' ' + euro(k.netto_cent)).join(' · ')) : '',
      h('details', {}, h('summary', {}, 'Alle Ausgaben ' + a.jahr + ' (' + a.ausgaben.length + ')'),
        tabelle([['Datum', z => datum(z.datum)], ['Lieferant', z => z.lieferant + (z.bezeichnung ? ' – ' + z.bezeichnung : '')], ['Kategorie', z => KAT[z.kategorie] || z.kategorie], ['Brutto', z => euro(z.brutto_cent)], ['Status', z => z.bezahlt_am ? 'bezahlt ' + datum(z.bezahlt_am) : 'offen'],
          ['Beleg', z => z.hat_datei ? h('a', { href: '/api/admin/ausgaben/' + z.id + '/datei', target: '_blank', rel: 'noopener' }, 'öffnen') : ''],
          ['', z => h('button', { class: 'btn sec small', onclick: async () => { if (!confirm('Diese Ausgabe samt Beleg löschen?')) return; try { await api('/api/admin/ausgaben/' + z.id, { method: 'DELETE' }); zeige(a.jahr); } catch (x) { alert(x.message); } } }, 'Löschen')]], a.ausgaben, 'Noch keine Ausgaben erfasst.')));
  };
  await zeige(0);
  return huelle;
}
