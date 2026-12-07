// Spielregeln für Vertriebler pflegen: fünf Textblöcke, Erreichbarkeit des Teams, Link zum Einführungsvideo.
import { h, api, melde } from '../common.js';

export async function spielregelnKarte() {
  const d = await api('/api/admin/einstellungen/spielregeln'), m = h('div'), felder = {};
  const block = (k) => { felder[k] = h('textarea', { rows: 6, maxlength: 3000, 'aria-label': d.titel[k] }, d[k]); return h('div', {}, h('label', {}, d.titel[k]), felder[k]); };
  const kurz = (k, titel, ph) => { felder[k] = h('input', { value: d[k] || '', maxlength: 300, placeholder: ph, 'aria-label': titel }); return h('div', {}, h('label', {}, titel), felder[k]); };
  return h('div', { class: 'card' }, h('h2', {}, 'Spielregeln für Vertriebler'),
    h('p', { class: 'small muted' }, 'Das sehen Vertriebler im Menü „Spielregeln“ und bestätigen es. Der Startentwurf ist neutral gehalten; lass Datenschutz und Ansprache vom Anwalt prüfen und passe die Texte an. Was du leer lässt, wird nicht angezeigt.'),
    m, ['ablauf', 'sagen', 'datenschutz', 'nach_termin', 'hilfe'].map(block),
    kurz('erreichbar', 'Erreichbarkeit des Teams', 'z. B. Mo bis Fr 9 bis 17 Uhr, Antwort innerhalb von 2 Stunden'),
    h('p', {}, h('label', {}, felder.pflicht_start = h('input', { type: 'checkbox', checked: !!d.pflicht_start }), ' Leads erst nach den Startschritten freischalten (Fragebogen/Einführung, Vertrag, Spielregeln). Standard: aus.')),
    kurz('video_link', 'Link zum Einführungsvideo (https://…)', 'https://…'),
    h('p', {}, h('button', { type: 'button', class: 'btn', onclick: async () => {
      try { await api('/api/admin/einstellungen/spielregeln', { method: 'PUT', body: Object.fromEntries(Object.entries(felder).map(([k, f]) => [k, f.type === 'checkbox' ? f.checked : f.value])) }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); }
    } }, 'Speichern')));
}
