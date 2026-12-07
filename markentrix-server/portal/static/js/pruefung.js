import { h, api, melde } from './common.js';

/** Wissenstest für Vertriebler (Seite „#pruefung“). Die Auswertung macht der Server; richtige Antworten werden nicht gezeigt. */
export async function pruefungSeite() {
  const d = await api('/api/vertrieb/pruefung'), m = h('div');
  if (!d.aktiv) return h('div', { class: 'card' }, h('h2', {}, 'Wissenstest'), h('p', {}, 'Im Moment gibt es keinen Wissenstest.'));
  if (d.bestanden) return h('div', { class: 'card' }, h('h2', {}, 'Wissenstest bestanden ✅'), h('p', {}, 'Dein bestes Ergebnis: ' + d.beste_prozent + ' %.'),
    d.probeanruf_pflicht ? h('p', {}, d.probeanruf_abgenommen ? 'Dein Probeanruf wurde abgenommen.' : 'Als Nächstes: Probeanruf mit dem Team. Übe vorher im Übungsmodus und melde dich dann bei Markentrix.') : '');
  const wahl = {};
  const karten = d.fragen.map(f => h('div', { class: 'card' }, h('p', {}, h('b', {}, (f.id + 1) + '. ' + f.frage)),
    ...f.antworten.map((a, i) => h('label', { style: 'display:flex;gap:8px;align-items:flex-start;margin:6px 0;color:inherit' }, h('input', { type: 'radio', name: 'f' + f.id, style: 'width:auto;margin-top:3px', onchange: () => { wahl[f.id] = i; } }), a))));
  const senden = h('button', { class: 'btn', onclick: async (e) => {
    if (d.fragen.some(f => wahl[f.id] === undefined)) return melde(m, 'Bitte beantworte alle Fragen.');
    e.target.disabled = true;
    try { const r = await api('/api/vertrieb/pruefung', { method: 'POST', body: { antworten: d.fragen.map(f => wahl[f.id]) } });
      if (r.bestanden) { location.reload(); return; }
      melde(m, r.richtig + ' von ' + r.gesamt + ' richtig (' + r.prozent + ' %). Nötig sind ' + d.bestehen_prozent + ' %. Falsch waren die Fragen ' + r.falsch.map(i => i + 1).join(', ') + '. Lies die Spielregeln und den Leitfaden noch einmal und versuche es erneut.', 'info');
    } catch (x) { melde(m, x.message); } e.target.disabled = false; } }, 'Antworten abgeben');
  return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h2', {}, 'Wissenstest'), h('p', {}, 'Zehn kurze Fragen zu den Spielregeln. Du brauchst ' + d.bestehen_prozent + ' %. Du kannst beliebig oft wiederholen.')), ...karten, m, h('p', {}, senden));
}
