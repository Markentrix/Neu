import { h, api, zeit, melde } from '../common.js';

/** Eingegangene Mails (aus dem angebundenen Postfach) bei Kunde oder Lead, mit Antwort direkt aus der Akte. `basis` = '/api/admin/kunden/<id>' bzw. '/api/admin/leads/<id>'. */
export async function eingangKarte(basis) {
  const liste = await api(basis + '/postfach').catch(() => []);
  if (!liste.length) return '';
  const box = h('div', { class: 'card' }, h('h2', {}, 'Eingegangene Mails (' + liste.length + ')'));
  liste.forEach(e => {
    const m = h('div');
    const text = h('textarea', { rows: 4, maxlength: 8000, 'aria-label': 'Antwort', placeholder: 'Ihre Antwort. Die Grußformel „Ihr Markentrix-Team“ wird automatisch angehängt.' });
    const senden = h('button', { class: 'btn small', type: 'button', onclick: async () => {
      if (!text.value.trim()) return melde(m, 'Bitte einen Text eingeben.');
      senden.disabled = true;
      try { await api('/api/admin/postfach/' + e.id + '/antworten', { method: 'POST', body: { text: text.value } }); text.value = ''; melde(m, 'Antwort gesendet.', 'ok'); } catch (x) { melde(m, x.message); }
      senden.disabled = false;
    } }, 'Antwort senden');
    box.append(h('div', { style: 'padding:8px 0;border-bottom:1px solid var(--line)' }, h('b', {}, e.betreff || '(ohne Betreff)'), h('div', { class: 'small muted' }, e.absender + ' · ' + zeit(e.zeit)), h('div', { class: 'small' }, e.vorschau || ''),
      e.art === 'eingang' ? h('details', {}, h('summary', {}, 'Antworten'), text, senden, m) : h('span', { class: 'pill bad' }, 'Rückläufer')));
  });
  return box;
}
