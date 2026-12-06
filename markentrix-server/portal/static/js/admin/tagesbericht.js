// Täglicher Kurzbericht über die Vertriebsarbeit per Mail an den Admin (Standard aus).
import { h, api, melde } from '../common.js';

export async function tagesberichtKarte() {
  const d = await api('/api/admin/einstellungen/tagesbericht'), m = h('div');
  const an = h('input', { type: 'checkbox', id: 'tb-an', checked: d.aktiv }), zeit = h('input', { type: 'time', value: d.uhrzeit, 'aria-label': 'Uhrzeit des Kurzberichts' });
  return h('div', { class: 'card' }, h('h2', {}, 'Täglicher Kurzbericht Vertrieb'),
    h('p', { class: 'small muted' }, 'Eine Mail an dich, werktags zur gewählten Uhrzeit: Anrufe, erreichte Kontakte, Termine, Angebote und überfällige Wiedervorlagen je Vertriebler, dazu wer heute keinen Anruf festgehalten hat. Geht nur an dich, nicht an Vertriebler. Standard: aus.'),
    m, h('p', {}, h('label', {}, an, ' Kurzbericht senden'), ' um ', zeit),
    h('p', {}, h('button', { type: 'button', class: 'btn', onclick: async () => {
      try { await api('/api/admin/einstellungen/tagesbericht', { method: 'PUT', body: { aktiv: an.checked, uhrzeit: zeit.value } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); }
    } }, 'Speichern'), ' ', h('button', { type: 'button', class: 'btn sek', onclick: async () => {
      try { const r = await api('/api/admin/einstellungen/tagesbericht/test', { method: 'POST' }); melde(m, r.ok ? `Probe-Bericht an ${r.an} gesendet.` : `Nicht gesendet: ${r.fehler}`, r.ok ? 'ok' : 'err'); } catch (x) { melde(m, x.message); }
    } }, 'Probe-Bericht jetzt senden')));
}
