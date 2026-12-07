import { h, api, melde } from '../common.js';

/** Vertrieb: Bewerbungen von der öffentlichen Seite /bewerbung (Seite ist standardmäßig aus). */
export async function bewerbungenKarte() {
  const d = await api('/api/admin/bewerbungen'), m = h('div');
  const neu = () => location.reload();
  const tu = (id, was, frage) => async () => { if (frage && !confirm(frage)) return;
    try { const r = await api('/api/admin/bewerbungen/' + id + was, { method: was ? 'POST' : 'DELETE' });
      if (r.mail) alert(r.mail.gesendet ? 'Einladung wurde per E-Mail gesendet.' : 'Nicht per Mail gesendet. Link: ' + r.einladungslink); neu(); } catch (x) { melde(m, x.message); } };
  const schalter = h('input', { type: 'checkbox', checked: d.aktiv, style: 'width:auto', onchange: async (e) => { try { await api('/api/admin/bewerbungen/aktiv', { method: 'PUT', body: { aktiv: e.target.checked } }); melde(m, e.target.checked ? 'Bewerbungsseite ist an: ' + location.origin + '/bewerbung' : 'Bewerbungsseite ist aus.', 'ok'); } catch (x) { melde(m, x.message); } } });
  return h('div', { class: 'card' }, h('h2', {}, 'Bewerbungen'),
    h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit' }, schalter, 'Öffentliche Bewerbungsseite /bewerbung einschalten'),
    h('p', { class: 'small muted' }, 'Standard: aus. Vor dem Einschalten den Einwilligungstext und die Datenschutzerklärung anwaltlich prüfen lassen. Nicht eingeladene Bewerbungen werden nach ' + d.aufbewahrung_tage + ' Tagen gelöscht.'), m,
    d.bewerbungen.length ? h('div', {}, ...d.bewerbungen.map(b => h('div', { class: 'row', style: 'justify-content:space-between;padding:8px 0;border-top:1px solid var(--line,#e5e7eb)' },
      h('div', {}, h('strong', {}, b.name), ' ', h('span', { class: 'pill' + (b.status === 'neu' ? ' warn' : '') }, b.status), h('div', { class: 'small muted' }, [b.email, b.telefon, b.ort].filter(Boolean).join(' · ')), b.erfahrung ? h('div', { class: 'small' }, b.erfahrung) : '', b.nachricht ? h('div', { class: 'small' }, b.nachricht) : ''),
      h('div', { class: 'row' }, b.status === 'neu' ? h('button', { class: 'btn small', onclick: tu(b.id, '/einladen', b.name + ' als Vertriebler anlegen und einladen?') }, 'Einladen') : '', b.status === 'neu' ? h('button', { class: 'btn sec small', onclick: tu(b.id, '/ablehnen') }, 'Ablehnen') : '', h('button', { class: 'btn sec small', onclick: tu(b.id, '', 'Bewerbung löschen?') }, 'Löschen'))))) : h('p', { class: 'small muted' }, 'Noch keine Bewerbungen.'));
}
