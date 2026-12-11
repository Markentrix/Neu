// Geführter Ablauf für einen Lead: 1 Anrufen → 2 Fragen → 3 Termin → 4 Abschluss.
// Immer nur der aktuelle Schritt ist sichtbar; „Weiter“ führt zum nächsten, ein erreichter Anruf springt von allein zu den Fragen.
// Die Inhalte der Schritte werden erst gebaut, wenn der Schritt zum ersten Mal geöffnet wird (spart Abfragen).
import { h } from './common.js';

const KEY = 'mk-ablauf';
const lesen = (lid) => { try { const o = JSON.parse(sessionStorage.getItem(KEY) || 'null'); return o && o.lid === lid ? o : null; } catch { return null; } };
const merken = (lid, k, fertig) => { try { sessionStorage.setItem(KEY, JSON.stringify({ lid, k, fertig: [...fertig] })); } catch { /* egal */ } };

/** Welcher Schritt folgt nach einem festgehaltenen Anruf? null = Ablauf endet hier (nicht erreicht, kein Interesse …). */
export function schrittNachAnruf(code) {
  if (code === 'anruf_erreicht' || code === 'antwort' || code === 'rueckruf') return 'fragen';
  if (code === 'termin') return 'termin';
  return null;
}

/**
 * @param {string} lid
 * @param {(ctrl: {gehe: (k: string) => void, fertig: (k: string) => void}) => {k: string, titel: string, hinweis?: string, bauen: () => (Node|string)}[]} fabrik
 *   liefert die Schritte; `bauen` wird beim ersten Öffnen aufgerufen
 */
export function ablauf(lid, fabrik) {
  const gespeichert = lesen(lid), fertig = new Set(gespeichert ? gespeichert.fertig : []);
  const leiste = h('ol', { class: 'ablaufleiste', 'aria-label': 'Ablauf' }), feld = h('div', { class: 'stack ablauffeld', 'aria-live': 'polite' }), nav = h('div', { class: 'row ablaufnav' });
  let schritte = [], aktiv = '';
  const gebaut = {};
  const gehe = (k) => {
    if (!schritte.some(s => s.k === k)) return;
    aktiv = k; merken(lid, k, fertig);
    const i = schritte.findIndex(s => s.k === k), s = schritte[i];
    leiste.replaceChildren(...schritte.map((x, j) => h('li', {}, h('button', { type: 'button', class: (x.k === k ? 'on ' : '') + (fertig.has(x.k) ? 'fertig' : ''), 'aria-label': (j + 1) + '. ' + x.titel + (fertig.has(x.k) && x.k !== k ? ' (erledigt)' : ''), 'aria-current': x.k === k ? 'step' : 'false', onclick: () => gehe(x.k) },
      h('span', { class: 'nr', 'aria-hidden': 'true' }, fertig.has(x.k) && x.k !== k ? '✓' : String(j + 1)), h('span', { class: 'txt' }, x.titel)))));
    if (!gebaut[k]) gebaut[k] = s.bauen();
    feld.replaceChildren(s.hinweis ? h('p', { class: 'small muted', style: 'margin:0' }, s.hinweis) : '', gebaut[k]);
    const zurueck = i > 0 ? h('button', { type: 'button', class: 'btn sec', onclick: () => gehe(schritte[i - 1].k) }, '← ' + schritte[i - 1].titel) : '';
    const vor = i < schritte.length - 1 ? h('button', { type: 'button', class: 'btn', onclick: () => { fertig.add(k); gehe(schritte[i + 1].k); } }, 'Weiter: ' + schritte[i + 1].titel + ' →') : '';
    nav.replaceChildren(zurueck, h('span', { class: 'grow' }), vor);
    const kopf = leiste.getBoundingClientRect ? leiste.getBoundingClientRect() : null;
    if (kopf && kopf.top < 0) leiste.scrollIntoView({ block: 'start' });
  };
  const ctrl = { gehe, fertig: (k) => { fertig.add(k); merken(lid, aktiv || k, fertig); } };
  schritte = fabrik(ctrl);
  gehe(gespeichert && schritte.some(s => s.k === gespeichert.k) ? gespeichert.k : schritte[0].k);
  return h('div', { class: 'stack ablauf' }, leiste, feld, nav);
}

/** Platzhalter, der sich füllt, sobald `fn` (async) fertig ist. */
export function spaeter(fn) {
  const box = h('div', { class: 'stack' }, h('p', { class: 'small muted' }, 'Lädt …'));
  Promise.resolve().then(fn).then(n => box.replaceChildren(n)).catch(x => box.replaceChildren(h('p', { class: 'msg err', role: 'alert' }, (x && x.message) || 'Konnte nicht geladen werden.')));
  return box;
}

/** Am Handy werden die Karten zu aufklappbaren Abschnitten (erster offen), am Desktop bleibt alles sichtbar. */
export function detailsAbschnitte(wurzel) {
  if (!window.matchMedia('(max-width: 700px)').matches) return wurzel;
  let erste = true;
  [...wurzel.children].forEach((c) => {
    const kopf = c.classList.contains('card') ? c.querySelector('h2') : null;
    if (!kopf) return;
    const titel = (kopf.textContent || '').trim(), inhalt = h('div', { class: 'abschnittinhalt' }, ...[...c.childNodes]);
    kopf.remove();
    const det = /** @type {HTMLDetailsElement} */ (h('details', { class: 'card abschnitt' }, h('summary', {}, h('h2', {}, titel)), inhalt));
    if (erste) { det.open = true; erste = false; }
    c.replaceWith(det);
  });
  return wurzel;
}
