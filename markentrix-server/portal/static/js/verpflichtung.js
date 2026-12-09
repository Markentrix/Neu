// Verpflichtung auf Vertraulichkeit und Datenschutz: lesen, Namen eintragen, Häkchen setzen, bestätigen (Name, Zeit und IP werden gespeichert).
import { h, api, melde, datum } from './common.js';
import { weiter } from './gefuehrt.js';

export function verpflichtungSeite(v, vorspann) {
  const m = h('div');
  if (v.bestaetigt) {
    return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h2', {}, 'Verschwiegenheit und Datenschutz'),
      h('p', { class: 'msg ok' }, 'Bestätigt am ' + datum(v.bestaetigt_am) + ' von ' + v.name + ' (Fassung ' + v.version + ').')),
      h('div', { class: 'card' }, v.text.split(/\n+/).map((z, i) => i === 0 ? h('h3', {}, z) : h('p', {}, z))));
  }
  const name = h('input', { autocomplete: 'name', maxlength: 120, 'aria-label': 'Dein vollständiger Name' });
  const haken = h('input', { type: 'checkbox', style: 'width:auto', 'aria-label': 'Ich habe die Verpflichtung gelesen und halte sie ein' });
  const knopf = h('button', { type: 'button', class: 'btn', onclick: async () => {
    try { await api('/api/vertrieb/verpflichtung', { method: 'POST', body: { name: name.value, akzeptiert: haken.checked } }); melde(m, 'Danke, bestätigt. Weiter zum nächsten Schritt …', 'ok'); await weiter(500); location.reload(); } catch (x) { melde(m, x.message); }
  } }, 'Verpflichtung bestätigen');
  return h('div', { class: 'stack' },
    h('div', { class: 'card' }, h('h2', {}, 'Verschwiegenheit und Datenschutz'), vorspann ? h('p', { class: 'msg info' }, vorspann) : '', h('p', { class: 'small muted' }, 'Das gilt für alle bei Markentrix. Bitte in Ruhe lesen und dann bestätigen.')),
    h('div', { class: 'card' }, v.text.split(/\n+/).map((z, i) => i === 0 ? h('h3', {}, z) : h('p', {}, z))),
    h('div', { class: 'card' }, m, h('label', {}, 'Dein vollständiger Name'), name, h('label', { class: 'row small' }, haken, ' Ich habe die Verpflichtung gelesen, verstanden und halte sie ein.'),
      h('p', { class: 'small muted' }, 'Gespeichert werden dein Name, der Zeitpunkt und deine IP-Adresse als Nachweis.'), h('p', {}, knopf)));
}
