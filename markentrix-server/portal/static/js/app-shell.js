import { h, dialog } from './common.js';
import { symbol, MENUE_SYMBOL } from './symbole.js';

/** Search only the navigation supplied by the role's existing permission filter. */
export function bereicheSuche(gruppen, aktiv) {
  const suche = h('input', { type: 'search', class: 'app-search', placeholder: 'Bereich suchen …', 'aria-label': 'Bereiche durchsuchen', autocomplete: 'off' });
  const ergebnis = h('div', { class: 'app-search-results' });
  const status = h('p', { class: 'small muted', role: 'status', 'aria-live': 'polite' });
  const normal = (s) => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('de-DE');
  const zeichne = () => {
    const wort = normal(suche.value.trim());
    let anzahl = 0;
    const gesehen = new Set();
    const listen = gruppen.map(([titel, seiten]) => {
      const treffer = seiten.filter(([id, name]) => {
        if (gesehen.has(id) || !normal(titel + ' ' + name).includes(wort)) return false;
        gesehen.add(id); return true;
      });
      anzahl += treffer.length;
      return treffer.length ? h('section', { class: 'app-search-group' }, h('h3', {}, titel), treffer.map(([id, name, zahl]) =>
        h('a', { class: 'app-search-item' + (id === aktiv ? ' on' : ''), href: '#' + id, 'aria-current': id === aktiv ? 'page' : null },
          symbol(MENUE_SYMBOL[id] || 'punkt', 20), h('span', { class: 'grow' }, name), zahl ? h('span', { class: 'badge' }, zahl) : '', h('span', { 'aria-hidden': 'true' }, '›')))) : null;
    }).filter(Boolean);
    ergebnis.replaceChildren(...listen);
    status.textContent = anzahl ? anzahl + ' Bereiche verfügbar' : 'Kein Bereich gefunden. Anderen Suchbegriff eingeben.';
  };
  suche.addEventListener('input', zeichne);
  suche.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); const ziel = ergebnis.querySelector('a'); if (ziel) ziel.click(); } });
  zeichne();
  const fenster = dialog('Alle Bereiche', h('div', { class: 'app-directory' }, suche, status, ergebnis), true);
  // Selecting the current route would not emit hashchange and must close explicitly.
  ergebnis.addEventListener('click', (e) => { const link = e.target.closest('a'); if (link && link.getAttribute('href') === location.hash) { e.preventDefault(); fenster.zu(); } });
  requestAnimationFrame(() => { if (suche.isConnected) suche.focus(); });
}

export function appKopf({ rolle, konto, titel, aktiv, gruppen, aktionen = [], start = 'heute' }) {
  const detail = location.hash.split('?')[0].split('/').length > 1;
  const kopf = h('header', { class: 'app-header' },
    h('div', { class: 'app-heading' },
      detail ? h('a', { class: 'app-icon-button', href: '#' + aktiv, 'aria-label': 'Zurück zur Liste' }, symbol('zurueck', 22)) : '',
      h('div', { class: 'app-heading-text' }, h('span', { class: 'app-eyebrow' }, rolle), h('h1', {}, titel))),
    h('div', { class: 'app-toolbar' },
      h('button', { type: 'button', class: 'app-directory-button', 'aria-label': 'Alle Bereiche durchsuchen', onclick: () => bereicheSuche(gruppen, aktiv) }, symbol('suche', 19), h('span', { class: 'app-directory-label' }, 'Bereich suchen')),
      ...aktionen,
      h('button', { type: 'button', class: 'app-icon-button kopfhilfe', 'aria-label': 'Hilfe zu dieser Seite', onclick: () => { const k = document.getElementById('hilfeknopf'); if (k) k.click(); } }, symbol('hilfe', 20)),
      h('a', { class: 'app-account', href: '#' + start, title: konto || rolle }, h('span', { class: 'app-avatar', 'aria-hidden': 'true' }, (konto || rolle).trim().slice(0, 1).toLocaleUpperCase('de-DE')), h('span', { class: 'app-account-name' }, konto || rolle))));
  aktuellerKopf = kopf; return kopf;
}

/** Eine Überschrift je Seite: Zeigt die Unterseite dieselbe Überschrift wie die Kopfzeile, wird die doppelte ausgeblendet.
 *  Hat die Unterseite eine eigene (z. B. den Namen eines Leads), ist sie die Seitenüberschrift und die Kopfzeile nennt nur den Bereich.
 *  Läuft sofort und noch einmal kurz danach, weil manche Unterseiten ihren Inhalt erst nach dem Laden zeichnen. */
let aktuellerKopf = /** @type {HTMLElement | null} */ (null);
function ueberschriftenAbgleichen(kopfKnoten, box) {
  const lauf = () => {
    const kopf = kopfKnoten && kopfKnoten.querySelector('h1');
    const seite = box.querySelector('h1:not(.app-doppelt), h2:not(.app-doppelt)');
    if (!kopf || !seite) return;
    const gleich = (seite.textContent || '').trim().toLocaleLowerCase('de-DE') === (kopf.textContent || '').trim().toLocaleLowerCase('de-DE');
    if (gleich) { seite.classList.add('app-doppelt'); return; }
    if (seite.tagName === 'H1') kopf.replaceWith(h('p', { class: 'app-title' }, kopf.textContent));
  };
  lauf(); setTimeout(lauf, 60); setTimeout(lauf, 600);
}

/** One content wrapper across all roles; never hides onboarding or business actions. */
export function appInhalt(inhalt, aktiv) {
  const box = h('div', { class: 'app-content' + (['heute', 'meintag', 'uebersicht'].includes(aktiv) ? ' app-dashboard' : '') }, inhalt);
  ueberschriftenAbgleichen(aktuellerKopf, box);
  return box;
}
