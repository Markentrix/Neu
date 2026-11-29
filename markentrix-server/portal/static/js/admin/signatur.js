import { h, api, zeit, melde } from '../common.js';

const STATUS = { gesendet: 'gesendet', geoeffnet: 'geöffnet', unterschrieben: 'wartet auf Gegenzeichnung', abgeschlossen: 'unterschrieben', abgelaufen: 'abgelaufen', widerrufen: 'widerrufen' };

/** Digitale Unterschrift: Verträge per Link unterschreiben lassen und den Stand sehen. `basis` = '/api/admin/kunden/<id>' bzw. '/api/admin/vertrieb/partner/<id>'; `art`/`refId` = Vertrag, der verschickt wird. */
export async function signaturKarte(basis, art, refId, titelText) {
  const e = await api('/api/admin/einstellungen/signatur').catch(() => ({ aktiv: false }));
  const liste = await api(basis + '/signaturen').catch(() => []);
  if (!e.aktiv && !liste.length) return '';
  const box = h('div', { class: 'card' }, h('h2', {}, 'Digitale Unterschrift: ' + titelText)), m = h('div');
  const aktion = (t, fn, k = 'sec') => h('button', { class: 'btn small ' + k, type: 'button', onclick: async () => { try { await fn(); location.reload(); } catch (x) { melde(m, x.message); } } }, t);
  if (e.aktiv && refId) box.append(h('p', {}, aktion('Zur digitalen Unterschrift senden', () => api('/api/admin/signaturen', { method: 'POST', body: { art, ref_id: refId } }), '')));
  else if (!e.aktiv) box.append(h('p', { class: 'small muted' }, 'Ausgeschaltet (Einstellungen → Digitale Unterschrift).'));
  liste.forEach(s => box.append(h('div', { style: 'padding:6px 0;border-bottom:1px solid var(--line)' }, h('b', {}, STATUS[s.status] || s.status), ' · ', s.empfaenger_email, h('span', { class: 'small muted' }, ' · gesendet ' + zeit(s.gesendet_am) + (s.unterschrieben_am ? ' · unterschrieben ' + zeit(s.unterschrieben_am) + ' von ' + s.unterschrift_name : '')), ' ',
    s.status === 'unterschrieben' ? aktion('Gegenzeichnen', () => api('/api/admin/signaturen/' + s.id + '/gegenzeichnen', { method: 'POST' }), '') : '',
    ['gesendet', 'geoeffnet'].includes(s.status) ? [aktion('Erinnern (neuer Link)', () => api('/api/admin/signaturen/' + s.id + '/erinnern', { method: 'POST' })), ' '] : '',
    ['gesendet', 'geoeffnet', 'unterschrieben'].includes(s.status) ? aktion('Widerrufen', () => api('/api/admin/signaturen/' + s.id + '/widerrufen', { method: 'POST' })) : '', ' ',
    h('a', { class: 'btn small sec', href: '/api/admin/signaturen/' + s.id + '/datei', target: '_blank', rel: 'noopener' }, 'PDF'))));
  box.append(m);
  return box;
}

/** Schalter in den Einstellungen. */
export async function signaturEinstellungKarte() {
  const e = await api('/api/admin/einstellungen/signatur'), m = h('div');
  const an = h('input', { type: 'checkbox', style: 'width:auto', checked: e.aktiv, id: 'sigan' }), gz = h('input', { type: 'checkbox', style: 'width:auto', checked: e.gegenzeichnung_standard, id: 'siggz' });
  return h('div', { class: 'card' }, h('h2', {}, 'Digitale Unterschrift'),
    h('p', { class: 'small muted' }, 'Vertrag per Link unterschreiben lassen: Einmalcode per Mail, Name und Zeichnung, Signaturprotokoll mit Prüfsumme im PDF. Das ist eine einfache elektronische Signatur. Bitte vor dem Einschalten vom Anwalt bestätigen lassen, dass sie für AVV und Handelsvertretervertrag ausreicht.'),
    h('label', { class: 'row', style: 'gap:8px;align-items:center', for: 'sigan' }, an, 'Digitale Unterschrift einschalten'),
    h('label', { class: 'row', style: 'gap:8px;align-items:center', for: 'siggz' }, gz, 'Standardmäßig muss ich nach der Unterschrift noch gegenzeichnen'),
    h('p', {}, h('button', { class: 'btn small', type: 'button', onclick: async () => { try { await api('/api/admin/einstellungen/signatur', { method: 'PUT', body: { aktiv: an.checked, gegenzeichnung_standard: gz.checked } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } } }, 'Speichern')), m);
}

export async function signaturKarteAvv(kid) {
  const d = await api('/api/admin/kunden/' + kid + '/avv').catch(() => ({ liste: [] }));
  const z = (d.liste || []).find(x => !x.hat_datei);
  return signaturKarte('/api/admin/kunden/' + kid, 'avv', z && z.id, 'AVV');
}

export async function signaturKarteHv(pid) {
  const z = (await api('/api/admin/vertrieb/partner/' + pid + '/vertragsdokumente').catch(() => [])).find(x => x.art === 'handelsvertreter' && !x.unterschrieben_am);
  return signaturKarte('/api/admin/vertrieb/partner/' + pid, 'handelsvertreter', z && z.id, 'Handelsvertretervertrag');
}
