import { h, api, melde } from '../common.js';

/** Einstellungen: freundliche Erinnerungen an Vertriebler, die ihren Start nicht abschließen (Standard aus). */
export async function erinnerungenKarte() {
  const d = await api('/api/admin/einstellungen/erinnerungen'), m = h('div');
  const an = h('input', { type: 'checkbox', id: 'er-an', checked: d.aktiv }), mail = h('input', { type: 'checkbox', id: 'er-mail', checked: d.per_mail });
  const esk = h('input', { type: 'number', min: 1, max: 60, id: 'er-esk', value: d.eskalation_tage, style: 'width:80px' });
  const zeilen = d.stufen.map((s, i) => ({
    tag: h('input', { type: 'number', min: 1, max: 30, value: s.tag, style: 'width:80px', 'aria-label': 'Stufe ' + (i + 1) + ' nach Tagen ohne Aktivität' }),
    text: h('textarea', { rows: 3, maxlength: 400, 'aria-label': 'Text Stufe ' + (i + 1) }, s.text),
  }));
  const speichern = async () => {
    try {
      await api('/api/admin/einstellungen/erinnerungen', { method: 'PUT', body: { aktiv: an.checked, per_mail: mail.checked, eskalation_tage: Number(esk.value), stufen: zeilen.map(z => ({ tag: Number(z.tag.value), text: z.text.value })) } });
      melde(m, 'Gespeichert.', 'ok');
    } catch (x) { melde(m, x.message); }
  };
  return h('div', { class: 'card' }, h('h2', {}, 'Erinnerungen an Vertriebler'),
    h('p', { class: 'small muted' }, 'Wer seinen Start nicht abgeschlossen hat und länger nichts im Portal tut, bekommt freundliche Erinnerungen (Glocke und Push, auf Wunsch auch per Mail). Höchstens eine pro Tag und Person, nur werktags vormittags. Sobald jemand wieder aktiv wird, beginnt die Zählung von vorn. Nach der letzten Stufe wirst du informiert. Standard: aus.'),
    m, h('p', {}, h('label', {}, an, ' Erinnerungen senden')), h('p', {}, h('label', {}, mail, ' Zusätzlich per E-Mail')),
    ...zeilen.map((z, i) => h('div', { class: 'feld' }, h('label', {}, 'Stufe ' + (i + 1) + ': nach ', z.tag, ' Tagen ohne Aktivität'), z.text)),
    h('p', {}, h('label', {}, 'Meldung an dich nach ', esk, ' Tagen ohne Reaktion')),
    h('p', { class: 'small muted' }, 'Platzhalter: {vorname}, {offen} (die noch offenen Startschritte). Anrede im Du.'),
    h('p', {}, h('button', { class: 'btn', onclick: speichern }, 'Speichern')));
}
