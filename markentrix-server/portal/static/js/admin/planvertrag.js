// Wartungsvertrag: Laufzeit, automatische Verlängerung und Preisänderung mit Freigabe.
import { h, api, dialog, datum } from '../common.js';
import { fehler, knopf } from './kern.js';

/** Text für die Spalte „Vertrag“. */
export const vertragText = (p) => {
  const t = [];
  if (p.laufzeit_monate) { const e = new Date(p.vertrag_beginn); e.setMonth(e.getMonth() + p.laufzeit_monate); t.push(p.laufzeit_monate + ' Monate ab ' + datum(p.vertrag_beginn) + ', ' + (p.verlaengerung ? 'verlängert sich automatisch' : 'endet ' + datum(new Date(e.getTime() - 86400000).toISOString().slice(0, 10)))); }
  if (p.preis_ab) t.push('Preis ' + (p.preis_prozent > 0 ? '+' : '') + String(p.preis_prozent).replace('.', ',') + ' % ab ' + datum(p.preis_ab) + (p.preis_freigegeben_am ? ' (freigegeben)' : ' (wartet auf Freigabe)'));
  return t.join(' · ') || '–';
};

export function planVertragKnoepfe(p, m, laden) {
  const vertrag = () => {
    const beginn = h('input', { type: 'date', value: (p.vertrag_beginn || new Date().toISOString().slice(0, 10)).slice(0, 10), 'aria-label': 'Beginn der Laufzeit' });
    const monate = h('input', { type: 'number', min: 1, max: 60, value: p.laufzeit_monate || 12, 'aria-label': 'Laufzeit in Monaten' });
    const verl = h('input', { type: 'checkbox', style: 'width:auto', checked: !!p.verlaengerung }), mm = h('div');
    const d = dialog('Vertragslaufzeit', h('div', {}, h('p', { class: 'small muted' }, 'Ohne Verlängerung endet der Plan am letzten Tag der Laufzeit. Mit Verlängerung beginnt automatisch die nächste Laufzeit, außer der Kunde hat gekündigt. 60 Tage vor dem Ende bekommst du eine Meldung.'),
      h('label', {}, 'Beginn der Laufzeit'), beginn, h('label', {}, 'Laufzeit in Monaten'), monate, h('label', { class: 'row' }, verl, ' Verlängert sich automatisch um dieselbe Laufzeit'), mm,
      h('p', { class: 'row' }, knopf('Speichern', async () => { try { await api('/api/admin/abrechnungsplaene/' + p.id + '/vertrag', { method: 'PUT', body: { beginn: beginn.value, laufzeit_monate: Number(monate.value), verlaengerung: verl.checked } }); d.zu(); laden(); } catch (x) { fehler(mm, x); } }, 'btn'),
        p.laufzeit_monate ? knopf('Laufzeit entfernen', async () => { try { await api('/api/admin/abrechnungsplaene/' + p.id + '/vertrag', { method: 'PUT', body: {} }); d.zu(); laden(); } catch (x) { fehler(mm, x); } }, 'sec') : '')));
  };
  const preis = () => {
    const ab = h('input', { type: 'date', value: p.preis_ab ? String(p.preis_ab).slice(0, 10) : '', 'aria-label': 'Gilt ab' }), pr = h('input', { inputmode: 'decimal', placeholder: 'z. B. 3', value: p.preis_prozent != null ? String(p.preis_prozent).replace('.', ',') : '', 'aria-label': 'Änderung in Prozent' }), mm = h('div');
    const gespeichert = async () => { try { await api('/api/admin/abrechnungsplaene/' + p.id + '/preisaenderung', { method: 'PUT', body: { ab: ab.value, prozent: parseFloat(pr.value.replace(',', '.')) } }); d.zu(); laden(); } catch (x) { fehler(mm, x); } };
    const d = dialog('Preisänderung', h('div', {}, h('p', { class: 'small muted' }, 'Gilt für Rechnungen, deren Zeitraum am oder nach dem Stichtag beginnt. Erst nach „Freigeben“ wirkt sie. Der Kunde bekommt keine automatische Mitteilung: Ankündigung und Vertragsgrundlage prüfst du vorher (Anwalt).'),
      h('label', {}, 'Gilt ab (Beginn des Zeitraums)'), ab, h('label', {}, 'Änderung in Prozent (-50 bis 50)'), pr, mm,
      h('p', { class: 'row' }, knopf('Vormerken', gespeichert, 'btn'),
        p.preis_ab && !p.preis_freigegeben_am ? knopf('Freigeben', async () => { if (!confirm('Preisänderung jetzt freigeben? Ab dem Stichtag wird danach der neue Preis berechnet.')) return; try { await api('/api/admin/abrechnungsplaene/' + p.id + '/preisaenderung/freigeben', { method: 'POST', body: {} }); d.zu(); laden(); } catch (x) { fehler(mm, x); } }, 'sec') : '',
        p.preis_ab ? knopf('Entfernen', async () => { try { await api('/api/admin/abrechnungsplaene/' + p.id + '/preisaenderung', { method: 'DELETE' }); d.zu(); laden(); } catch (x) { fehler(mm, x); } }, 'bad small') : '')));
  };
  return [knopf('Laufzeit', vertrag, 'sec small'), knopf('Preisänderung', preis, 'sec small')];
}
