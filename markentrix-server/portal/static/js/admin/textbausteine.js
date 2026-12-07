// Textbausteine für Vertriebler pflegen (Sie-Anrede, Platzhalter {anrede} {firma} {mein_name} {videolink}).
import { h, api, melde } from '../common.js';

export async function textbausteineKarte() {
  const d = await api('/api/admin/einstellungen/textbausteine'), m = h('div'), zeilen = h('div', { class: 'stack' });
  const zeile = (b = { id: '', titel: '', text: '' }) => {
    const titel = h('input', { value: b.titel, maxlength: 60, placeholder: 'Titel, z. B. Danke für das Gespräch', 'aria-label': 'Titel' }), text = h('textarea', { rows: 5, maxlength: 800, 'aria-label': 'Text' }, b.text);
    const el = h('div', { class: 'card', 'data-id': b.id }, titel, text, h('p', {}, h('button', { type: 'button', class: 'btn sec small', onclick: () => el.remove() }, 'Entfernen')));
    el.dataset.t = ''; el._lesen = () => ({ id: b.id, titel: titel.value, text: text.value }); return el;
  };
  const fuellen = (liste) => zeilen.replaceChildren(...liste.map(zeile));
  fuellen(d.liste);
  return h('div', { class: 'card' }, h('h2', {}, 'Textbausteine für Vertriebler'),
    h('p', { class: 'small muted' }, 'Fertige Nachrichten, die Vertriebler im Lead mit „💬 Nachricht“ per WhatsApp, E-Mail oder Kopieren nutzen. Schreibe in der Sie-Form. Platzhalter: {anrede}, {ansprechpartner}, {firma}, {mein_name}, {videolink}. Texte, die Leads ansprechen, am besten vom Anwalt prüfen lassen.'),
    m, zeilen,
    h('p', {}, h('button', { type: 'button', class: 'btn sec', onclick: () => { if (zeilen.children.length >= 20) { melde(m, 'Mehr als 20 Bausteine sind nicht möglich.'); return; } zeilen.append(zeile()); } }, '+ Baustein'), ' ',
      h('button', { type: 'button', class: 'btn sec', onclick: () => { if (confirm('Alle Bausteine auf die Standardtexte zurücksetzen? Gespeichert wird erst mit „Speichern“.')) fuellen(d.standard); } }, 'Standardtexte laden'), ' ',
      h('button', { type: 'button', class: 'btn', onclick: async () => {
        try { await api('/api/admin/einstellungen/textbausteine', { method: 'PUT', body: { liste: Array.from(zeilen.children).map(e => /** @type {any} */ (e)._lesen()) } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); }
      } }, 'Speichern')));
}
