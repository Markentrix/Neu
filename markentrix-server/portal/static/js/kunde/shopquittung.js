import { h, api, melde } from '../common.js';

const BEZAHLT = ['bezahlt', 'im_druck', 'versendet', 'abholbereit', 'abgeholt'];

/** Knöpfe „Quittung (PDF)“ und „Quittung per Mail senden“ an einer bezahlten Shop-Bestellung. */
export function quittungKnoepfe(b, box) {
  if (!BEZAHLT.includes(b.status)) return [];
  return [h('a', { class: 'btn sec', href: '/api/kunde/shop/bestellungen/' + b.id + '/quittung.pdf', target: '_blank', rel: 'noopener' }, 'Quittung (PDF)'),
    h('button', { class: 'btn sec', onclick: async (e) => { if (!confirm('Quittung an ' + b.email + ' senden?')) return; e.target.disabled = true;
      try { await api('/api/kunde/shop/bestellungen/' + b.id + '/quittung-senden', { method: 'POST' }); melde(box, 'Quittung wurde gesendet.', 'ok'); } catch (x) { melde(box, x.message); } e.target.disabled = false; } }, 'Quittung senden')];
}
