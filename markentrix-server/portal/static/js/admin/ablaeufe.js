import { h, api, datum, melde } from '../common.js';

/** Abläufe beim Kunden: laufende mit Fortschritt (Schritte sind Aufgaben mit Frist) und Knöpfe zum Starten weiterer. */
export async function ablaeufeKarte(kid) {
  const d = await api('/api/admin/kunden/' + kid + '/ablaeufe').catch(() => null);
  if (!d) return '';
  const m = h('div'), box = h('div', { class: 'card' });
  const neu = () => setTimeout(() => location.reload(), 600);
  const starten = async (code, name) => {
    if (!confirm('Ablauf „' + name + '“ jetzt starten? Die Schritte erscheinen als Aufgaben mit Frist.')) return;
    try { await api('/api/admin/kunden/' + kid + '/ablauf', { method: 'POST', body: { code } }); melde(m, 'Gestartet. Die Aufgaben stehen unter „Heute“ und bei den Aufgaben.', 'ok'); neu(); } catch (x) { melde(m, x.message); }
  };
  box.append(h('h2', {}, 'Abläufe'),
    d.laufend.length ? d.laufend.map(a => h('details', { open: a.erledigt < a.gesamt }, h('summary', {}, h('b', {}, a.name), ' ', h('span', { class: 'pill ' + (a.erledigt === a.gesamt ? 'ok' : 'warn') }, a.erledigt + ' von ' + a.gesamt + ' erledigt')),
      h('ul', { style: 'list-style:none;padding:0;margin:6px 0' }, a.schritte.map(s => h('li', { style: 'padding:3px 0' }, (s.erledigt ? '✓ ' : '☐ ') + s.titel, h('span', { class: 'small muted' }, ' · bis ' + datum(s.faellig_am))))))) : h('p', { class: 'small muted' }, 'Kein Ablauf läuft gerade.'),
    d.verfuegbar.length ? h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;margin-top:8px' }, d.verfuegbar.map(v => h('button', { class: 'btn sec small', title: v.beschreibung, onclick: () => starten(v.code, v.name) }, v.name + ' starten'))) : '', m);
  return box;
}
