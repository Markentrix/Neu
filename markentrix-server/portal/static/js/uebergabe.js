import { h, api, dialog, melde, toast } from './common.js';

/** Knopf „An Closer übergeben“ im Lead (nur sichtbar, wenn der Admin die Übergabe eingeschaltet hat und du Setter bist). */
export function uebergabeKnopf(lid, l) {
  const box = h('span');
  api('/api/vertrieb/uebergabe', { leise: true }).then((s) => {
    if (!s.aktiv || !s.closer.length) return;
    const notizen = (l.letzte_notizen || []).join('\n');
    box.replaceChildren(h('button', { class: 'btn sec', onclick: () => {
      const wahl = h('select', { 'aria-label': 'Closer' }, s.closer.map(c => h('option', { value: c.id }, c.name)));
      const text = h('textarea', { rows: 6, maxlength: 1000, 'aria-label': 'Zusammenfassung für den Closer', placeholder: 'Was weiß der Closer schon? Ansprechpartner, Bedarf, Einwände, Terminwunsch …' }, notizen);
      const m = h('div');
      dialog('Lead an Closer übergeben', h('div', { class: 'stack' }, h('p', { class: 'small muted' }, 'Der Closer bekommt eine Meldung und sieht deine Zusammenfassung im Lead. Der Lead bleibt in deiner Liste. Die Provisionsaufteilung richtet sich nach den festgelegten Regeln.'),
        h('label', {}, 'Closer'), wahl, h('label', {}, 'Zusammenfassung'), text, m,
        h('button', { class: 'btn', onclick: async (e) => { e.target.disabled = true; try { const r = await api('/api/vertrieb/leads/' + lid + '/uebergabe', { method: 'POST', body: { closer_id: wahl.value, zusammenfassung: text.value } }); toast('Übergeben an ' + r.closer, 'ok'); setTimeout(() => location.reload(), 600); } catch (x) { e.target.disabled = false; melde(m, x.message); } } }, 'Übergeben')));
    } }, '🤝 An Closer übergeben'));
  }).catch(() => { /* ohne Übergabe weiterarbeiten */ });
  return box;
}
