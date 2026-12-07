import { h } from './common.js';

const schl = (s) => 'mk-menue-voll-' + s;
const istVoll = (s) => { try { return localStorage.getItem(schl(s)) === '1'; } catch { return false; } };
const setze = (s, v) => { try { localStorage.setItem(schl(s), v ? '1' : '0'); } catch { /* Speicher gesperrt: Einstellung gilt nur bis zum Neuladen */ } window.dispatchEvent(new HashChangeEvent('hashchange')); };

/**
 * Einfaches Menü: zeigt nur die wichtigsten Punkte (plus Favoriten und die aktuelle Seite); der Rest ist über „Alle Bereiche anzeigen“ erreichbar.
 * Die Wahl wird je Gerät gemerkt. Zähler (offene Dinge) in versteckten Punkten bleiben am Umschalter sichtbar.
 * @param {any[]} gruppen
 * @returns {{ gruppen: any[], umschalter: HTMLElement }}
 */
export function einfachesMenue(gruppen, aktiv, schluessel, kern) {
  const alle = gruppen.filter(g => g[0] !== 'Favoriten').flatMap(g => g[1]);
  if (istVoll(schluessel)) {
    return { gruppen, umschalter: h('a', { href: '#', class: 'nav menueschalter', onclick: (e) => { e.preventDefault(); setze(schluessel, false); } }, 'Weniger anzeigen') };
  }
  const wichtig = kern.map(id => alle.find(p => p[0] === id)).filter(Boolean);
  const aktuell = alle.find(p => p[0] === aktiv);
  if (aktuell && !wichtig.includes(aktuell)) wichtig.push(aktuell);
  const versteckt = alle.filter(p => !wichtig.includes(p));
  const offen = versteckt.reduce((n, p) => n + (p[2] || 0), 0);
  const favoriten = gruppen.filter(g => g[0] === 'Favoriten');
  return {
    gruppen: [...favoriten, ['Wichtig', wichtig, true]],
    umschalter: versteckt.length ? h('a', { href: '#', class: 'nav menueschalter', onclick: (e) => { e.preventDefault(); setze(schluessel, true); } }, 'Alle Bereiche anzeigen (' + versteckt.length + ')', offen ? h('span', { class: 'badge' }, offen) : '') : h('span'),
  };
}
