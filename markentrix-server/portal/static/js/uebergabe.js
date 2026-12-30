import { h, api, dialog, melde, toast } from './common.js';
import { mitSymbol } from './symbole.js';

/** Knopf „An Closer übergeben“ im Lead (nur sichtbar, wenn der Admin die Übergabe eingeschaltet hat und du Setter bist).
 *  Der Text wird aus dem Gesprächsbogen vorgeschlagen; du prüfst ihn nur noch und gibst ihn frei. */
export function uebergabeKnopf(lid, l) {
  const box = h('span');
  api('/api/vertrieb/uebergabe', { leise: true }).then((s) => {
    if (!s.aktiv || !s.closer.length) return;
    box.replaceChildren(h('button', { class: 'btn sec', onclick: async () => {
      let v = { text: '', hinweise: [] };
      try { v = await api('/api/vertrieb/leads/' + lid + '/uebergabe-vorschlag', { leise: true }); } catch { /* ohne Vorschlag weiter */ }
      const wahl = h('select', { 'aria-label': 'Closer' }, s.closer.map(c => h('option', { value: c.id }, c.name)));
      const text = h('textarea', { rows: 8, maxlength: 1000, 'aria-label': 'Zusammenfassung für den Closer', placeholder: 'Was weiß der Closer schon? Ansprechpartner, Bedarf, Einwände, Terminwunsch …' }, v.text || (l.letzte_notizen || []).join('\n'));
      const m = h('div');
      const info = h('input', { type: 'checkbox', id: 'ue-kunde' });
      const infoZeile = v.kunde_mail_moeglich ? h('label', { class: 'row small', style: 'gap:8px;align-items:flex-start;font-weight:400' }, info, h('span', {}, 'Dem Kunden per Mail mitteilen, wer das Gespräch führt (nur ankreuzen, wenn du es am Telefon besprochen hast). Standard: aus.')) : '';
      dialog('Lead an Closer übergeben', h('div', { class: 'stack' },
        h('p', { class: 'small muted' }, v.text ? 'Der Text kommt aus deinem Gesprächsbogen. Bitte kurz prüfen und bei Bedarf ändern. Der Closer bekommt eine Meldung, sieht die Übergabe im Lead und bekommt den Gesprächstermin in seinen Kalender. Der Lead bleibt in deiner Liste. Die Provisionsaufteilung richtet sich nach den festgelegten Regeln.'
          : 'Der Closer bekommt eine Meldung und sieht deine Zusammenfassung im Lead. Der Lead bleibt in deiner Liste. Die Provisionsaufteilung richtet sich nach den festgelegten Regeln.'),
        (v.fehlt || []).length ? h('div', { class: 'msg', role: 'alert', 'data-uebergabe-fehlt': '1' }, h('b', {}, 'Vor dem Übergeben fehlt noch:'), h('ul', { style: 'margin:4px 0 0;padding-left:18px' }, v.fehlt.map(x => h('li', {}, x)))) : '',
        (v.angaben_hinweise || []).map(x => h('p', { class: 'msg', role: 'note', style: 'margin:0' }, 'ℹ ' + x)),
        (v.hinweise || []).map(x => h('p', { class: 'msg', role: 'note', style: 'margin:0' }, '⚠ ' + x)),
        h('label', {}, 'Closer'), wahl, h('label', {}, 'Zusammenfassung'), text, infoZeile, m,
        h('button', { class: 'btn', onclick: async (e) => { e.target.disabled = true; try { const r = await api('/api/vertrieb/leads/' + lid + '/uebergabe', { method: 'POST', body: { closer_id: wahl.value, zusammenfassung: text.value, kunde_informieren: !!info.checked } }); toast('Übergeben an ' + r.closer + (r.termine ? ', Termin liegt bei ihm' : '') + (r.kunde_informiert ? ', Kunde informiert' : ''), 'ok'); setTimeout(() => location.reload(), 700); } catch (x) { e.target.disabled = false; melde(m, x.message); } } }, 'Übergeben')));
    } }, mitSymbol('handschlag', 'An Closer übergeben')));
  }).catch(() => { /* ohne Übergabe weiterarbeiten */ });
  return box;
}
