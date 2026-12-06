// Startcheck vor dem Vertriebsstart: lesende Prüfung mit Ampel je Punkt.
import { h, api } from '../common.js';

const ICON = { ok: '🟢', warn: '🟡', fehlt: '🔴' };

export async function startcheckKarte() {
  const d = await api('/api/admin/startcheck');
  return h('div', { class: 'card' }, h('h2', {}, 'Startcheck Vertrieb'),
    h('p', { class: 'small muted' }, d.bereit ? (d.warn ? `Nichts Wichtiges fehlt, ${d.warn} Punkt(e) solltest du dir ansehen.` : 'Alles eingerichtet.') : `${d.fehlt} Punkt(e) fehlen noch, bevor Vertriebler starten sollten.`),
    h('ul', { class: 'prio' }, d.punkte.map(x => h('li', {}, h('span', { 'aria-hidden': 'true' }, ICON[x.status]), h('div', { class: 'pt' }, h('b', {}, x.titel, h('span', { class: 'sr-only' }, ' – ' + { ok: 'in Ordnung', warn: 'prüfen', fehlt: 'fehlt' }[x.status])), h('span', { class: 'small muted' }, x.hinweis))))),
    h('p', { class: 'small muted' }, d.hinweis));
}
