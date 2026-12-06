// „Ansehen als“: öffnet die Kunden- oder Vertriebsansicht (nur lesen, 30 Minuten) in diesem Browser. Der Balken oben bringt zurück.
import { h, api, melde } from '../common.js';

/** @param {{kunden_id?: string, vertriebspartner_id?: string}} ziel @param {string} text */
export function ansichtKnopf(ziel, text) {
  const m = h('span', { class: 'small' });
  const b = h('button', { type: 'button', class: 'btn sec small', title: 'Zeigt das Portal genau so, wie diese Person es sieht. Änderungen sind gesperrt.', onclick: async () => {
    b.disabled = true;
    try { const r = await api('/api/admin/ansicht', { method: 'POST', body: ziel }); location.href = r.ziel; } catch (x) { b.disabled = false; melde(m, x.message); }
  } }, text);
  return h('span', { class: 'row' }, b, m);
}
