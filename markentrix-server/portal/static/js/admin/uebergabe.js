import { h, api, melde } from '../common.js';

/** Einstellungen: Übergabe Setter → Closer ein- oder ausschalten (Standard aus, weil sie die Provisionsaufteilung berührt). */
export async function uebergabeKarte() {
  const d = await api('/api/admin/einstellungen/uebergabe'), m = h('div'), an = h('input', { type: 'checkbox', id: 'ue-an', checked: d.aktiv });
  return h('div', { class: 'card' }, h('h2', {}, 'Übergabe an Closer'),
    h('p', { class: 'small muted' }, 'Wenn eingeschaltet, können Setter einen eigenen Lead mit Zusammenfassung an einen Closer übergeben. Der Closer wird im Lead eingetragen und benachrichtigt. Das beeinflusst die Provisionsaufteilung nach den Regeln, deshalb ist die Funktion standardmäßig aus.'), m,
    h('p', {}, h('label', {}, an, ' Übergabe erlauben')),
    h('p', {}, h('button', { class: 'btn', onclick: async () => { try { await api('/api/admin/einstellungen/uebergabe', { method: 'PUT', body: { aktiv: an.checked } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } } }, 'Speichern')));
}
