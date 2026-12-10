// Geführter Start: Solange Startschritte offen sind, zeigt jede Seite oben „Als Nächstes“ mit einem Knopf zum nächsten Schritt.
import { h, api } from './common.js';

/** Nach einem erledigten Startschritt direkt zum nächsten offenen Schritt springen (ohne „Wo geht es weiter?“). Ist alles erledigt, geht es zu „Heute“.
 *  Gibt true zurück, wenn gesprungen wurde. Erledigt ist, was das Portal als erledigt meldet; Zwei-Faktor und erster Anruf zählen nicht als Ziel für den Sprung. */
export async function weiter(pause = 700) {
  try {
    const e = await api('/api/vertrieb/einarbeitung', { leise: true });
    const seite = location.hash.replace(/^#/, '').split('/')[0].split('?')[0];
    const n = e.punkte.find(p => !p.erledigt && p.link.replace(/^#/, '') !== seite && !['zwei_faktor', 'anruf'].includes(p.code));
    await new Promise(r => setTimeout(r, pause));
    location.hash = n ? n.link : '#heute';
    return true;
  } catch { return false; }
}

export function naechsterSchritt() {
  const box = h('div');
  const seite = location.hash.replace(/^#/, '').split('/')[0].split('?')[0];
  if (seite === 'willkommen') return box;
  api('/api/vertrieb/einarbeitung', { leise: true }).then((e) => {
    const offen = e.punkte.filter(p => !p.erledigt);
    if (!offen.length) return;
    const n = offen[0], erledigt = e.punkte.length - offen.length;
    if (n.link.replace(/^#/, '') === seite) return;
    box.replaceChildren(h('div', { class: 'card startkarte', role: 'region', 'aria-label': 'Nächster Schritt', style: 'border-left:4px solid var(--accent, #045268);display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-bottom:12px' },
      h('div', { class: 'grow', style: 'min-width:220px' }, h('span', { class: 'small muted' }, 'Dein Start: Schritt ' + (erledigt + 1) + ' von ' + e.punkte.length), h('div', {}, h('b', {}, 'Als Nächstes: '), n.text),
        e.gesperrt && e.gesperrt.length ? h('div', { class: 'small', style: 'margin-top:4px' }, 'Deine Leads werden freigeschaltet, sobald erledigt ist: ' + e.gesperrt.join(', ') + '.') : ''),
      h('a', { class: 'btn', href: n.link }, 'Los geht’s')));
  }).catch(() => { /* ohne Hinweis weiterarbeiten */ });
  return box;
}
