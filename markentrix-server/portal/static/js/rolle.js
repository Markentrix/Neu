// Rollenführung für Setter und Closer: eine Seite „Deine Rolle“ und kurze Hilfezeilen in den Lead-Schritten.
// Der Inhalt kommt aus /api/vertrieb/rollenfuehrung (eine zentrale Quelle), nichts ist hier doppelt gepflegt.
import { h, api } from './common.js';

let cache = null;
const holen = () => cache || (cache = api('/api/vertrieb/rollenfuehrung', { leise: true }).catch((x) => { cache = null; throw x; }));

/** Eine kurze Hilfezeile (eingeklappt), nur die zum Schritt passende. Sie füllt sich, sobald der Inhalt da ist; ohne Inhalt oder bei Fehler bleibt der Platz leer. */
export function kurzhilfe(schluessel) {
  const box = h('div');
  holen().then((r) => {
    const t = r.hilfen && r.hilfen[schluessel];
    if (t) box.replaceChildren(h('details', { class: 'kurzhilfe', 'data-kurzhilfe': schluessel }, h('summary', { class: 'small muted' }, 'Kurzhilfe zu diesem Schritt'), h('p', { class: 'small', style: 'margin:6px 0 0' }, t)));
  }).catch(() => { /* ohne Kurzhilfe weiterarbeiten */ });
  return box;
}

export async function rolleSeite() {
  const r = await api('/api/vertrieb/rollenfuehrung');
  const liste = (a) => h('ul', { style: 'margin:4px 0 0;padding-left:18px' }, a.map(x => h('li', {}, x)));
  const rolle = (ro) => h('section', { class: 'card stack', 'data-rolle': ro.rolle, 'aria-label': ro.titel },
    h('h2', {}, ro.titel), h('p', { style: 'margin:0;font-weight:600' }, ro.ziel),
    ro.schritte.map(s => h('details', {}, h('summary', {}, s.titel), liste(s.punkte))),
    ro.ergebnisse ? h('div', {}, h('h3', { style: 'margin:6px 0 0' }, 'Mögliche Ergebnisse des Gesprächs'), liste(ro.ergebnisse)) : '',
    h('div', {}, h('h3', { style: 'margin:6px 0 0' }, 'Das tust du nicht'), liste(ro.grenzen)),
    h('div', {}, h('h3', { style: 'margin:6px 0 0' }, 'Deine Kennzahlen'),
      h('dl', { style: 'margin:0' }, ro.kennzahlen.map(k => h('div', { style: 'padding:4px 0' }, h('dt', { style: 'font-weight:600' }, k.titel + ': ' + (k.wert ?? '–')), h('dd', { class: 'small muted', style: 'margin:0' }, k.definition))))));
  return h('div', { class: 'stack' },
    h('div', { class: 'card stack' }, h('h2', {}, 'Deine Rolle'), h('p', { style: 'margin:0' }, r.prinzip),
      h('p', { class: 'small muted', style: 'margin:0' }, 'Unser Leitsatz: „' + r.positionierung + '“ ' + r.regel),
      r.uebergabe_aktiv ? '' : h('p', { class: 'small muted', style: 'margin:0' }, 'Die Übergabe an Closer ist derzeit nicht eingeschaltet. Bis dahin führst du deine Leads selbst.')),
    r.rollen.map(rolle), h('p', { class: 'small muted' }, r.hinweis + ' Dieser Text wurde mit KI-Unterstützung vorbereitet.'));
}
