// Wartungsmodus: Hinweis vorab einblenden, Kunden- und Vertriebsportal während der Arbeiten sperren.
import { h, api, melde } from '../common.js';
import { knopf } from './kern.js';

export async function wartungKarte() {
  const d = await api('/api/admin/wartung'), m = h('div');
  const text = h('input', { maxlength: 500, value: d.text, 'aria-label': 'Wartungstext', placeholder: 'z. B. Update, dauert ca. 10 Minuten' });
  const ab = h('input', { type: 'datetime-local', value: d.ab, 'aria-label': 'Geplanter Zeitpunkt' });
  const aktiv = h('input', { type: 'checkbox', style: 'width:auto', 'aria-label': 'Wartung läuft jetzt' }); aktiv.checked = d.aktiv;
  return h('div', { class: 'card' }, h('h2', {}, 'Wartungsmodus'),
    h('p', { class: 'small muted' }, 'Mit Text und Zeitpunkt erscheint vorab ein Hinweisband für alle. Mit „Wartung läuft jetzt“ sind Kunden- und Vertriebsportal gesperrt; Admin, Anmeldung und die Anfragen von Kunden-Websites laufen weiter.'),
    h('div', { class: 'form2' }, h('div', {}, h('label', {}, 'Text'), text), h('div', {}, h('label', {}, 'Geplant für'), ab)),
    h('label', { class: 'row small' }, aktiv, ' Wartung läuft jetzt (Kunden- und Vertriebsportal gesperrt)'), m,
    h('p', {}, knopf('Speichern', async () => {
      try { await api('/api/admin/wartung', { method: 'PUT', body: { aktiv: aktiv.checked, text: text.value, ab: ab.value } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); }
    }, 'btn')));
}
