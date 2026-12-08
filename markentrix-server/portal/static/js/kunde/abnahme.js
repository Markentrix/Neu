// Abnahme im Kundenportal: Prüfliste ansehen und die Abnahme bestätigen (nur Inhaber) oder Hinweise geben. Danach das Protokoll als PDF.
import { h, api, datum, melde } from '../common.js';

export async function abnahmeKarte() {
  let z; try { z = await api('/api/kunde/abnahmen', { leise: true }); } catch { return ''; }
  if (!z.length) return '';
  const offen = z.filter(a => a.status === 'zur_abnahme'), fertig = z.filter(a => a.status !== 'zur_abnahme');
  const liste = (a) => h('ul', {}, a.punkte.map(p => h('li', {}, (p.status === 'erledigt' ? '✓ ' : p.status === 'entfaellt' ? '– ' : '○ ') + p.text + (p.status === 'entfaellt' ? ' (entfällt)' : '') + (p.notiz ? ' · ' + p.notiz : ''))));
  const karteOffen = (a) => {
    const m = h('div'), name = h('input', { maxlength: 120, placeholder: 'Ihr Name', 'aria-label': 'Ihr Name' }), ok = h('input', { type: 'checkbox', style: 'width:auto' }), vorb = h('textarea', { rows: 3, maxlength: 3000, placeholder: 'Anmerkung oder Hinweise (freiwillig)', 'aria-label': 'Anmerkung oder Hinweise' });
    return h('div', { class: 'card' }, h('h2', {}, 'Bitte Abnahme bestätigen: ' + a.titel), h('p', { class: 'small muted' }, 'Das haben wir geprüft und abgeschlossen:'), liste(a), m,
      h('label', { class: 'row small' }, ok, ' Ich bestätige, dass die Leistung wie beschrieben fertig ist und abgenommen wird.'), h('label', {}, 'Ihr Name'), name, h('label', {}, 'Anmerkung oder Hinweise'), vorb,
      h('p', { class: 'row' },
        h('button', { class: 'btn', onclick: async (e) => { e.target.disabled = true; try { await api('/api/kunde/abnahmen/' + a.id + '/bestaetigen', { method: 'POST', body: { name: name.value, akzeptiert: ok.checked, maengel: vorb.value, mit_vorbehalt: !!vorb.value.trim() } }); location.reload(); } catch (x) { melde(m, x.message, 'err'); e.target.disabled = false; } } }, 'Abnahme bestätigen'),
        h('button', { class: 'btn sec', onclick: async (e) => { if (!vorb.value.trim()) return melde(m, 'Bitte zuerst unten beschreiben, was noch nicht passt.', 'err'); e.target.disabled = true; try { await api('/api/kunde/abnahmen/' + a.id + '/maengel', { method: 'POST', body: { maengel: vorb.value } }); location.reload(); } catch (x) { melde(m, x.message, 'err'); e.target.disabled = false; } } }, 'Noch nicht abnehmen, Hinweise senden')));
  };
  return h('div', { class: 'stack' }, ...offen.map(karteOffen), fertig.length ? h('details', { class: 'card' }, h('summary', {}, h('b', {}, 'Abnahmeprotokolle (' + fertig.length + ')')),
    h('ul', {}, fertig.map(a => h('li', {}, a.titel + ' · ' + (a.status === 'abgenommen' ? 'abgenommen am ' + datum(a.abgenommen_am) : 'mit Hinweisen zurückgegeben') + ' ', h('a', { href: '/api/kunde/abnahmen/' + a.id + '/pdf', target: '_blank', rel: 'noopener' }, 'PDF'))))) : '');
}
