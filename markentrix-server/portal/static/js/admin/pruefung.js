import { h, api, melde, datum } from '../common.js';

/** Vertrieb: Einarbeitungs-Prüfung (Wissenstest, Probeanruf-Abnahme). Standard aus; wirkt nur mit der Startsperre unter Einstellungen → Spielregeln. */
export async function pruefungKarte() {
  const d = await api('/api/admin/pruefung'), m = h('div');
  const an = h('input', { type: 'checkbox', checked: d.aktiv, style: 'width:auto' }), pr = h('input', { type: 'number', min: 50, max: 100, value: d.bestehen_prozent, style: 'max-width:90px' }), pa = h('input', { type: 'checkbox', checked: d.probeanruf_pflicht, style: 'width:auto' });
  const aktion = (pid, was, frage) => async () => { if (frage && !confirm(frage)) return; try { await api('/api/admin/pruefung/' + pid + was, { method: 'POST' }); location.reload(); } catch (x) { melde(m, x.message); } };
  return h('div', { class: 'card' }, h('h2', {}, 'Einarbeitungs-Prüfung'),
    h('p', { class: 'small muted' }, 'Wissenstest (' + d.anzahl_fragen + ' Fragen) und optional ein Probeanruf, bevor Vertriebler echte Leads sehen. Wirkt nur, wenn zusätzlich unter Einstellungen → Spielregeln „Leads erst nach den Startschritten“ eingeschaltet ist. Standard: aus.'),
    h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit' }, an, 'Prüfung einschalten'),
    h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit;margin:6px 0' }, 'Bestehen ab', pr, '%'),
    h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit' }, pa, 'Probeanruf mit Abnahme durch das Team verlangen'),
    h('p', {}, h('button', { class: 'btn', onclick: async () => { try { await api('/api/admin/pruefung', { method: 'PUT', body: { aktiv: an.checked, bestehen_prozent: Number(pr.value), probeanruf_pflicht: pa.checked } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } } }, 'Speichern')), m,
    h('div', {}, ...d.partner.map(p => h('div', { class: 'row', style: 'justify-content:space-between;padding:6px 0;border-top:1px solid var(--line,#e5e7eb)' },
      h('div', {}, h('b', {}, p.name), h('div', { class: 'small muted' }, 'Wissenstest: ' + (p.wissenstest_bestanden_am ? 'bestanden ' + datum(p.wissenstest_bestanden_am) : (p.wissenstest_versuche ? p.wissenstest_versuche + ' Versuch(e), bestes Ergebnis ' + p.wissenstest_beste_prozent + ' %' : 'noch nicht gemacht')) + ' · Probeanruf: ' + (p.probeanruf_abgenommen_am ? 'abgenommen ' + datum(p.probeanruf_abgenommen_am) : 'offen'))),
      h('div', { class: 'row' }, p.probeanruf_abgenommen_am ? '' : h('button', { class: 'btn sec small', onclick: aktion(p.id, '/probeanruf', 'Probeanruf von ' + p.name + ' als bestanden abnehmen?') }, 'Probeanruf abnehmen'),
        h('button', { class: 'btn sec small', onclick: aktion(p.id, '/zuruecksetzen', 'Prüfung von ' + p.name + ' zurücksetzen?') }, 'Zurücksetzen'))))));
}
