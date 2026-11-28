import { h, api, zeit, melde } from '../common.js';

const KANAL = { telefon: 'Telefon', whatsapp: 'WhatsApp', sms: 'SMS', persoenlich: 'Persönlich', mail_extern: 'Mail (außerhalb)', sonstiges: 'Sonstiges' };

/** Kontakte, die nicht über das Portal laufen (Anruf, WhatsApp, persönlich ...) mit einem Klick festhalten, optional mit Folgeaufgabe. */
export async function kontakteKarte(kid) {
  const box = h('div', { class: 'card' });
  const zeige = async () => {
    const d = await api('/api/admin/kunden/' + kid + '/kontakte'), m = h('div'), f = h('form', { class: 'stack' });
    const kanal = h('select', { name: 'kanal', 'aria-label': 'Kanal' }, Object.entries(KANAL).map(([k, v]) => h('option', { value: k }, v)));
    const richt = h('select', { name: 'richtung', 'aria-label': 'Richtung' }, h('option', { value: 'ausgehend' }, 'Ich habe geschrieben/angerufen'), h('option', { value: 'eingehend' }, 'Der Kunde hat sich gemeldet'));
    f.append(h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' }, kanal, richt), h('textarea', { name: 'notiz', required: true, maxlength: 2000, rows: 2, placeholder: 'Worum ging es? Was wurde vereinbart?', 'aria-label': 'Notiz' }),
      h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;align-items:center' }, h('input', { name: 'aufgabe_titel', maxlength: 190, placeholder: 'Folgeaufgabe (optional)', 'aria-label': 'Folgeaufgabe' }), h('input', { name: 'aufgabe_faellig', type: 'date', 'aria-label': 'Fällig am' }), h('button', { class: 'btn small', type: 'submit' }, 'Festhalten')), m);
    f.onsubmit = async (e) => {
      e.preventDefault();
      const v = Object.fromEntries(new FormData(f).entries());
      try { await api('/api/admin/kunden/' + kid + '/kontakte', { method: 'POST', body: { kanal: v.kanal, richtung: v.richtung, notiz: v.notiz, aufgabe_titel: v.aufgabe_titel || null, aufgabe_faellig: v.aufgabe_faellig || null } }); zeige(); } catch (x) { melde(m, x.message); }
    };
    box.replaceChildren(h('h2', {}, 'Gespräche und Nachrichten außerhalb des Portals'),
      h('p', { class: 'small muted' }, 'Alles, was per Telefon, WhatsApp oder persönlich lief, hier kurz festhalten: dann ist die Akte vollständig und erscheint in der Zeitleiste.'), f,
      d.kontakte.length ? h('ul', { style: 'list-style:none;padding:0;margin:8px 0' }, d.kontakte.slice(0, 8).map(c => h('li', { style: 'display:flex;gap:8px;padding:5px 0;border-bottom:1px solid var(--line)' },
        h('div', { class: 'grow' }, h('b', {}, (KANAL[c.kanal] || c.kanal) + ' · ' + (c.richtung === 'eingehend' ? 'eingehend' : 'ausgehend')), h('div', { class: 'small' }, c.notiz)), h('div', { class: 'small muted', style: 'white-space:nowrap' }, zeit(c.zeit))))) : '');
  };
  await zeige();
  return box;
}
