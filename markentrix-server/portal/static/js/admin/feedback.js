// Feedback an einen Vertriebler („Dein Fokus diese Woche“) und die Wochenübersicht-Einstellung.
import { h, api, melde, datum } from '../common.js';

export async function feedbackKarte(pid) {
  const box = h('div', { class: 'card' }), m = h('div');
  const laden = async () => {
    const d = await api('/api/admin/vertrieb/partner/' + pid + '/feedback');
    const text = h('textarea', { rows: 3, maxlength: 600, 'aria-label': 'Feedback', placeholder: 'z. B. Einstieg super. Bei Preis-Einwänden noch ruhiger bleiben und zuerst nachfragen.' });
    const thema = h('select', { 'aria-label': 'Passendes Thema' }, h('option', { value: '' }, 'Kein Thema verlinken'), Object.entries(d.themen).map(([k, t]) => h('option', { value: k }, t)));
    box.replaceChildren(h('h2', {}, 'Feedback und Fokus'), h('p', { class: 'small muted' }, 'Ein kurzer Satz, den der Vertriebler auf „Heute“ als „Dein Fokus“ sieht und per Push bekommt. Bitte freundlich und konkret.'), m, text, h('div', { class: 'row', style: 'margin-top:6px;gap:8px;flex-wrap:wrap' }, thema,
      h('button', { class: 'btn', onclick: async () => { try { const r = await api('/api/admin/vertrieb/partner/' + pid + '/feedback', { method: 'POST', body: { text: text.value, thema: thema.value || null } }); await laden(); melde(m, r.zugestellt ? 'Feedback gesendet.' : 'Gespeichert. Es gibt noch keinen Portal-Zugang für eine Meldung.', 'ok'); } catch (x) { melde(m, x.message); } } }, 'Senden')),
      d.liste.map(f => h('p', { class: 'small' }, h('b', {}, datum(f.erstellt_am) + ': '), f.text, f.thema ? ' (' + d.themen[f.thema] + ')' : '', f.gelesen_am ? ' ✅ gelesen' : ' ⬜ noch nicht gelesen', ' ',
        h('button', { class: 'btn sec small', onclick: async () => { if (confirm('Feedback löschen?')) { await api('/api/admin/vertrieb/partner/' + pid + '/feedback/' + f.id, { method: 'DELETE' }); await laden(); } } }, 'Löschen'))));
  };
  try { await laden(); } catch (x) { box.replaceChildren(h('h2', {}, 'Feedback und Fokus'), h('div', { class: 'msg err' }, x.message)); }
  return box;
}

export async function wochenuebersichtKarte() {
  const d = await api('/api/admin/einstellungen/wochenuebersicht'), m = h('div');
  const an = h('input', { type: 'checkbox', id: 'wu-an', checked: d.aktiv }), mail = h('input', { type: 'checkbox', id: 'wu-mail', checked: d.per_mail });
  return h('div', { class: 'card' }, h('h2', {}, 'Wochenübersicht für Vertriebler'),
    h('p', { class: 'small muted' }, 'Jeden Montag früh bekommt jeder aktive Vertriebler seine eigenen Zahlen der Vorwoche (Anrufe, erreicht, Termine) und seinen aktuellen Fokus als Meldung in der Glocke und per Push, auf Wunsch zusätzlich per Mail. Er sieht nie Zahlen anderer. Standard: aus.'),
    m, h('p', {}, h('label', {}, an, ' Wochenübersicht senden')), h('p', {}, h('label', {}, mail, ' Zusätzlich per E-Mail')),
    d.vorschau ? h('details', {}, h('summary', {}, 'So sieht sie aus (Beispiel mit Zahlen des ersten aktiven Vertrieblers)'), h('pre', { style: 'white-space:pre-wrap' }, d.vorschau)) : '',
    h('p', {}, h('button', { class: 'btn', onclick: async () => { try { await api('/api/admin/einstellungen/wochenuebersicht', { method: 'PUT', body: { aktiv: an.checked, per_mail: mail.checked } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } } }, 'Speichern')));
}
