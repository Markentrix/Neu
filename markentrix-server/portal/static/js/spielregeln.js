// Spielregeln für Vertriebler: Texte vom Admin, Erreichbarkeit, optionales Einführungsvideo, „Gelesen“-Bestätigung (erscheint in der Einarbeitungs-Checkliste).
import { h, api, melde } from './common.js';
import { weiter } from './gefuehrt.js';

export async function spielregelnSeite() {
  const s = await api('/api/vertrieb/spielregeln'), m = h('div');
  const knopf = h('button', { type: 'button', class: 'btn', disabled: s.gelesen, onclick: async () => {
    try { await api('/api/vertrieb/einarbeitung/spielregeln-gelesen', { method: 'POST' }); knopf.disabled = true; knopf.textContent = 'Gelesen ✓'; melde(m, 'Danke, notiert. Weiter zum nächsten Schritt …', 'ok'); weiter(); } catch (x) { melde(m, x.message); }
  } }, s.gelesen ? 'Gelesen ✓' : 'Ich habe die Spielregeln gelesen');
  return h('div', { class: 'stack' },
    h('div', { class: 'card' }, h('h2', {}, 'Spielregeln'), h('p', { class: 'small muted' }, 'Das gilt für alle bei Markentrix. Lies es einmal in Ruhe, bevor du den ersten Lead anrufst.'),
      s.video_link ? h('p', {}, h('a', { class: 'btn sec', href: s.video_link, target: '_blank', rel: 'noopener noreferrer' }, '▶ Einführungsvideo ansehen')) : '',
      s.erreichbar ? h('p', {}, h('b', {}, 'Erreichbarkeit des Teams: '), s.erreichbar) : ''),
    s.bloecke.map(b => h('div', { class: 'card' }, h('h2', {}, b.titel), b.text.split(/\n+/).map(z => h('p', {}, z)))),
    h('div', { class: 'card' }, m, knopf));
}
