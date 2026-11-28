import { h, api, datum, euro, melde, dialog } from '../common.js';
import { tabelle } from './kern.js';

const ART = { beratung: 'Beratung', einrichtung: 'Einrichtung', support: 'Support', website: 'Website', marketing: 'Marketing', verwaltung: 'Verwaltung', sonstiges: 'Sonstiges' };
const std = (m) => (m / 60).toLocaleString('de-DE', { maximumFractionDigits: 1 }) + ' Std.';

function zeitDialog(kid, danach) {
  const m = h('div'), f = h('form', { class: 'stack' });
  let start = 0, takt = 0;
  const min = /** @type {HTMLInputElement} */ (h('input', { name: 'minuten', type: 'number', min: 1, max: 1440, required: true, inputmode: 'numeric' }));
  const uhr = h('button', { class: 'btn sec small', type: 'button' }, '⏱ Stoppuhr starten');
  uhr.onclick = () => {
    if (!start) { start = Date.now(); uhr.textContent = '⏹ Stoppen (läuft)'; takt = window.setInterval(() => { uhr.textContent = '⏹ Stoppen: ' + Math.floor((Date.now() - start) / 60000) + ' Min.'; }, 1000); }
    else { clearInterval(takt); min.value = String(Math.max(1, Math.round((Date.now() - start) / 60000))); start = 0; uhr.textContent = '⏱ Stoppuhr starten'; }
  };
  const art = h('select', { name: 'art', 'aria-label': 'Art' }, Object.entries(ART).map(([k, v]) => h('option', { value: k }, v)));
  f.append(h('label', { class: 'small' }, 'Datum', h('input', { name: 'datum', type: 'date', required: true, value: new Date().toISOString().slice(0, 10) })),
    h('label', { class: 'small' }, 'Minuten', min), uhr, h('label', { class: 'small' }, 'Art', art), h('label', { class: 'small' }, 'Was wurde gemacht?', h('input', { name: 'taetigkeit', maxlength: 300 })), h('button', { class: 'btn', type: 'submit' }, 'Speichern'));
  f.onsubmit = async (e) => {
    e.preventDefault(); clearInterval(takt);
    const v = Object.fromEntries(new FormData(f).entries());
    try { await api('/api/admin/kunden/' + kid + '/zeit', { method: 'POST', body: { datum: v.datum, minuten: Number(v.minuten), taetigkeit: v.taetigkeit, art: v.art } }); dlg.zu(); danach(); } catch (x) { melde(m, x.message); }
  };
  const dlg = dialog('Arbeitszeit erfassen', h('div', { class: 'stack' }, m, f));
}

/** Zeit und Rentabilität beim Kunden: Einnahmen, Ausgaben, KI-Kosten, Arbeitszeit der letzten 12 Monate. */
export async function zeitKarte(kid) {
  const box = h('div', { class: 'card' });
  const zeige = async () => {
    const [z, r] = await Promise.all([api('/api/admin/kunden/' + kid + '/zeit'), api('/api/admin/kunden/' + kid + '/rentabilitaet')]);
    const k = r.kunde;
    box.replaceChildren(h('div', { class: 'row', style: 'align-items:center;gap:8px;flex-wrap:wrap' }, h('h2', { class: 'grow', style: 'margin:0' }, 'Zeit und Rentabilität'), h('button', { class: 'btn small', onclick: () => zeitDialog(kid, zeige) }, 'Zeit erfassen')),
      k ? h('div', { class: 'grid3' }, [['Einnahmen netto (12 Mon.)', euro(k.einnahmen_cent)], ['Ausgaben und KI-Kosten', euro(k.ausgaben_cent + k.ki_cent)], ['Arbeitszeit', std(k.minuten)],
        ['Deckungsbeitrag', euro(k.deckung_cent)], ['Ertrag pro Stunde', k.ertrag_pro_stunde_cent === null ? 'noch zu wenig Zeit erfasst' : euro(k.ertrag_pro_stunde_cent)], ['Ergebnis nach Zeitkosten', k.ergebnis_cent === null ? 'Stundensatz fehlt' : euro(k.ergebnis_cent)]]
        .map(([t, w]) => h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, t), h('b', {}, w)))) : '',
      h('p', { class: 'small muted' }, 'Deckungsbeitrag = Einnahmen minus Ausgaben für diesen Kunden minus KI-Kosten. Die Zeitkosten rechnen mit dem Stundensatz aus den Einstellungen (Rechnungen). Nur für dich sichtbar.'),
      z.arten.length ? h('p', { class: 'small muted' }, 'Zeit nach Art: ' + z.arten.map(a => (ART[a.art] || a.art) + ' ' + std(a.m)).join(' · ')) : '',
      h('details', {}, h('summary', {}, 'Erfasste Zeiten (' + z.eintraege.length + ')'), tabelle([['Datum', e => datum(e.datum)], ['Dauer', e => e.minuten + ' Min.'], ['Art', e => ART[e.art] || e.art], ['Tätigkeit', e => e.taetigkeit || ''], ['von', e => e.von || ''],
        ['', e => h('button', { class: 'btn sec small', onclick: async () => { if (!confirm('Eintrag löschen?')) return; try { await api('/api/admin/zeit/' + e.id, { method: 'DELETE' }); zeige(); } catch (x) { alert(x.message); } } }, 'Löschen')]], z.eintraege, 'Noch keine Zeit erfasst.')));
  };
  await zeige();
  return box;
}

/** Rentabilität aller Kunden (schlechteste zuerst) und der interne Stundensatz. */
export async function rentabilitaetKarte() {
  const box = h('div', { class: 'card' });
  const zeige = async () => {
    const d = await api('/api/admin/rentabilitaet'), m = h('div');
    const satz = h('input', { type: 'number', min: 0, max: 1000, step: 1, value: d.stundensatz_eur, style: 'width:90px', 'aria-label': 'Stundensatz in Euro' });
    box.replaceChildren(h('h2', {}, 'Rentabilität je Kunde (12 Monate)'),
      h('div', { class: 'row', style: 'gap:8px;align-items:center;flex-wrap:wrap' }, h('label', { class: 'small' }, 'Interner Stundensatz (€)'), satz,
        h('button', { class: 'btn sec small', onclick: async () => { try { await api('/api/admin/stundensatz', { method: 'PUT', body: { stundensatz_eur: Number(satz.value) } }); zeige(); } catch (x) { melde(m, x.message); } } }, 'Speichern'), m),
      h('p', { class: 'small muted' }, 'Mit Stundensatz wird die Arbeitszeit eingerechnet, sonst zählt nur der Deckungsbeitrag. Zeiten erfasst du beim Kunden.'),
      tabelle([['Kunde', k => h('a', { href: '#kunde/' + k.id }, k.firma)], ['Einnahmen', k => euro(k.einnahmen_cent)], ['Kosten', k => euro(k.ausgaben_cent + k.ki_cent)], ['Zeit', k => std(k.minuten)],
        ['Ergebnis', k => h('span', { class: 'pill ' + (k.ampel === 'rot' ? 'bad' : k.ampel === 'gruen' ? 'ok' : '') }, euro(k.ergebnis_cent === null ? k.deckung_cent : k.ergebnis_cent))]], d.kunden.slice(0, 15), 'Keine Kunden.'));
  };
  await zeige();
  return box;
}
