import { h, api, melde } from '../common.js';

const tage = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10); };

/** Zusätzliche Sammelaktionen der Lead-Liste: Wiedervorlage setzen, Closer zuordnen. Gibt Bedienelemente für die Auswahlleiste zurück. */
export function bulkPlus(gewaehlt, closer, box) {
  const los = async (aktion, wert, text) => {
    if (!gewaehlt.size || !confirm(gewaehlt.size + ' Leads: ' + text + '?')) return;
    try { const r = await api('/api/admin/leads/bulk-plus', { method: 'POST', body: { aktion, wert, ids: [...gewaehlt] } }); melde(box, r.geaendert + ' Leads geändert.', 'ok'); setTimeout(() => location.reload(), 700); } catch (x) { melde(box, x.message); }
  };
  const wahl = (label, opt, fn) => h('select', { 'aria-label': label, onchange: (e) => { const v = e.target.value; e.target.value = '__'; if (v !== '__') fn(v, opt.find(o => o[0] === v)[1]); } },
    h('option', { value: '__' }, label), opt.map(o => h('option', { value: o[0] }, o[1])));
  return [
    wahl('Wiedervorlage setzen', [[tage(1), 'Morgen'], [tage(3), 'In 3 Tagen'], [tage(7), 'In einer Woche'], [tage(14), 'In 2 Wochen']], (v, t) => los('wiedervorlage', v, 'Wiedervorlage ' + t.toLowerCase())),
    wahl('Closer zuordnen', [['', 'kein Closer'], ...closer.map(p => [p.id, p.name])], (v, t) => los('closer', v, 'Closer → ' + t)),
  ];
}
