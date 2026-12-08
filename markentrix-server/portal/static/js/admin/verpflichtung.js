// Vertrieb: Text der Verpflichtung auf Vertraulichkeit und Datenschutz pflegen und sehen, wer bestätigt hat. Eine Textänderung erhöht die Version, dann müssen alle neu bestätigen.
import { h, api, melde, datum } from '../common.js';

export async function verpflichtungKarte() {
  const d = await api('/api/admin/pruefung/verpflichtung'), m = h('div');
  const text = h('textarea', { rows: 14, maxlength: 8000, 'aria-label': 'Text der Verpflichtung' }, d.text);
  const offen = d.partner.filter(p => !p.bestaetigt_am).length;
  return h('div', { class: 'card' }, h('h2', {}, 'Verpflichtung auf Vertraulichkeit und Datenschutz'),
    h('p', { class: 'small muted' }, 'Jeder Vertriebler muss sie bestätigen, bevor er den Übungsmodus nutzt. Dein Probeanruf-Abnehmen geht erst danach. Bei eingeschalteter Startsperre ist sie auch Voraussetzung für echte Leads. Der Text ist ein Entwurf: bitte vom Anwalt prüfen lassen. Dieser Text wurde mit KI-Unterstützung vorbereitet.'),
    h('p', {}, h('b', {}, 'Fassung ' + d.version), d.angepasst ? ' (angepasst)' : ' (Standardentwurf)', ' · ' + (offen ? offen + ' von ' + d.partner.length + ' haben noch nicht bestätigt.' : 'alle haben bestätigt.')),
    m, text, h('p', { class: 'small muted' }, 'Änderst du den Text, steigt die Fassung und alle müssen neu bestätigen.'),
    h('p', {}, h('button', { class: 'btn', onclick: async () => { try { const r = await api('/api/admin/pruefung/verpflichtung', { method: 'PUT', body: { text: text.value } }); melde(m, r.geaendert ? 'Gespeichert, neue Fassung ' + r.version + '. Alle müssen neu bestätigen.' : 'Keine Änderung.', 'ok'); } catch (x) { melde(m, x.message); } } }, 'Speichern')),
    h('div', {}, ...d.partner.map(p => h('div', { class: 'row', style: 'justify-content:space-between;padding:6px 0;border-top:1px solid var(--line,#e5e7eb)' },
      h('b', {}, p.name), h('span', { class: 'pill ' + (p.bestaetigt_am ? 'ok' : 'warn') }, p.bestaetigt_am ? 'bestätigt ' + datum(p.bestaetigt_am) + ' (' + p.bestaetigt_von + ')' : 'noch offen')))));
}
